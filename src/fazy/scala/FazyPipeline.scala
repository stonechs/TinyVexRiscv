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
      // Normalize the opcode before EX. Keep all original aliases,
      // including the write predicate for unsupported opcode inputs.
      val di = decode.output(INSTRUCTION)
      // The two normalized bits depend on just one parity bit and
      // three opcode bits. Keep that parity across EX/MEM, then expand
      // both bits from the held word. Preserve all opcode aliases.
      val capture = !decode.arbitration.isStuck
      val saved = RegNextWhen(di(31 downto 6) ## (di(5) ^ di(3)) ## di(4) ## di(2), capture)
      val code = saved(2)
      val op3 = Mux(saved(3), !code, !saved(1) && saved(0))
      val op5 = saved(3) || (code && (saved(1) || !saved(0)))
      val expanded = saved(28 downto 3) ## op5 ## saved(1) ## op3 ## saved(0)
      // Preserve only the upper PC bits across a 2 KiB boundary. The
      // fetch register already holds the sequential word at EX entry.
      // Keep the normal EX-to-MEM PC sample for the unconnected trace port.
      val base = decode.input(PC)
      val split = scala.math.min(11, src.pcWidth)
      val previous = execute.arbitration.isValid || execute.input(src.REDIRECT)
      val current = Bits(32 bits)
      current(31 downto split) := RegNextWhen(base(31 downto split), capture).asBits
      current(1 downto 0) := 0
      for (i <- 2 until split) {
        val borrow = if (i == 2) previous else previous && !base(i-1 downto 2).orR
        current(i) := base(i) ^ borrow
      }
      drive(execute, PC, current)
      val original = expanded ## B"11"
      // Preserve the complete retirement trace when the DSP holds a result.
      drive(memory, INSTRUCTION, original(31 downto 15) ## execute.input(INSTRUCTION)(14 downto 0))
      if (mul.dspOutputReg) {
        // Keep the raw instruction for trace only. The 13-bit PC needs
        // no J offset above bit 12, so bits 19:15 are dead after EX.
        require(src.pcWidth <= 15)
        val imm = execute.input(mul.SAVED_IMM)
        drive(execute, INSTRUCTION, imm(9) ## original(30) ## imm(8 downto 5) ##
          original(25) ## imm(4 downto 0) ## imm(14 downto 10) ## original(14 downto 0))
      } else drive(execute, INSTRUCTION, original)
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
      // The datapath reads direction and arithmetic mode from the
      // instruction. Only the nonzero shift predicate is consumed.
      val isShift = matches(0x3054, 0x1010) && (i(14) || !i(25) || i(30))
      ex(shift.SHIFT_CTRL, False ## isShift)
      ex(mul.IS_MUL, matches(0x02000074,0x02000030))
      ex(bus.MEMORY_ENABLE, matches(0x58,0))
      ex(bus.MEMORY_STORE, i(5))
      // The reconstructed opcodes split at bit 6. In the high group
      // only jumps write a link. In the low group bit 4 covers integer
      // and U-type results. Reuse the bus decode for the remaining loads.
      def isLoad = execute.input(bus.MEMORY_ENABLE) && !execute.input(bus.MEMORY_STORE)
      ex(REGFILE_WRITE_VALID, i(11 downto 7).orR &&
        Mux(i(6), i(2) || i(3), i(4) || isLoad))

      // Both paths capture exactly once when MEM advances. A load uses
      // the low two bits of the captured word to select the addressed lane.
      val advance = !memory.arbitration.isStuck
      val data = execute.input(mul.EX_RESULT)
      val access = execute.input(bus.MEMORY_ENABLE)
      if (mul.dspOutputReg) {
        // DSP already captured the result (address sum for a load).
        drive(memory, REGFILE_WRITE_DATA, data)
        drive(memory, bus.MEMORY_ADDRESS_LOW, execute.input(mul.LOAD_LANE))
      } else {
        val lane = Mux(access, execute.output(bus.MEMORY_ADDRESS_LOW).asBits, data(1 downto 0))
        lane.setName("FazyPipeline_lane")
        drive(memory, REGFILE_WRITE_DATA, RegNextWhen(data(31 downto 2) ## lane, advance))
        drive(memory, bus.MEMORY_ADDRESS_LOW, memory.input(REGFILE_WRITE_DATA)(1 downto 0))
      }

      // Stores complete their command in EX. Only loads need a MEM
      // response and lane formatting, so one bit replaces two flags.
      drive(memory, REGFILE_WRITE_VALID, execute.input(REGFILE_WRITE_VALID).asBits)
      drive(memory, bus.MEMORY_ENABLE, isLoad.asBits)
      drive(memory, bus.MEMORY_STORE, B"0")
    }
  }
}
