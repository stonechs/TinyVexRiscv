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
      // before DSP writeback, independently of the add/sub carry chain.
      // The zero test is only consumed for funct3 000/001. Signed and
      // unsigned comparisons still select SRC_LESS below. If a future
      // decoder changes the branch operands or the logic function encoding,
      // also check branch_alu_tb, which leaves those controls unforced.
      // No branch writes the computed logic word to the register file.
      val equal = !input(pipeline.service(classOf[FazyMul]).branchLogic).orR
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
  var irqInput: Bool = null
  var irqSample: Bool = null
  // Physical IRAM port only. The architectural PC remains heldPc.
  var ramBase: Bits = null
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
    if (interruptEnable) irqSample = pipeline.rework { out(Bool()).setName("areaInterruptSample") }
    val irqJump = if (interruptEnable) createJumpInterface(pipeline.decode, priority = 0) else null
    pipeline plug new FetchArea(pipeline) {
      val issue = iBusRsp.stages.head
      val response = iBusRsp.stages.last.output
      issue.halt setWhen(issue.input.valid && (!issue.output.ready || !iBus.cmd.ready))
      response.ready := iBusRsp.output.ready
      // Advance the PC only on a completed EX. The falling-edge
      // instruction port reads it at retirement or while the core is idle.
      val compressed = Cells.compressed.get
      val align = if (compressed) 1 else 2
      val heldPc = if (Cells.heldIram.get) Reg(UInt(width-align bits)) init(0) else null
      if (Cells.heldIram.get) {
        iBus.cmd.valid := !decode.arbitration.isStuck && !ClockDomain.current.isResetActive
        iBus.cmd.pc := (heldPc @@ U(0, align bits)).resize(32)
        iBusRsp.output.valid := iBus.rsp.valid
        iBusRsp.output.pc := iBus.cmd.pc
      } else {
        iBus.cmd.valid := issue.input.valid && issue.output.ready
        iBus.cmd.pc := issue.input.payload
        iBusRsp.output.valid := response.valid
        iBusRsp.output.pc := response.payload
      }
      if (compressed) {
        val window = iBus.rsp.inst
        val short = window(1 downto 0) =/= 3
        val native = Mux(short, B(0,32 bits), window)
        val decoder = new FazyRvc(window(15 downto 0), native)
        iBusRsp.output.rsp.inst := decoder.expanded
        execute.insert(Cells.SHORT_INST) := short
      } else iBusRsp.output.rsp.inst := iBus.rsp.inst
      iBusRsp.output.rsp.error := False
      // Expansion is complete here. SHORT_INST carries the link/step length.
      iBusRsp.output.isRvc := False

      // The PC chain starts at bit 1 for RV32C, bit 2 otherwise.
      // Only JALR can carry into it from the discarded low bits.
      decodePrediction.cmd.hadBranch.removeAssignments() := False
      predictionJumpInterface.valid.removeAssignments() := False
      val ex = execute.input(INSTRUCTION)
      val low = execute.input(pipeline.service(classOf[FazySrc]).LOW_IMM)
      // The same saved bit supplies B[11] from inst[7] or J[11] from inst[20].
      val ei = Riscv.IMM(if (Cells.heldIram.get)
        ex(31 downto 25) ## low ## ex(19 downto 12) ## low ## ex(6 downto 0)
        else ex)
      val ctrl = execute.input(BRANCH_CTRL)
      val indirect = ctrl === BranchCtrlEnum.JALR
      // FazyRegFile routes the JALR base (architectural rs1) to port 2.
      // Other redirects use the EX PC.
      val packedFetch = Cells.sharedAdd.get && Cells.explicitMux2.get
      val targetBase = {
        val t = UInt(32 bits)
        for (i <- 0 until 32) {
          if (!packedFetch && i >= 3 && i < width)
            t(i) := Cells.lut(0xcaca, execute.input(PC)(i), execute.input(RS2)(i), indirect, False)
          else t(i) := Mux(indirect, execute.input(RS2)(i), execute.input(PC)(i))
        }
        t
      }
      // B, J and I share immediate bits 10:5, and J/I also share bits 4:1.
      // Do not clear bit 0 of the JALR immediate before addition.
      val offset = {
        val j = ctrl === BranchCtrlEnum.JAL
        val x = Mux(indirect, ei.i_sext, Mux(j, ei.j_sext, ei.b_sext))
        x(31 downto 11) ## ex(30 downto 25) ##
          low(4 downto 1) ##
          (indirect && low(0))
      }
      val foldIrq = interruptEnable && packedFetch && !Cells.heldIram.get
      val irqPending = if (foldIrq) Bool().setName("irqPending") else null
      if (interruptEnable) {
        // Accept at the Decode boundary. Older EX redirects take priority.
        // The interrupted instruction is removed before entering EX.
        val irqLevel = BufferCC(irqInput, init = False)
        irqSample := irqLevel
        val inInterrupt = RegInit(False).setName("irqActive")
        // Outside the handler the register holds the fixed vector. On entry
        // capture the interrupted PC, on MRET restore the vector for re-entry.
        val irqEpc = Reg(UInt(width bits)).setName("irqTarget")
        val slot = decode.arbitration.isValid && !decode.arbitration.isStuck
        val request = Mux(inInterrupt, decode.input(INSTRUCTION) === B(0x30200073L, 32 bits), irqLevel)
        // EX branch takes priority. Debug flushes both EX and Decode.
        val accepted = if (foldIrq) {
          irqPending := slot && !execute.arbitration.isFlushed && request
          irqPending && !branch.jumpInterface.valid
        } else slot && !decode.arbitration.isFlushed && !branch.jumpInterface.valid && request
        val take = (accepted && !inInterrupt).setName("irqTake")
        val leave = (accepted && inInterrupt).setName("irqLeave")
        irqJump.valid := accepted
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

      if (Cells.heldIram.get && Cells.explicitMux2.get && width >= 12)
        ramBase = out(Bits(10 bits)).setName("ramBase")
      val redirect = branch.jumpInterface.valid
      val predictedBase = decode.input(PC)(width-1 downto 0)
      val rs = execute.input(RS2)
      val disp = low(1 downto 0)
      val jalrCarry = (rs(1) && disp(1)) || ((rs(1) || disp(1)) && rs(0) && disp(0))
      val sum = UInt(width bits)
      sum(align-1 downto 0) := 0
      // Use the spare input of the packed JALR mux for IRQ. Feeding the
      // same half-target to both adder ports shifts it left by one bit.
      // CIN supplies the missing low word-address bit.
      def carryIn = if (compressed) redirect && indirect && rs(0) && disp(0)
                    else if (foldIrq) Cells.lut(0xcaca, irqPending && irqJump.payload(2), indirect && jalrCarry, redirect, False)
                    else redirect && indirect && jalrCarry
      (align until width).foldLeft(carryIn) { (carry, i) =>
        val cell = new AddSubBit(0)
        val addOffset = if (compressed && i <= 2) {
          val stepBit = if (i == 1) execute.input(Cells.SHORT_INST) else !execute.input(Cells.SHORT_INST)
          Mux(redirect, offset(i), stepBit)
        } else if (foldIrq && i < width - 1) {
          if (i == 2) Mux(redirect, offset(i), Mux(irqPending, irqJump.payload(3), fetchPc.inc))
          // redirect ? offset : (irqPending & target), one LUT per bit.
          else Cells.lut(0xb888, offset(i), redirect, irqJump.payload(i+1), irqPending)
        } else if (Cells.sharedAdd.get && (i == 3 || i == 4))
          // Opcode bit 2 selects the J/JALR field instead of the branch
          // field. With no redirect both enables are clear.
          Cells.lut(0xf888, ex(7+i), redirect && !ex(2), ex(20+i), redirect && ex(2))
        else Mux(redirect, offset(i), if (i == 2) (if (Cells.heldIram.get) True else fetchPc.inc) else False)
        cell.I1 := addOffset
        if (Cells.heldIram.get) {
          // JALR selects rs1 only in EX, when serialStall disables fetch.
          // On an accepted fetch the same LUT therefore passes the PC.
          val base = Mux(redirect && indirect, rs(i), predictedBase(i))
          cell.I0 := base
          if (ramBase != null && i >= 2 && i < 12) ramBase(i-2) := base
        } else if (packedFetch && i >= 3) {
          // Pair the two existing LUTs (EX PC and gated offset) with
          // dedicated muxes. Only an IRQ selects the offset leg on I0.
          val direct = Cells.wide(predictedBase(i), execute.input(PC)(i), redirect)
          val base = Cells.wide(addOffset, rs(i), redirect)
          def useBase = if (foldIrq) Mux(redirect, indirect, irqPending) else redirect && indirect
          cell.I0 := Cells.wide(direct, base, useBase, level = 6)
        } else if (foldIrq) {
          cell.I0 := Mux(redirect, targetBase(i), Mux(irqPending, irqJump.payload(3), predictedBase(i)))
        } else {
          cell.I0 := (if (i == 2) Mux(redirect, targetBase(i), predictedBase(i))
                      else Cells.wide(predictedBase(i), targetBase(i), redirect))
        }
        cell.I3 := False
        cell.CIN := carry
        sum(i) := cell.SUM
        cell.COUT
      }
      if (Cells.heldIram.get) {
        if (interruptEnable) {
          // A cancelled Decode never reaches EX. The next falling edge
          // must fetch the vector or the saved PC, even without EX firing.
          // Select data by registered stage ownership. MRET only drives CE.
          when(execute.arbitration.isFiring || irqJump.valid) {
            heldPc := Mux(execute.arbitration.isValid, sum(width-1 downto 2),
                          irqJump.payload(width-1 downto 2))
          }
        } else when(execute.arbitration.isFiring) { heldPc := sum(width-1 downto align) }
      }
      execute.insert(branch.BRANCH_CALC) := sum.resize(32)
      predictionJumpInterface.payload.removeAssignments() := sum.resize(32)
      // The fetcher's jump interface also updates its correction and PC
      // registers when the fetch stream is stalled.
      if (interruptEnable && !foldIrq && !Cells.heldIram.get) {
        val irqPc = UInt(32 bits)
        for (i <- 0 until 32) {
          if (i >= 2 && i < width)
            // A carry output and a register cannot directly drive MUX2_LUT5.
            irqPc(i) := Cells.lut(0xcaca, sum(i), irqJump.payload(i), irqJump.valid, False)
          else if (i < width)
            irqPc(i) := Mux(irqJump.valid, irqJump.payload(i), sum(i))
          else irqPc(i) := False
        }
        fetchPc.pc.removeAssignments() := irqPc
      } else fetchPc.pc.removeAssignments() := sum.resize(32)
    }
  }
}
