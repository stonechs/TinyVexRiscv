package vexriscv.demo

import spinal.core._
import vexriscv._
import vexriscv.plugin._

// Replace the default Pipeline register driver, leaving Stage.input and
// Stage.output intact for consumers and conditional overrides. This avoids
// carrying a second copy of control alongside the registered instruction.
class FazyPipeline(bus: DBusSimplePlugin, src: FazySrc,
                   shift: FazyShift, mul: FazyMul) extends Plugin[VexRiscv] {
  private def drive[T <: Data](stage: Stage, key: Stageable[T], value: Bits): Unit = {
    stage.input(key)
    val default = stage.inputsDefault.remove(key.asInstanceOf[Stageable[Data]]).get
    default.assignFromBits(value)
  }
  override def build(pipeline: VexRiscv): Unit = {
    import pipeline._
    import pipeline.config._
    require(!config.withRvc && memory != null && writeBack == null)
    pipeline plug new Area {
      // Encode the supported major opcodes in four bits before the EX register.
      val di = decode.output(INSTRUCTION)
      val op = di(6) ## di(4) ## di(2) ## (di(5) ^ di(3))
      val saved = RegNextWhen(di(31 downto 7) ## op, !execute.arbitration.isStuck)
      val op4 = saved(3 downto 0)
      val op3 = (op4(3) && !op4(0)) || (!op4(3) && !op4(2) && op4(1))
      val op5 = op4(3) || (op4(2) && op4(0)) || (!op4(1) && op4(0))
      val opcode = op4(3) ## op5 ## op4(2) ## op3 ## op4(1) ## B"11"
      drive(execute, INSTRUCTION, saved(28 downto 4) ## opcode)
      if (Cells.sharedAdd.get) {
        // In this single-entry fetch buffer, with no prediction or injection,
        // the active EX word is either the current fetch PC or one word back.
        // Keep its parity across stalls, including an empty fetch response.
        require(src.upperStart == 13)
        val current = decode.input(PC)
        val parity = RegNextWhen(current(2), !execute.arbitration.isStuck).setName("exPcParity")
        val restored = Bits(13 bits)
        restored(2 downto 0) := parity ## B"00"
        for (bit <- 3 until 13)
          restored(bit) := current(bit) ^ (parity && !current(bit-1 downto 2).orR)
        drive(execute, PC, restored.resize(32))
      }
      val i = execute.input(INSTRUCTION)
      def matches(mask: Long, value: Long) = (i & B(mask,32 bits)) === B(value,32 bits)
      def ex[T <: Data](key: Stageable[T], value: Data): Unit = drive(execute,key,value.asBits)

      // These reduced masks depend on the RV32I + multiply decoder and the
      // absence of C, DIV, atomics and user/supervisor modes on this board.
      ex(SRC1_CTRL, (!i(4) && i(2)) ## (!i(6) && i(2)))
      ex(SRC2_CTRL, (i(2) || i(6 downto 4) === B"010") ## (i(2) || !i(5)))
      ex(SRC_LESS_UNSIGNED, matches(0x2010,0x2000) || matches(0x5000,0x1000))
      val sub = matches(0x44,0x40) || matches(0x2014,0x2010) || matches(0x40004034,0x40000030)
      ex(SRC_USE_SUB_LESS, sub)
      // Only LUI needs a zero PC slice. Shifts consume SRC2 as shamt.
      ex(src.SRC2_FORCE_ZERO, i(2) && i(5) && !i(6))
      ex(BRANCH_CTRL, ((i(6) && i(3)) || matches(0x1c,4)) ## matches(0x58,0x40))
      // Common OP/OP-IMM and funct3[1:0] match for both shift bits.
      val shiftOp = matches(0x3054,0x1010)
      ex(shift.SHIFT_CTRL, (shiftOp && i(14)) ##
        (shiftOp && (i(30) || (!i(25) && !i(14)))))
      ex(mul.IS_MUL, matches(0x02000074,0x02000030))
      ex(bus.MEMORY_ENABLE, matches(0x58,0))
      ex(bus.MEMORY_STORE, i(5))
      // Only load, store, OP, OP-IMM, branch and JALR read rs1.
      // JALR uses the second physical port but compares the rs1 tag.
      val regSources = !i(2) && !(i(6) && i(4))
      ex(RS1_USE, regSources || (i(2) && i(6) && !i(3)))
      ex(RS2_USE, regSources && i(5))
      // The reconstructed opcodes split at bit 6. In the high group
      // only jumps write a link. In the low group bit 4 covers integer
      // and U-type results. Reuse the bus decode for the remaining loads.
      def isLoad = execute.input(bus.MEMORY_ENABLE) && !execute.input(bus.MEMORY_STORE)
      def decodeWriter = Mux(i(6), i(2) || i(3), i(4) || isLoad)
      val writesRd = if (Cells.sharedAdd.get) Some(decodeWriter.setName("FazyPipeline_writesRd")) else None
      ex(REGFILE_WRITE_VALID, i(11 downto 7).orR && writesRd.getOrElse(decodeWriter))

      val majorOpcode = i(6 downto 0)
      // For OP the old mask already required bit 25 clear, which
      // excludes funct7=1. Multiply/shift readiness comes from FazyMul.
      val integer = {
        val op = majorOpcode === 0x13 || (majorOpcode === 0x33 && !i(25))
        (op && i(13 downto 12) =/= B"01") || majorOpcode === 0x37 || majorOpcode === 0x17
      }
      ex(BYPASSABLE_MEMORY_STAGE, integer || majorOpcode === 3)

      // Both paths capture exactly once when MEM advances. A load uses
      // the low two bits of the captured word to select the addressed lane.
      val advance = !memory.arbitration.isStuck
      if (Cells.sharedAdd.get) {
        // Hold both the load format and the encoded tag across a MEM stall.
        // A writer to x0 already has the disabled tag. Only the opcode
        // is needed to decide whether to clear the tag.
        val keepTag = writesRd.getOrElse(execute.input(REGFILE_WRITE_VALID))
        val writeTag = Mux(keepTag, i(11 downto 7), B(0,5 bits))
        val memTag = RegNextWhen(writeTag, advance).setName("encodedMemTag")
        val format = RegNextWhen(i(14 downto 12), advance)
        drive(memory, INSTRUCTION, B(0,17 bits) ## format ## memTag ## B(0,7 bits))
        drive(memory, REGFILE_WRITE_VALID, memTag.orR.asBits)
      }
      val data = execute.input(mul.EX_RESULT)
      val access = execute.input(bus.MEMORY_ENABLE)
      if (mul.dspOutputReg) {
        // DSP already captured the result (address sum for a load).
        drive(memory, REGFILE_WRITE_DATA, data)
        drive(memory, bus.MEMORY_ADDRESS_LOW, data(1 downto 0))
      } else {
        val lane = Mux(access, execute.output(bus.MEMORY_ADDRESS_LOW).asBits, data(1 downto 0))
        lane.setName("FazyPipeline_lane")
        drive(memory, REGFILE_WRITE_DATA, RegNextWhen(data(31 downto 2) ## lane, advance))
        drive(memory, bus.MEMORY_ADDRESS_LOW, memory.input(REGFILE_WRITE_DATA)(1 downto 0))
      }

      // Stores complete their command in EX. Only loads need a MEM
      // response and lane formatting, so one bit replaces two flags.
      val pendingLoad = isLoad
      drive(memory, bus.MEMORY_ENABLE, RegNextWhen(pendingLoad, advance).asBits)
      drive(memory, bus.MEMORY_STORE, B"0")
    }
  }
}
