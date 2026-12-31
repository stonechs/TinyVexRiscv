package vexriscv.demo

import spinal.core._
import vexriscv._
import vexriscv.plugin._

// Replace the default Pipeline register driver, leaving Stage.input and
// Stage.output intact for consumers and conditional overrides. This avoids
// carrying a second copy of control alongside the registered instruction.
class FazyPipeline(bus: FazyDBus, src: FazySrc,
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
      // cycle hold the current IRAM word. The normal MEM stall
      // propagation further delays issue until a pending load can commit.
      decode.arbitration.haltItself setWhen(execute.arbitration.isValid)

      // Decode, EX and MEM all see the held IRAM output. A new word
      // appears only after the previous falling-edge write has sampled it.
      val di = decode.output(INSTRUCTION)
      val op = di(6) ## di(4) ## di(2) ## (di(5) ^ di(3))
      val fetch = pipeline.service(classOf[FazyFetch])
      drive(execute, PC, execute.input(fetch.SHARED_PC).asBits)
      // C2 shares the expanded instruction and major opcode with the
      // integer decoder. RV32C never expands to an OP with bit 25 set.
      // Other RVC profiles retain their parallel native control path.
      val nativeControl = fetch.compressed && !fetch.expandedMul
      val m = if (nativeControl) execute.input(fetch.NATIVE) else di
      val major = if (nativeControl) m(6) ## m(4) ## m(2) ## (m(5) ^ m(3)) else op
      val oddOp = major === B"0101" && m(25)
      val unsupported = m(31 downto 26).orR || m(14)
      // Decode the major directly. OP with bit 25 set is either a
      // supported multiply or excluded from normal ALU writeback.
      val running = execute.input(shift.RUNNING)
      val topOrRedirect = if (!Ff50.packed) RegInit(False) else null
      val direct = fetch.directCtrl
      val shortCtrl = if (direct) execute.input(fetch.SHORT_CTRL) else null
      val nativeMem = if (direct) (m(1 downto 0) === 3 && major(3 downto 1) === B"000") else null
      val memOp = if (direct) nativeMem || shortCtrl(2 downto 1).orR else op(3 downto 1) === B"000"
      val intOp = op(3 downto 1) === B"010" && !oddOp
      val jump = op(3 downto 1) === B"101"
      val mul = oddOp && !unsupported
      drive(execute, INSTRUCTION, di)
      val i = execute.input(INSTRUCTION)
      val fn30 = i(30)
      def matches(mask: Long, value: Long) = (i & B(mask,32 bits)) === B(value,32 bits)
      def ex[T <: Data](key: Stageable[T], value: Data): Unit = drive(execute,key,value.asBits)

      // These reduced masks depend on the RV32I + Zmmul decoder and the
      // absence of DIV, atomics and user/supervisor modes. RVC is expanded upstream.
      ex(SRC1_CTRL, (!i(4) && i(2)) ## (!i(6) && i(2)))
      ex(SRC2_CTRL, (i(2) || i(6 downto 4) === B"010") ## (i(2) || !i(5)))
      // SLT/SLTI use funct3[0] for unsigned, BLT/BGE use funct3[1].
      // Only these comparisons consume SRC_LESS.
      ex(SRC_LESS_UNSIGNED, Mux(i(4), i(12), i(13)))
      // Branches compare by subtraction. Only SLT(U), SLTI(U) and SUB
      // need subtract in the integer ALU. MUL overrides this in FazySrc.
      val sub = matches(0x44,0x40) || (matches(0x4014,0x10) && (i(13) || (fn30 && i(5))))
      ex(SRC_USE_SUB_LESS, sub)
      // Only LUI needs a zero PC slice. Shifts mask the adder's B input in FazySrc.
      ex(src.SRC2_FORCE_ZERO, i(2) && i(5) && !i(6))
      if (direct) {
        val nativeBranch = ((m(6) && m(3)) || m(4 downto 2) === B"001") ##
          (m(6) && !m(4) && !m(3))
        ex(BRANCH_CTRL, nativeBranch | shortCtrl(6 downto 5))
      } else ex(BRANCH_CTRL, ((i(6) && i(3)) || matches(0x1c,4)) ## matches(0x58,0x40))
      // Keep DIV/REM and other unsupported OP encodings out of writeback.
      ex(shift.IS_MUL, mul)
      val shiftOp = intOp && i(13 downto 12) === B"01"
      if (direct) {
        val nShift = major(3 downto 1) === B"010" && !oddOp && m(13 downto 12) === B"01"
        val nativeShift = (nShift && m(14)) ## (nShift && (m(30) || (!m(14) && !m(25))))
        ex(shift.SHIFT_CTRL, nativeShift | shortCtrl(4 downto 3))
      } else ex(shift.SHIFT_CTRL, (shiftOp && i(14)) ##
        (shiftOp && (fn30 || (!i(14) && !i(25)))))
      val nextSerial = execute.input(shift.CONTINUE)
      def serialBit(previous: Bool): Bool = {
        val fill = Mux(execute.input(shift.REVERSE), execute.input(shift.MUL_BIT),
          Mux(running, previous, i(14) && fn30 && execute.input(RS1).msb))
        val mulTop = Mux(i(13 downto 12).orR, execute.input(shift.MUL_TOP),
          !running && !execute.input(RS1).msb)
        Mux(mul, mulTop, fill)
      }
      if (!Ff50.packed) {
        execute.insert(shift.TOP_BIT) := topOrRedirect
        execute.insert(fetch.TARGET_PENDING) := topOrRedirect
        val serialAdvance = execute.arbitration.isValid && !execute.arbitration.isStuckByOthers
        serialAdvance.setName("when_FazyPipeline_l75")
        when(serialAdvance) {
          topOrRedirect := nextSerial && serialBit(topOrRedirect)
        }
        when(execute.input(fetch.FETCHED)) { topOrRedirect := False }
        when(execute.input(fetch.REDIRECT)) { topOrRedirect := True }
      }
      ex(bus.MEMORY_ENABLE, memOp)
      ex(bus.MEMORY_STORE, i(5))
      val isLoad = if (direct) (nativeMem && !major(0)) || shortCtrl(2) else memOp && !op(0)
      val aluWrite = !op(3) && op(2) && !oddOp
      val nonzeroRd = if (fetch.compactRf) execute.input(fetch.RF_FIELDS)(4 downto 0).orR
        else i(11 downto 7).orR
      // Preserve the original expression (and thus the generated RTL
      // digest) for the reference layout and the immediate-only build.
      val keepExpression = fetch.stepName.isEmpty || fetch.stepName == "a" || fetch.expandedMul
      val writes = if (direct) {
        val nAlu = !major(3) && major(2) && !oddOp
        shortCtrl(0) || nAlu || major(3 downto 1) === B"101" || isLoad || mul
      } else if (keepExpression) null
        else jump || aluWrite || isLoad || mul
      if (keepExpression)
        ex(REGFILE_WRITE_VALID, nonzeroRd && (jump || aluWrite || isLoad || mul))
      else ex(REGFILE_WRITE_VALID, nonzeroRd && writes)

      // Once DO changes, a new load must not stall the preceding MEM
      // between its falling-edge commit and rising-edge retirement.
      val committed = execute.input(fetch.FETCHED)
      drive(memory, INSTRUCTION, i)
      drive(memory, REGFILE_WRITE_VALID, execute.input(REGFILE_WRITE_VALID).asBits)
      memory.insert(bus.LOAD_DATA) := isLoad
      // PMB always responds in MEM. LOAD_DATA still selects writeback.
      // Keep the legacy stall expression inline for the audited mapping.
      val waitForLoad = if (Ff50.unified) False else null
      drive(memory, bus.MEMORY_ENABLE, (if (Ff50.unified) waitForLoad else isLoad && !committed).asBits)
      drive(memory, bus.MEMORY_STORE, B"0")

      // Loads already select the unmodified adder result, including lane bits.
      val advance = !memory.arbitration.isStuck
      val raw = if (Ff50.packed) execute.output(REGFILE_WRITE_DATA) else null
      val result = if (Ff50.packed) {
        // The next iteration discards bit 0 on a right shift and bit 31
        // on a left shift. Reuse that bit for carry/fill or low-MUL inhibit.
        // No packing on the final cycle, including shifts by zero.
        val right = execute.input(shift.RIGHT)
        val feedback = memory.input(REGFILE_WRITE_DATA)
        val hold = serialBit(Mux(right, feedback(0), feedback(31)))
        val word = Bits(32 bits)
        word := raw
        // Keep generated names stable for both measured layouts.
        val serialLine = if (fetch.compressed) 122 else 118
        when((nextSerial && right).setName(s"when_FazyPipeline_l$serialLine")) { word(0) := hold }
        when((nextSerial && !right).setName(s"when_FazyPipeline_l${serialLine+1}")) { word(31) := hold }
        word
      } else execute.output(REGFILE_WRITE_DATA)
      // Only a load waiting for its response can stall MEM. Its writeback
      // comes from the bus, so only the address lane must survive the wait.
      val upper = RegNext(result(31 downto 2))
      val lane = RegNextWhen(result(1 downto 0), advance)
      drive(memory, REGFILE_WRITE_DATA, upper ## lane)
      drive(memory, bus.MEMORY_ADDRESS_LOW, memory.input(REGFILE_WRITE_DATA)(1 downto 0))
    }
  }
}
