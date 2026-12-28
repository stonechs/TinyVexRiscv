package vexriscv.demo

import spinal.core._
import vexriscv._
import vexriscv.plugin._

import spinal.lib._


class FazyBranch(debugAlignment: Boolean, width: Int) extends BranchPlugin(
    earlyBranch = false, catchAddressMisaligned = false) {
  object EX_ACCEPTED extends Stageable(Bool)
  override def buildDecodePrediction(pipeline: VexRiscv): Unit = {
    import pipeline._
    import pipeline.config._
    val dspAdd = pipeline.service(classOf[FazyMul]).dspOutputReg
    execute plug new Area {
      import execute._
      val inst = input(INSTRUCTION)
      val ctrl = input(BRANCH_CTRL)
      val f = inst(14 downto 12)
      // Equal branches resolve before the DSP. Ordered branches leave
      // a pending redirect for the registered difference in MEM.
      val diff = input(pipeline.service(classOf[FazyMul]).branchLogic)
      // OR each byte of the XOR result using two adjacent LUT4s and
      // their dedicated selector. A set upper nibble forces a mismatch.
      val equal = if (dspAdd) {
        val mismatches = Bits(4 bits)
        for (i <- 0 until 4) {
          val bits = diff(8*i+7 downto 8*i)
          val low = Cells.lut(0xfffe, bits(0), bits(1), bits(2), bits(3))
          val high = Cells.lut(0xfffe, bits(4), bits(5), bits(6), bits(7))
          mismatches(i) := Cells.wide(low, high, high)
        }
        !mismatches.orR
      } else !diff.orR
      val compare = if (dspAdd) f(2) || (equal ^ f(0)) else
        Mux(!f(2) && !f(1), equal, input(SRC_LESS)) ^ (f(0) && (f(2) || !f(1)))
      // In the normalized opcode, jumps set bit 3 or (bit 2 and not
      // bit 4). Conditional branches share bit 6 and clear bit 4.
      val taken = inst(6) && (inst(3) || (!inst(4) && (inst(2) || compare)))
      val misaligned = if (debugAlignment) taken && ctrl.mux(
        BranchCtrlEnum.JALR -> (inst(21) ^ input(RS2)(1)),
        BranchCtrlEnum.JAL -> inst(21), default -> inst(8)) else False
      insert(BRANCH_COND_RESULT) := taken
      insert(BRANCH_DO) := (taken || misaligned) && !input(EX_ACCEPTED)
    }
    // Linked jumps, ordered comparisons and rejected EX fetches retry in MEM.
    memory plug new Area {
      import memory._
      val inst = input(INSTRUCTION)
      val ordered = !inst(2) && inst(14)
      val allow = if (dspAdd) !ordered || (execute.input(SRC_LESS) ^ inst(12)) else True
      jumpInterface.valid := arbitration.isValid && input(BRANCH_DO) && allow
      jumpInterface.payload := execute.input(BRANCH_CALC)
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
      issue.halt setWhen(issue.input.valid && (!issue.output.ready || !iBus.cmd.ready))
      iBus.cmd.valid := issue.input.valid && issue.output.ready
      iBus.cmd.pc := issue.input.payload
      // Replace the buffered fall-through without releasing Decode or RF.
      // If IRAM refuses the request, MEM retries from the held instruction.
      val src = pipeline.service(classOf[FazySrc])
      val earlyFetch = execute.arbitration.isFiring && execute.input(src.EX_TARGET) &&
        execute.input(branch.BRANCH_COND_RESULT)
      response.ready := iBusRsp.output.ready || earlyFetch
      // A Decode slot propagates PC+4 even when IRAM refuses the request.
      // A rejected EX target must leave that sequential base intact for
      // the MEM retry. Keep inc and the IRAM response valid bit in sync.
      when(earlyFetch && !iBus.cmd.ready) { fetchPc.pcReg := fetchPc.pcReg }
      execute.insert(branch.EX_ACCEPTED) := earlyFetch && iBus.cmd.fire
      iBusRsp.output.valid := response.valid
      iBusRsp.output.pc := response.payload
      iBusRsp.output.rsp.inst := iBus.rsp.inst
      iBusRsp.output.rsp.error := False
      iBusRsp.output.isRvc := False

      // No speculation: an EX fetch requires a resolved, taken branch.
      decodePrediction.cmd.hadBranch.removeAssignments() := False
      predictionJumpInterface.valid.removeAssignments() := False
      execute.insert(src.REDIRECT) := branch.jumpInterface.valid
      execute.insert(src.PC_INC) := fetchPc.inc
      if (interruptEnable) {
        // Accept at the Decode boundary. Older MEM redirects take priority.
        // The interrupted instruction is removed before entering EX.
        val irqLevel = BufferCC(irqInput, init = False)
        val inInterrupt = RegInit(False).setName("irqActive")
        // Preserve a synchronized request across serialized Decode bubbles.
        val pending = RegInit(False).setName("irqPending")
        // Outside the handler the register holds the fixed vector. On entry
        // capture the interrupted PC, on MRET restore the vector for re-entry.
        val irqEpc = Reg(UInt(width bits)).setName("irqTarget")
        val slot = decode.arbitration.isValid && !decode.arbitration.isStuck &&
          !decode.arbitration.isFlushed && !branch.jumpInterface.valid
        val take = (slot && !inInterrupt && (irqLevel || pending)).setName("irqTake")
        val leave = (slot && inInterrupt && decode.input(INSTRUCTION) === B(0x30200073L, 32 bits)).setName("irqLeave")
        irqJump.valid := take || leave
        irqJump.payload := irqEpc.resize(32)
        when(!inInterrupt && irqLevel) { pending := True }
        when(take) {
          pending := False
          irqEpc := decode.input(PC)(width-1 downto 0)
          inInterrupt := True
        }
        when(leave) { inInterrupt := False }
        // The board stretches reset across several rising edges.
        when(ClockDomain.current.isResetActive || leave) { irqEpc := 0x20 }
        decode.arbitration.removeIt setWhen(irqJump.valid)
      }

      // Add before clipping, including both low bits of the JALR base.
      val sum = (execute.input(SRC_ADD_SUB)(width-1 downto 2) ## B"00").asUInt
      execute.insert(branch.BRANCH_CALC) := sum.resize(32)
      predictionJumpInterface.payload.removeAssignments() := sum.resize(32)
      // The fetcher's jump interface also updates its correction and PC
      // registers when the fetch stream is stalled.
      if (interruptEnable) {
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
