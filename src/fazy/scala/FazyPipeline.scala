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
      val unsupported = Cells.any5(di(26), di(27), di(28), di(29), di(30)) || di(31) || di(14)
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
      // Decode the saved tags directly. Branch, JAL and JALR are
      // 1001, 1010 and 1011 respectively. 1101 never writes rd.
      val oddFunct7 = code(3) && code(2) && !code(0)
      val memOp = code(3 downto 1) === B"000"
      val intOp = code(3 downto 1) === B"010"
      val jump = code(3 downto 1) === B"101"
      val mul = code === B"1100"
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
      // SLT/SLTI use funct3[0] for unsigned, BLT/BGE use funct3[1].
      // Only these comparisons consume SRC_LESS.
      ex(SRC_LESS_UNSIGNED, Mux(i(4), i(12), i(13)))
      val sub = matches(0x44,0x40) || matches(0x2014,0x2010) || (fn30 && matches(0x4034,0x30))
      ex(SRC_USE_SUB_LESS, sub)
      // Only LUI needs a zero PC slice. Shifts mask the adder's B input in FazySrc.
      ex(src.SRC2_FORCE_ZERO, i(2) && i(5) && !i(6))
      ex(BRANCH_CTRL, ((i(6) && i(3)) || matches(0x1c,4)) ## matches(0x58,0x40))
      // Keep DIV/REM and other unsupported OP encodings out of writeback.
      ex(shift.IS_MUL, mul)
      val shiftOp = intOp && i(13 downto 12) === B"01"
      // After the first step the upper slice holds data. Keep SLL
      // enabled, and use the saved fill for either right shift.
      ex(shift.SHIFT_CTRL, (shiftOp && i(14)) ##
        (shiftOp && (fn30 || (!i(14) && (!high(0) || running)))))
      val nextSerial = execute.input(shift.CONTINUE)
      when(execute.arbitration.isValid && !execute.arbitration.isStuckByOthers &&
          (running || nextSerial)) {
        val fill = Mux(running, bit1, i(14) && fn30 && execute.input(RS1).msb)
        bit1 := nextSerial && Mux(mul, execute.input(shift.MUL_TOP), fill)
      }
      ex(bus.MEMORY_ENABLE, memOp)
      ex(bus.MEMORY_STORE, i(5))
      val isLoad = memOp && !code(0)
      val aluWrite = !code(3) && code(2)
      val nonzeroRd = Cells.any5(i(7), i(8), i(9), i(10), i(11))
      ex(REGFILE_WRITE_VALID, nonzeroRd && (jump || aluWrite || isLoad || mul))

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
      // The result already comes from a level-5 mux. Pair the raw
      // instruction with the same bit's B LUT for the other input.
      def seeded(hi: Int, lo: Int): Bits = {
        val value = Bits(hi-lo+1 bits)
        for (j <- lo to hi) {
          val seed = Cells.leaf(di(j), execute.input(SRC2)(j))
          value(j-lo) := Cells.wide(seed, result(j), execute.arbitration.isValid, 6)
        }
        value
      }
      val middle = seeded(19, 15)
      val nextWord = result(24 downto 20) ## middle ## result(14 downto 0)
      val upper = if (src.shareOffset) {
        // Keep the offset through the redirect and any fetch retries.
        // A stalled data request also needs its original address bits.
        // Only OP, OP-IMM and U-type consume this slice as result
        // data. Serial EX steps update it on every active cycle.
        val active = execute.arbitration.isValid
        val update = active && (aluWrite || mul)
        val field = RegNextWhen(seeded(31, 25), capture || update)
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
