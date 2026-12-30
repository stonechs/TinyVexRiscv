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
      val capture = !decode.arbitration.isStuck
      val di = decode.output(INSTRUCTION)
      def expand(saved: Bits) = {
        val op4 = saved(3 downto 0)
        val op3 = (op4(3) && !op4(0)) || (!op4(3) && !op4(2) && op4(1))
        val op5 = op4(3) || (op4(2) && op4(0)) || (!op4(1) && op4(0))
        val opcode = op4(3) ## op5 ## op4(2) ## op3 ## op4(1) ## B"11"
        saved(28 downto 4) ## opcode
      }
      if (Cells.heldIram.get) {
        // Isolate EX from the half-cycle RAM path with the existing DSP
        // pipeline. The RAM itself retains the MEM fields until RF write.
        val staged = expand(execute.input(mul.SAVED_WORD))
        // Keep architectural fields for tracing. The saved word shares
        // bits 24:20 with 11:7 and uses the second RF address for 19:15.
        drive(execute, INSTRUCTION, staged(31 downto 25) ## di(24 downto 15) ##
          staged(14 downto 12) ## di(11 downto 7) ## staged(6 downto 0))
        drive(memory, INSTRUCTION, expand(Cells.encodeWord(di)))
      } else {
        val original = expand(RegNextWhen(Cells.encodeWord(di), capture))
        if (Cells.sharedAdd.get) {
          drive(execute, INSTRUCTION, execute.input(mul.SAVED_IMM) ## original(14 downto 0))
        } else drive(execute, INSTRUCTION, original)
        drive(memory, INSTRUCTION, original(31 downto 15) ## execute.input(INSTRUCTION)(14 downto 0))
      }
      if (Cells.heldIram.get) {
        drive(execute, PC, decode.input(PC).asBits)
      } else if (Cells.sharedAdd.get) {
        // In this single-entry fetch buffer, with no prediction or injection,
        // the active EX word is either the current fetch PC or one word back.
        // Keep its parity across stalls, including an empty fetch response.
        require(src.upperStart == 13)
        val current = decode.input(PC)
        val parity = RegNextWhen(current(2), capture).setName("exPcParity")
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
      if (Cells.decodePair) {
        // DSP opcode bits are 6,4,2,5^3. Decode before reconstruction.
        // Each set is indexed by that nibble, including reserved encodings.
        val op = execute.input(mul.SAVED_WORD)(3 downto 0)
        def any(ids: Int*) = Cells.lut(ids.map(1 << _).sum, op(0), op(1), op(2), op(3))
        val integerOp = any(4,5)
        val regOp = op === 5
        val store = any(1,5,7,8,9,10,11,12,13,14,15)
        ex(SRC1_CTRL, (!op(2) && op(1)) ## (!op(3) && op(1)))
        ex(SRC2_CTRL, (op(1) || op === 1) ## (op(1) || !store))
        ex(SRC_LESS_UNSIGNED, (!op(2) && i(13)) || (!i(14) && i(12)))
        ex(SRC_USE_SUB_LESS, (op(3) && !op(1)) || (integerOp && i(13)) ||
          (regOp && i(30) && !i(14)))
        ex(src.SRC2_FORCE_ZERO, op === 7)
        ex(BRANCH_CTRL, any(8,10,11,12,14) ## any(9,11))
        ex(shift.SHIFT_CTRL, (integerOp && i(14 downto 12) === B"101") ##
          (integerOp && i(13 downto 12) === B"01" && (i(30) || (!i(25) && !i(14)))))
        ex(mul.IS_MUL, regOp && i(25))
        ex(bus.MEMORY_ENABLE, any(0,1))
        ex(bus.MEMORY_STORE, store)
      } else {
        ex(SRC1_CTRL, (!i(4) && i(2)) ## (!i(6) && i(2)))
        ex(SRC2_CTRL, (i(2) || i(6 downto 4) === B"010") ## (i(2) || !i(5)))
        ex(SRC_LESS_UNSIGNED, matches(0x2010,0x2000) || matches(0x5000,0x1000))
        val sub = matches(0x44,0x40) || matches(0x2014,0x2010) || matches(0x40004034,0x40000030)
        ex(SRC_USE_SUB_LESS, sub)
        // Only LUI needs a zero PC slice. Shifts consume SRC2 as shamt.
        ex(src.SRC2_FORCE_ZERO, i(2) && i(5) && !i(6))
        ex(BRANCH_CTRL, ((i(6) && i(3)) || matches(0x1c,4)) ## matches(0x58,0x40))
        ex(shift.SHIFT_CTRL, matches(0x7054,0x5010) ##
          (matches(0x40003054,0x40001010) || matches(0x02007054,0x1010)))
        ex(mul.IS_MUL, matches(0x02000074,0x02000030))
        ex(bus.MEMORY_ENABLE, matches(0x58,0))
        ex(bus.MEMORY_STORE, i(5))
      }
      // The reconstructed opcodes split at bit 6. In the high group
      // only jumps write a link. In the low group bit 4 covers integer
      // and U-type results. Reuse the bus decode for the remaining loads.
      def isLoad = execute.input(bus.MEMORY_ENABLE) && !execute.input(bus.MEMORY_STORE)
      def decodeWriter = Mux(i(6), i(2) || i(3), i(4) || isLoad)
      ex(REGFILE_WRITE_VALID, i(11 downto 7).orR && decodeWriter)
      if (Cells.heldIram.get) {
        val m = memory.input(INSTRUCTION)
        val writer = Mux(m(6), m(2) || m(3), m(4) || (!m(5) && !m(3)))
        drive(memory, REGFILE_WRITE_VALID, (m(11 downto 7).orR && writer).asBits)
      } else drive(memory, REGFILE_WRITE_VALID, execute.input(REGFILE_WRITE_VALID).asBits)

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
      val data = execute.input(mul.EX_RESULT)
      val access = execute.input(bus.MEMORY_ENABLE)
      if (mul.dspOutputReg) {
        // DSP already captured the result (address sum for a load).
        drive(memory, REGFILE_WRITE_DATA, data)
        drive(memory, bus.MEMORY_ADDRESS_LOW, data(1 downto 0))
      } else {
        val advance = !memory.arbitration.isStuck
        val lane = Mux(access, execute.output(bus.MEMORY_ADDRESS_LOW).asBits, data(1 downto 0))
        lane.setName("FazyPipeline_lane")
        drive(memory, REGFILE_WRITE_DATA, RegNextWhen(data(31 downto 2) ## lane, advance))
        drive(memory, bus.MEMORY_ADDRESS_LOW, memory.input(REGFILE_WRITE_DATA)(1 downto 0))
      }

      // Stores complete their command in EX. Only loads need a MEM
      // response and lane formatting, so one bit replaces two flags.
      // After the falling edge DO already belongs to the successor. The
      // current load must still govern MEM retirement at the rising edge.
      val pending = if (Cells.heldIram.get)
        RegNextWhen(isLoad, !memory.arbitration.isStuck).setName("memLoad")
      else isLoad
      drive(memory, bus.MEMORY_ENABLE, pending.asBits)
      drive(memory, bus.MEMORY_STORE, B"0")
    }
  }
}
