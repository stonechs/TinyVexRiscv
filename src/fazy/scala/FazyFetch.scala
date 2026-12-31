package vexriscv.demo

import spinal.core._
import vexriscv._
import vexriscv.plugin._

import spinal.lib._


class FazyBranch(debugAlignment: Boolean, width: Int) extends BranchPlugin(
    earlyBranch = true, catchAddressMisaligned = false) {
  override def buildDecodePrediction(pipeline: VexRiscv): Unit = {
    import pipeline._
    import pipeline.config._
    execute plug new Area {
      import execute._
      val inst = input(INSTRUCTION)
      val ctrl = input(BRANCH_CTRL)
      val f = inst(14 downto 12)
      // BEQ and BNE subtract RS2 from RS1. The three zero tests
      // on that difference are shared with the low MUL length check.
      // The branch consumes all groups. MUL uses only the upper two.
      // Signed and unsigned comparisons still select SRC_LESS below.
      // Changing the branch ALU inputs or subtraction enable also
      // requires checking equality for both branch encodings.
      // No branch writes its difference to the register file.
      // The comparison is consumed in EX before the next PC slot.
      val equal = !input(pipeline.service(classOf[FazyAlu]).NONZERO).orR
      // Fold inversion into each branch class. Keep reserved 010/011
      // on the original non-inverted comparison path.
      val compare = Mux(f(2), input(SRC_LESS) ^ f(0),
        Mux(f(1), input(SRC_LESS), equal ^ f(0)))
      val taken = ctrl === BranchCtrlEnum.JAL || ctrl === BranchCtrlEnum.JALR ||
        (ctrl === BranchCtrlEnum.B && compare)
      val misaligned = if (debugAlignment) taken && ctrl.mux(
        BranchCtrlEnum.JALR -> (inst(21) ^ input(RS1)(1)),
        BranchCtrlEnum.JAL -> inst(21), default -> inst(8)) else False
      insert(BRANCH_COND_RESULT) := taken
      insert(BRANCH_DO) := taken || misaligned
      jumpInterface.valid := arbitration.isValid && input(BRANCH_DO) && !hasHazardOnBranch
      jumpInterface.payload := input(BRANCH_CALC)
      arbitration.flushNext setWhen(jumpInterface.valid)
      decodePrediction.rsp.wasWrong := jumpInterface.valid
    }
  }
}

// Dedicated synchronous IRAM: the RAM itself holds the response whenever
// Decode cannot accept it. This interface is not a variable-latency bus.
class FazyFetch(width: Int, branch: FazyBranch, val interruptEnable: Boolean = false,
                val compressed: Boolean = false)
    extends IBusSimplePlugin(resetVector = 0, cmdForkOnSecondStage = false,
      cmdForkPersistence = false, prediction = STATIC, injectorStage = false,
      pendingMax = 2, relaxPredictorAddress = false) {
  require(width >= 6 && width <= 32)
  val stepName = if (compressed) sys.env.getOrElse("VEX_RVC_STEP","") else ""
  val expandedMul = stepName == "m"
  val directImm = stepName.contains("a")
  val directCtrl = stepName.contains("b")
  val compactRf = stepName.contains("c")
  object RF_FIELDS extends Stageable(Bits(15 bits))
  object SHORT_CTRL extends Stageable(Bits(7 bits))
  object IMM_LOW extends Stageable(Bits(5 bits))
  object NATIVE extends Stageable(Bits(32 bits))
  object FETCHED extends Stageable(Bool)
  object REDIRECT extends Stageable(Bool)
  object TARGET_PENDING extends Stageable(Bool)
  object SHORT_INST extends Stageable(Bool)
  object PC_SLOT extends Stageable(Bool)
  object PC_BASE extends Stageable(UInt(width bits))
  object SHARED_PC extends Stageable(UInt(32 bits))
  object PC_OFFSET extends Stageable(Bits(width bits))
  object PC_DELTA extends Stageable(Bits(width bits))
  var irqInput: Bool = null
  private val irqStage = if (interruptEnable) sys.env.getOrElse("VEX_IRQ_STAGE", "") else ""
  require(Set("", "a", "ab", "abc").contains(irqStage))
  private val singleEpc = irqStage.startsWith("ab")
  require(irqStage.isEmpty || (width == 13 && Ff50.unified), "IRQ stages require PC13 state6")
  val shareIrqLevel = irqStage == "abc"
  var irqSample: Bool = null
  // Legacy debugger TCK is tied low on this board. Leave injection
  // permanently unavailable, without elaborating its five-state controller.
  // The physical USER1 loader and USER2 status port are independent.
  override def getInjectionPort(): Stream[Bits] = {
    val port = Stream(Bits(32 bits))
    port.ready := False
    port
  }

  override def build(pipeline: VexRiscv): Unit = {
    import pipeline._
    import pipeline.config._
    if (interruptEnable) irqInput = pipeline.rework { in(Bool()).setName("areaInterrupt") }
    if (shareIrqLevel) irqSample = pipeline.rework { out(Bool()).setName("areaInterruptSample") }
    val irqJump = if (interruptEnable) createJumpInterface(pipeline.decode, priority = 0) else null
    pipeline plug new FetchArea(pipeline) {
      val issue = iBusRsp.stages.head
      val response = iBusRsp.stages.last.output
      // IRAM, its word address and the issue token sample the same falling
      // edge. DO remains the instruction register until MEM can commit.
      val cd = ClockDomain.current
      val falling = cd.copy(config = cd.config.copy(clockEdge = FALLING))
      val base = falling(Reg(UInt(width bits)) init(U((BigInt(1) << width) - 4, width bits)))
      // The board registers cmd.fire on the same falling edge as IRAM.
      val fetched = iBus.rsp.valid
      execute.insert(FETCHED) := fetched
      response.ready := True
      iBusRsp.output.valid := fetched
      // The generic buffered RVC fetcher stays disabled. Both banks and
      // base hold the same window until the falling edge of MEM.
      if (compressed) {
        val banks = iBus.rsp.inst
        val window = Mux(base(1), banks(15 downto 0) ## banks(31 downto 16), banks)
        val short = window(1 downto 0) =/= 3
        iBusRsp.output.pc := (base(width-1 downto 1) @@ U"0").resize(32)
        // Only the first halfword needs a full swap before decoding.
        // Select the other halfword only for native 32-bit instructions.
        val first = window(15 downto 0)
        val forward = !base(1) && banks(1 downto 0).andR
        val reverse = base(1) && banks(17 downto 16).andR
        val high = (banks(31 downto 16) & B((15 downto 0) -> forward)) |
                   (banks(15 downto 0) & B((15 downto 0) -> reverse))
        // Reuse the high-halfword enables for the low half. This
        // combines the bank swap and native qualification in one LUT.
        val nativeLow = if (stepName.contains("d"))
          (banks(15 downto 0) & B((15 downto 0) -> forward)) |
          (banks(31 downto 16) & B((15 downto 0) -> reverse))
        else first & B((15 downto 0) -> !short)
        val native = high ## nativeLow
        if (expandedMul) {
          // The expanded OP decoder no longer consumes NATIVE directly.
          // Keep stable names for the two combinational decompressor inputs.
          first.setName("FazyFetch_firstHalf")
          native.setName("FazyFetch_nativeWord")
        }
        execute.insert(NATIVE) := native
        val fields = new FazyRvc(first, native, banks, base(1))
        if (directImm) execute.insert(IMM_LOW) := fields.immediate
        if (directCtrl) execute.insert(SHORT_CTRL) := fields.control
        if (compactRf) execute.insert(RF_FIELDS) := fields.rfFields
        iBusRsp.output.rsp.inst := fields.expanded
        iBusRsp.output.isRvc := short
        execute.insert(SHORT_INST) := short
      } else {
        iBusRsp.output.pc := (base(width-1 downto 2) @@ U"00").resize(32)
        iBusRsp.output.rsp.inst := iBus.rsp.inst
        iBusRsp.output.rsp.error := False
        iBusRsp.output.isRvc := False
      }
      if (compressed) iBusRsp.output.rsp.error := False

      // A redirect flushes Decode now. Compute its target in the empty
      // EX slot next cycle, retaining the old rs1 for JALR rd == rs1.
      decodePrediction.cmd.hadBranch.removeAssignments() := False
      predictionJumpInterface.valid.removeAssignments() := False
      val ex = execute.input(INSTRUCTION)
      val ei = Riscv.IMM(ex)
      val ctrl = execute.input(BRANCH_CTRL)
      val indirect = ctrl === BranchCtrlEnum.JALR
      // The first RF port holds the old rs1 until the next issue.
      val targetBase = Mux(indirect, execute.input(RS1).asUInt, execute.input(PC))
      // Only B and JAL need this offset. JALR uses the normal
      // I-immediate input and adds rs1 before aligning the target.
      val offset = {
        val j = ctrl === BranchCtrlEnum.JAL
        // Offset bit 11 is the same saved field's bit 0 for both B and J.
        val low = execute.input(pipeline.service(classOf[FazySrc]).LOW_IMM)
        val x = Mux(j, ei.j_sext, ei.b_sext)
        x(31 downto 12) ## low(0) ## ex(30 downto 25) ##
          low(4 downto 1) ## False
      }
      val irqPending = if (interruptEnable) RegInit(False) else False
      val irqAddress = if (!interruptEnable) null else if (singleEpc) UInt(width bits) else Reg(UInt(width bits))
      if (interruptEnable) {
        // Accept at the Decode boundary. Older EX redirects take priority.
        // The interrupted instruction is removed before entering EX.
        val irqLevel = BufferCC(irqInput, init = False)
        if (shareIrqLevel) irqSample := irqLevel
        val inInterrupt = RegInit(False).setName("irqActive")
        // The saved PC is live from entry through the return fetch.
        val irqEpc = Reg(UInt(width bits)).setName("irqTarget")
        val slot = decode.arbitration.isValid && !decode.arbitration.isStuck &&
          !decode.arbitration.isFlushed && !branch.jumpInterface.valid
        val take = (slot && !inInterrupt && irqLevel).setName("irqTake")
        val leave = (slot && inInterrupt && decode.input(INSTRUCTION) === B(0x30200073L, 32 bits)).setName("irqLeave")
        irqJump.valid := take || leave
        irqJump.payload := (if (singleEpc) Mux(take, U(0x20, 32 bits), irqEpc.resize(32)) else irqEpc.resize(32))
        when(take) {
          irqEpc := decode.input(PC)(width-1 downto 0)
          inInterrupt := True
        }
        when(leave) { inInterrupt := False }
        if (singleEpc) {
          // The next falling edge sees the *new* active bit. On MRET
          // keep EPC intact until IRAM has accepted the return fetch.
          irqAddress := Mux(inInterrupt, U(0x20, width bits), irqEpc)
        } else {
          when(ClockDomain.current.isResetActive || leave) { irqEpc := 0x20 }
          when(irqJump.valid) { irqAddress := irqEpc }
        }
        when(fetched) { irqPending := irqJump.valid }
        decode.arbitration.removeIt setWhen(irqJump.valid)
      }

      execute.insert(REDIRECT) := branch.jumpInterface.valid
      val pending = execute.input(TARGET_PENDING)
      // MEM and initial/refill cycles own the PC adder. EX and MEM
      // never overlap, even for independent or bitwise instructions.
      val slot = !execute.arbitration.isValid
      execute.insert(PC_SLOT) := slot
      execute.insert(PC_BASE) := base
      execute.insert(SHARED_PC) := base.resize(32)
      execute.insert(PC_OFFSET) := offset.resize(width)
      // The initial base is -4. Ignore the uninitialized DO at reset.
      val step = if (compressed) Mux(memory.arbitration.isValid && execute.input(SHORT_INST),
        B(2, width bits), B(4, width bits)) else null
      execute.insert(PC_DELTA) := Mux(pending, offset.resize(width), if (compressed) step else B(4, width bits))
      execute.insert(branch.BRANCH_CALC) := targetBase
      val sum = execute.input(SRC_ADD).asUInt
      val address = if (compressed) (sum(width-1 downto 1) @@ U"0").resize(32)
        else (sum(width-1 downto 2) @@ U"00").resize(32)
      predictionJumpInterface.payload.removeAssignments() := address
      val request = if (interruptEnable) Mux(irqPending, irqAddress.resize(32), address) else address
      fetchPc.pc.removeAssignments() := request
      // The unified profile requires fetch acceptance in MEM. Only the
      // stall-capable profiles retain a rejected redirect after retirement.
      // Reset releases on a rising edge. The first falling edge can
      // already sample PC 0, so the generic boot delay is unnecessary.
      fetchPc.output.valid.removeAssignments() := !fetcherHalt && !ClockDomain.current.isResetActive
      val canIssue = slot && !memory.arbitration.isStuck && !fetched
      val blocked = issue.input.valid && (!canIssue || !iBus.cmd.ready)
      blocked.setName(if (compressed) "when_FazyFetch_l197" else "when_FazyFetch_l178")
      issue.halt setWhen(blocked)
      iBus.cmd.valid := issue.input.valid && canIssue
      iBus.cmd.pc := request
      falling {
        when(iBus.cmd.fire) { base := request.resize(width) }
      }
    }
  }
}
