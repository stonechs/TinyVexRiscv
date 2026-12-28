package vexriscv.demo

import spinal.core._
import vexriscv._
import vexriscv.plugin._

// Replace the default Pipeline register driver, leaving Stage.input and
// Stage.output intact for consumers and conditional overrides. This avoids
// carrying a second copy of control alongside the registered instruction.
class FazyPipeline(bus: DBusSimplePlugin, src: FazySrc,
                   shift: FazyShift) extends Plugin[VexRiscv] {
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
      // EX owns the adder for the entire instruction. Even on its last
      // cycle keep the next instruction in Decode. The normal MEM stall
      // propagation further delays issue until a pending load can commit.
      decode.arbitration.haltItself setWhen(execute.arbitration.isValid)

      // Encode the supported major opcodes in four bits before the EX register.
      val di = decode.output(INSTRUCTION)
      val op = di(6) ## di(4) ## di(2) ## (di(5) ^ di(3))
      // Capture the instruction and RF operands together with the fetch advance.
      // A redirect flushes Decode, keeping the old EX inputs for its target.
      val capture = decode.arbitration.isFiring
      drive(execute, PC, execute.input(pipeline.service(classOf[FazyFetch]).SHARED_PC).asBits)
      // Two unused major codes distinguish Zmmul and reserved odd
      // OP encodings. Retain that decision when the first EX step
      // replaces the instruction's entire funct7 with result data.
      val oddOp = op === B"0101" && di(25)
      val unsupported = di(31 downto 26).orR || di(14)
      // Keep SYSTEM and other non-integer majors out of the two tags.
      val normal = Mux(op(3) && op(2), B"1101", op)
      val encoded = Mux(oddOp, B"11" ## unsupported ## False, normal)
      val saved = RegNextWhen(di(31 downto 7) ## encoded(3 downto 2) ## encoded(0), capture)
      // OP, OP-IMM and the valid multiply tag all have code bit 1 clear.
      // Borrow it for the carry/fill only during serial EX. Decode it as
      // zero throughout that interval, and restore zero before MEM.
      val running = execute.input(shift.RUNNING)
      val bit1 = Reg(Bool())
      when(capture) { bit1 := encoded(1) }
      val code = saved(2 downto 1) ## (bit1 && !running) ## saved(0)
      execute.insert(shift.TOP_BIT) := bit1
      val oddFunct7 = code(3) && code(2) && !code(0)
      val op4 = Mux(oddFunct7, B"0101", code)
      val op3 = (op4(3) && !op4(0)) || (!op4(3) && !op4(2) && op4(1))
      val op5 = op4(3) || (op4(2) && op4(0)) || (!op4(1) && op4(0))
      val opcode = op4(3) ## op5 ## op4(2) ## op3 ## op4(1) ## B"11"
      drive(execute, INSTRUCTION, saved(27 downto 3) ## opcode)
      val i = execute.input(INSTRUCTION)
      val high = execute.input(src.HIGH_IMM)
      val fn30 = high(5)
      def matches(mask: Long, value: Long) = (i & B(mask,32 bits)) === B(value,32 bits)
      def ex[T <: Data](key: Stageable[T], value: Data): Unit = drive(execute,key,value.asBits)

      // These reduced masks depend on the RV32I + Zmmul decoder and the
      // absence of C, DIV, atomics and user/supervisor modes on this board.
      ex(SRC1_CTRL, (!i(4) && i(2)) ## (!i(6) && i(2)))
      ex(SRC2_CTRL, (i(2) || i(6 downto 4) === B"010") ## (i(2) || !i(5)))
      ex(SRC_LESS_UNSIGNED, matches(0x2010,0x2000) || matches(0x5000,0x1000))
      val sub = matches(0x44,0x40) || matches(0x2014,0x2010) || (fn30 && matches(0x4034,0x30))
      ex(SRC_USE_SUB_LESS, sub)
      // Only LUI needs a zero PC slice. Shifts mask the adder's B input in FazySrc.
      ex(src.SRC2_FORCE_ZERO, i(2) && i(5) && !i(6))
      ex(BRANCH_CTRL, ((i(6) && i(3)) || matches(0x1c,4)) ## matches(0x58,0x40))
      // Keep DIV/REM and other unsupported OP encodings out of writeback.
      val mul = code === B"1100"
      ex(shift.IS_MUL, mul)
      val shiftOp = !oddFunct7 && matches(0x3054,0x1010)
      // After the first step the upper slice holds data. Keep SLL
      // enabled, and use the saved fill for either right shift.
      ex(shift.SHIFT_CTRL, (shiftOp && i(14)) ##
        (shiftOp && (fn30 || (!i(14) && (!high(0) || running)))))
      val ctrl = execute.input(shift.SHIFT_CTRL)
      val serial = mul || ctrl =/= shift.ShiftCtrlEnum.DISABLE
      when(execute.arbitration.isValid && serial && !execute.arbitration.isStuckByOthers) {
        when(execute.arbitration.isFiring) {
          bit1 := False
        } elsewhen(mul) {
          bit1 := execute.input(shift.MUL_TOP)
        } elsewhen(!running) {
          bit1 := ctrl === shift.ShiftCtrlEnum.SRA && execute.input(RS1).msb
        }
      }
      ex(bus.MEMORY_ENABLE, matches(0x58,0))
      ex(bus.MEMORY_STORE, i(5))
      // The reconstructed opcodes split at bit 6. In the high group
      // only jumps write a link. In the low group bit 4 covers integer
      // and U-type results. Reuse the bus decode for the remaining loads.
      def isLoad = execute.input(bus.MEMORY_ENABLE) && !execute.input(bus.MEMORY_STORE)
      ex(REGFILE_WRITE_VALID, i(11 downto 7).orR &&
        Mux(i(6), i(2) || i(3), i(4) || isLoad) && (!oddFunct7 || mul))

      // Decode cannot replace the saved EX instruction before MEM commits.
      // Keep using its rd, load format and decoded enables through any wait.
      drive(memory, INSTRUCTION, i)
      drive(memory, REGFILE_WRITE_VALID, execute.input(REGFILE_WRITE_VALID).asBits)
      drive(memory, bus.MEMORY_ENABLE, isLoad.asBits)
      drive(memory, bus.MEMORY_STORE, B"0")

      // Loads already select the unmodified adder result, including lane bits.
      val advance = !memory.arbitration.isStuck
      // MEM writes on the falling edge before Decode issues. In a free
      // EX slot seed the U-immediate field for the following instruction.
      // A blocked load holds the entire word, including the lane bits.
      val result = execute.output(REGFILE_WRITE_DATA)
      val middle = Mux(execute.arbitration.isValid, result(19 downto 15), di(19 downto 15))
      val nextWord = result(24 downto 20) ## middle ## result(14 downto 0)
      val upper = if (src.shareOffset) {
        // Keep the offset through the redirect and any fetch retries.
        // A stalled data request also needs its original address bits.
        // Only OP, OP-IMM and U-type consume this slice as result
        // data. Serial EX steps update it on every active cycle.
        val active = execute.arbitration.isValid
        val update = active && !i(6) && i(4)
        val seed = di(31 downto 25)
        val field = RegNextWhen(Mux(active, result(31 downto 25), seed), capture || update)
        execute.insert(src.HIGH_IMM) := field
        field
      } else {
        execute.insert(src.HIGH_IMM) := i(31 downto 25)
        RegNextWhen(result(31 downto 25), advance)
      }
      drive(memory, REGFILE_WRITE_DATA, upper ## RegNextWhen(nextWord, advance))
      drive(memory, bus.MEMORY_ADDRESS_LOW, memory.input(REGFILE_WRITE_DATA)(1 downto 0))
    }
  }
}
