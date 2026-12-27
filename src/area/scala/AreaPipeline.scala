package vexriscv.demo

import spinal.core._
import vexriscv._
import vexriscv.plugin._

import vexriscv.plugin.IntAluPlugin._

// Only the return path consumes instruction bits 29:28 in MEM. Let the
// machine-only CSR plugin see the saved return subtype instead. Keep the
// original instruction intact for retirement, debug and the other plugins.
class AreaCsr extends CsrPlugin(CsrPluginConfig.smallest(mtvecInit = 0x80000020L).noException
    .copy(csrOhDecoder = false)) {
  object SUBTYPE extends Stageable(Bool)
  override def build(cpu: VexRiscv): Unit = {
    val stage = cpu.memory
    val key = cpu.config.INSTRUCTION.asInstanceOf[Stageable[Data]]
    val original = stage.input(cpu.config.INSTRUCTION)
    val inst = cloneOf(original)
    inst := original
    inst(29 downto 28) := Mux(stage.input(SUBTYPE), B"11", B"00")
    stage.inputs(key) = inst
    try super.build(cpu) finally stage.inputs(key) = original
  }
}

// Replace the default Pipeline register driver, leaving Stage.input and
// Stage.output intact for consumers and conditional overrides. This avoids
// carrying a second copy of control alongside the registered instruction.
class AreaPipeline(bus: AreaDBus, csr: AreaCsr, src: AreaSrc,
                   shift: AreaShift, mul: AreaMul) extends Plugin[VexRiscv] {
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
      val saved = RegNextWhen(decode.output(INSTRUCTION)(31 downto 2), !execute.arbitration.isStuck)
      drive(execute, INSTRUCTION, saved ## B"11")
      val i = execute.input(INSTRUCTION)
      def matches(mask: Long, value: Long) = (i & B(mask,32 bits)) === B(value,32 bits)
      def ex[T <: Data](key: Stageable[T], value: Data): Unit = drive(execute,key,value.asBits)

      // These reduced masks depend on the RV32I + multiply decoder and the
      // absence of C, DIV, atomics and user/supervisor modes on this board.
      val zimm = i(14) && i(6) && i(4)
      ex(SRC1_CTRL, ((!i(4) && i(2)) || zimm) ## ((!i(6) && i(2)) || zimm))
      ex(SRC2_CTRL, (i(2) || i(6 downto 4) === B"010") ## (i(2) || !i(5)))
      ex(SRC_LESS_UNSIGNED, matches(0x2010,0x2000) || matches(0x5000,0x1000))
      val sub = matches(0x44,0x40) || matches(0x2014,0x2010) || matches(0x40004034,0x40000030)
      ex(SRC_USE_SUB_LESS, sub)
      // LUI adds zero. CSR selects AND with zero, leaving SRC1 for CSR writes.
      // Keep the low five bits live for both immediate and register shifts.
      ex(src.SRC2_FORCE_ZERO, (i(2) && i(5) && !i(6)) || (i(6) && i(4)))
      ex(ALU_CTRL, (matches(0x6004,0x6000) || matches(0x5004,0x4000)) ## matches(0x6004,0x2000))
      ex(ALU_BITWISE_CTRL, i(12) ## (i(13 downto 12) === B"10"))
      ex(BRANCH_CTRL, ((i(6) && i(3)) || matches(0x1c,4)) ## matches(0x58,0x40))
      ex(shift.SHIFT_CTRL, matches(0x7054,0x5010) ##
        (matches(0x40003054,0x40001010) || matches(0x02007054,0x1010)))
      ex(mul.IS_MUL, matches(0x02000074,0x02000030))
      // Decode from the held EX instruction. All three controls now
      // follow EX stalls without separate Decode-to-EX registers.
      ex(bus.MEMORY_ENABLE, matches(0x58, 0))
      ex(bus.MEMORY_STORE, i(5))
      ex(csr.ENV_CTRL, matches(0x00103050, 0x50))
      ex(csr.IS_CSR, i(6) && i(4) && i(13 downto 12).orR)
      ex(csr.CSR_WRITE_OPCODE, !(i(13) && !i(19 downto 15).orR))
      ex(csr.CSR_READ_OPCODE, i(13 downto 7) =/= B(0x20,7 bits))
      ex(RS1_USE, matches(0x44,0) || matches(0x18,0) || matches(0x6004,0x2000) || matches(0x5004,0x1000))
      ex(RS2_USE, matches(0x34,0x20) || matches(0x64,0x20))
      // Reuse the EX CSR decode and factor the two bit-3-clear terms.
      // Retain the same write mask even for nonstandard encodings.
      val writes = execute.input(csr.IS_CSR) || (i(4) && !i(6)) ||
        (i(6) && i(3)) || (!i(3) && (i(2) || !i(5)))
      ex(REGFILE_WRITE_VALID, i(11 downto 7).orR && writes)

      val opcode = i(6 downto 0)
      // For OP the old mask already required bit 25 clear, which
      // excludes funct7=1. Multiply/shift readiness comes from AreaMul.
      val integer = {
        val op = opcode === 0x13 || (opcode === 0x33 && !i(25))
        (op && i(13 downto 12) =/= B"01") || opcode === 0x37 || opcode === 0x17
      }
      ex(BYPASSABLE_MEMORY_STAGE, integer || opcode === 3)

      // One shared word for ALU/CSR/DSP. Bus operations reuse bits 1:0 for
      // the address lane, as their writeback comes from the load formatter.
      val advance = !memory.arbitration.isStuck
      val data = execute.input(mul.EX_RESULT)
      // Valid writes are ready in MEM; loads still wait for bus firing in
      // AreaHazard. Stores finish when their command is accepted in EX.
      drive(memory, BYPASSABLE_MEMORY_STAGE, B"1")
      val access = execute.input(bus.MEMORY_ENABLE)
      // The registered DSP holds the shared result and the bus address sum.
      drive(memory, REGFILE_WRITE_DATA, data)
      drive(memory, bus.MEMORY_ADDRESS_LOW, data(1 downto 0))

      // A store finishes in EX. The existing load flag tags the shared
      // three-bit field and advances with it, including across MEM stalls.
      val isLoad = access && !execute.input(bus.MEMORY_STORE)
      val memIsLoad = RegNextWhen(isLoad, advance)
      drive(memory, bus.MEMORY_ENABLE, memIsLoad.asBits)
      drive(memory, bus.MEMORY_STORE, B"0")

      // Load:     [2] unsigned, [1:0] size (funct3).
      // Non-load: [2] writes rd, [1] machine subtype, [0] xRET.
      // Leave INSTRUCTION intact for retirement and debug. Only this field
      // crosses the stage boundary for the formatter and these controls.
      val isReturn = execute.input(csr.ENV_CTRL) === csr.EnvCtrlEnum.XRET
      execute.insert(csr.SUBTYPE) := i(29 downto 28).andR
      val machineSubtype = execute.input(csr.SUBTYPE)
      val nonLoadControl = execute.input(REGFILE_WRITE_VALID) ## machineSubtype ## isReturn
      execute.insert(bus.LOAD_FORMAT_OR_CONTROL) := Mux(isLoad, i(14 downto 12), nonLoadControl)
      val memLoadFormatOrControl = memory.input(bus.LOAD_FORMAT_OR_CONTROL)
      val memIsReturn = !memIsLoad && memLoadFormatOrControl(0)
      val memMachineSubtype = memLoadFormatOrControl(1) // consumed only on xRET
      // All loads write their nonzero destination. The x0 check also
      // prevents forwarding a discarded load through the MEM bypass.
      val memWritesRd = Mux(memIsLoad, memory.input(INSTRUCTION)(11 downto 7).orR,
        memLoadFormatOrControl(2))
      drive(memory, REGFILE_WRITE_VALID, memWritesRd.asBits)
      drive(memory, csr.ENV_CTRL, memIsReturn.asBits)
      drive(memory, csr.SUBTYPE, memMachineSubtype.asBits)
    }
  }
}
