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
      // BEQ/BNE use the same two RF operands as XOR. The ALU
      // selects XOR for these instructions and SLT is inactive. Compare
      // before writeback, independently of the add/sub carry chain.
      // The zero test is only consumed for funct3 000/001. Signed and
      // unsigned comparisons still select SRC_LESS below. If a future
      // decoder changes the branch operands or the logic function encoding,
      // also check branch_alu_tb, which leaves those controls unforced.
      // No branch writes the computed logic word to the register file.
      val equal = !input(pipeline.service(classOf[FazyAlu]).LOGIC).orR
      val compare = Mux(!f(2) && !f(1), equal, input(SRC_LESS)) ^
        (f(0) && (f(2) || !f(1)))
      val taken = ctrl === BranchCtrlEnum.JAL || ctrl === BranchCtrlEnum.JALR ||
        (ctrl === BranchCtrlEnum.B && compare)
      val misaligned = if (debugAlignment) taken && ctrl.mux(
        BranchCtrlEnum.JALR -> (inst(21) ^ input(RS2)(1)),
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
class FazyFetch(width: Int, branch: FazyBranch, val interruptEnable: Boolean = false)
    extends IBusSimplePlugin(resetVector = 0, cmdForkOnSecondStage = false,
      cmdForkPersistence = false, prediction = STATIC, injectorStage = false,
      pendingMax = 2, relaxPredictorAddress = false) {
  require(width >= 6 && width <= 32)
  object TARGET_PENDING extends Stageable(Bool)
  object PC_SLOT extends Stageable(Bool)
  object PC_BASE extends Stageable(UInt(width bits))
  object SHARED_PC extends Stageable(UInt(32 bits))
  object PC_DELTA extends Stageable(Bits(width bits))
  var irqInput: Bool = null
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
    val irqJump = if (interruptEnable) createJumpInterface(pipeline.decode, priority = 0) else null
    pipeline plug new FetchArea(pipeline) {
      val issue = iBusRsp.stages.head
      val response = iBusRsp.stages.last.output
      // Hold the prefetched instruction throughout EX. A blocked MEM
      // may fill an empty response slot, but cannot overwrite it.
      response.ready := !response.valid || iBusRsp.output.ready
      iBusRsp.output.valid := response.valid
      val base = Reg(UInt(width bits)) init(U((BigInt(1) << width) - 4, width bits))
      iBusRsp.output.pc := (base(width-1 downto 2) @@ U"00").resize(32)
      iBusRsp.output.rsp.inst := iBus.rsp.inst
      iBusRsp.output.rsp.error := False
      iBusRsp.output.isRvc := False

      // A redirect flushes Decode now. Compute its target in the empty
      // EX slot next cycle, retaining the old rs1 for JALR rd == rs1.
      decodePrediction.cmd.hadBranch.removeAssignments() := False
      predictionJumpInterface.valid.removeAssignments() := False
      val ex = execute.input(pipeline.service(classOf[FazySrc]).HIGH_IMM) ##
        execute.input(INSTRUCTION)(24 downto 0)
      val ei = Riscv.IMM(ex)
      val ctrl = execute.input(BRANCH_CTRL)
      val indirect = ctrl === BranchCtrlEnum.JALR
      // FazyRegFile routes the JALR base (architectural rs1) to port 2.
      // Other redirects use the EX PC.
      val targetBase = Mux(indirect, execute.input(RS2).asUInt, execute.input(PC))
      // B, J and I share immediate bits 10:5, and J/I also share bits 4:1.
      // Do not clear bit 0 of the JALR immediate before addition.
      val offset = {
        val j = ctrl === BranchCtrlEnum.JAL
        val low = execute.input(pipeline.service(classOf[FazySrc]).LOW_IMM)
        val x = Mux(indirect, ei.i_sext, Mux(j, ei.j_sext, ei.b_sext))
        // J bit 11 and JALR bit 0 both come from the shared field.
        x(31 downto 12) ## Mux(j, low(0), x(11)) ## ex(30 downto 25) ##
          low(4 downto 1) ##
          (indirect && low(0))
      }
      if (interruptEnable) {
        // Accept at the Decode boundary. Older EX redirects take priority.
        // The interrupted instruction is removed before entering EX.
        val irqLevel = BufferCC(irqInput, init = False)
        val inInterrupt = RegInit(False).setName("irqActive")
        // Outside the handler the register holds the fixed vector. On entry
        // capture the interrupted PC, on MRET restore the vector for re-entry.
        val irqEpc = Reg(UInt(width bits)).setName("irqTarget")
        val slot = decode.arbitration.isValid && !decode.arbitration.isStuck &&
          !decode.arbitration.isFlushed && !branch.jumpInterface.valid
        val take = (slot && !inInterrupt && irqLevel).setName("irqTake")
        val leave = (slot && inInterrupt && decode.input(INSTRUCTION) === B(0x30200073L, 32 bits)).setName("irqLeave")
        irqJump.valid := take || leave
        irqJump.payload := irqEpc.resize(32)
        when(take) {
          irqEpc := decode.input(PC)(width-1 downto 0)
          inInterrupt := True
        }
        when(leave) { inInterrupt := False }
        // The board stretches reset across several rising edges.
        when(ClockDomain.current.isResetActive || leave) { irqEpc := 0x20 }
        decode.arbitration.removeIt setWhen(irqJump.valid)
      }

      val redirect = branch.jumpInterface.valid
      val pending = RegInit(False)
      // MEM and initial/refill cycles own the PC adder. EX and MEM
      // never overlap, even for independent or bitwise instructions.
      val slot = !execute.arbitration.isValid
      execute.insert(TARGET_PENDING) := pending
      execute.insert(PC_SLOT) := slot
      // At issue the RAM either accepts the sequential successor, or
      // holds this instruction's PC. In EX and on a redirect retry only,
      // undo that one-word advance in bits 10:2. Capture the upper bits
      // before prefetch, so the borrow stops at each 2 KiB boundary.
      val ahead = RegNextWhen(iBus.cmd.fire, decode.arbitration.isFiring) init(False)
      val previous = ahead && (!slot || pending)
      execute.insert(PC_BASE) := base
      val sharedPc = UInt(width bits)
      val split = scala.math.min(width, 11)
      if (width > split) {
        sharedPc(width-1 downto split) := RegNextWhen(base(width-1 downto split), decode.arbitration.isFiring)
      }
      sharedPc(1 downto 0) := 0
      for (i <- 2 until split) {
        val borrow = if (i == 2) previous else previous && !base(i-1 downto 2).orR
        sharedPc(i) := base(i) ^ borrow
      }
      execute.insert(SHARED_PC) := sharedPc.resize(32)
      execute.insert(PC_DELTA) := Mux(pending, offset.resize(width), B(4, width bits))
      execute.insert(branch.BRANCH_CALC) := targetBase
      val sum = execute.input(SRC_ADD).asUInt
      val address = (sum(width-1 downto 2) @@ U"00").resize(32)
      predictionJumpInterface.payload.removeAssignments() := address
      val irq = if (interruptEnable) irqJump.valid else False
      val request = if (interruptEnable) Mux(irq, irqJump.payload, address) else address
      fetchPc.pc.removeAssignments() := request
      val canIssue = (slot || irq) && !redirect
      issue.halt setWhen(issue.input.valid && (!canIssue || !issue.output.ready || !iBus.cmd.ready))
      iBus.cmd.valid := issue.input.valid && issue.output.ready && canIssue
      iBus.cmd.pc := request
      when(iBus.cmd.fire) {
        base := request.resize(width)
        pending := False
      }
      when(redirect) {
        pending := True
      }
    }
  }
}
