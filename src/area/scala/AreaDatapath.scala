package vexriscv.demo

import spinal.core._
import vexriscv._
import vexriscv.plugin._

import vexriscv.plugin.IntAluPlugin._

// These cells are physical Gowin primitives. The shared registered
// multiplier is defined in ExMulShift.scala.
private class GowinLut(table: Int) extends BlackBox {
  setDefinitionName("LUT4")
  addGeneric("INIT", B(table, 16 bits))
  val I0, I1, I2, I3 = in Bool()
  val F = out Bool()
}
private class AddSubBit(mode: Int = 2) extends BlackBox {
  setDefinitionName("ALU")
  addGeneric("ALU_MODE", mode)
  val I0, I1, I3, CIN = in Bool()
  val SUM, COUT = out Bool()
}
private class WideMux(level: Int) extends BlackBox {
  setDefinitionName(s"MUX2_LUT$level")
  val I0, I1, S0 = in Bool()
  val O = out Bool()
}
private object Cells {
  val sharedAdd = ScopeProperty(false)
  val dualDsp = new ScopeProperty[Boolean]
  // One elaboration setting covers both sides of each LUT5 -> LUT6 cascade,
  // including the SoC and the DSP wrapper. Never mix forced and inferred levels.
  val explicitMuxLut = new ScopeProperty[Boolean]
  def wide(a: Bool, b: Bool, sel: Bool, level: Int = 5): Bool = {
    require(level == 5 || level == 6)
    if (explicitMuxLut.getOrElse(true)) {
      val cell = new WideMux(level)
      cell.I0 := a
      cell.I1 := b
      cell.S0 := sel
      cell.O
    } else Mux(sel, b, a)
  }
  def lut(table: Int, a: Bool, b: Bool, c: Bool, d: Bool): Bool = {
    val cell = new GowinLut(table)
    cell.I0 := a
    cell.I1 := b
    cell.I2 := c
    cell.I3 := d
    cell.F
  }
  // pick selects one of a,b. In fill mode it is the replicated value.
  def select(a: Bool, b: Bool, pick: Bool, fill: Bool): Bool =
    lut(0xf0ca, a, b, pick, fill)

  def sameTag(a: Bits, b: Bits): Bool = {
    def pair(i: Int) = lut(0x8421, a(i), a(i+1), b(i), b(i+1))
    pair(1) && pair(3) && (a(0) === b(0))
  }
}

// Retain the stock transaction and stall protocol, and specialize both
// data paths for the little-endian board. No second writeback mux after MEM.
class AreaDBus(hasReadLuts: Boolean) extends DBusSimplePlugin() {
  object LOAD_FORMAT_OR_CONTROL extends Stageable(Bits(3 bits))
  object FILL extends Stageable(Bool)
  object SIGN extends Stageable(Bool)
  override def build(cpu: VexRiscv): Unit = {
    super.build(cpu)
    import cpu._
    import cpu.config._
    val rs2 = execute.input(RS2)
    val size = dBus.cmd.size
    val half = Mux(size === 0, rs2(7 downto 0), rs2(15 downto 8)) ## rs2(7 downto 0)
    dBus.cmd.data.removeAssignments() := Mux(size(1), rs2(31 downto 16), half) ## half

    memory plug new Area {
      import memory._
      // These bits describe funct3 only for a load. All format-dependent
      // outputs below are qualified by load or by FILL in the DSP.
      val loadFormat = input(LOAD_FORMAT_OR_CONTROL)
      val loadSize = loadFormat(1 downto 0)
      val loadUnsigned = loadFormat(2)
      val ordinary = input(REGFILE_WRITE_DATA)
      val load = input(MEMORY_ENABLE)
      val raw = input(MEMORY_READ_DATA)
      val lane = input(MEMORY_ADDRESS_LOW)
      // Select the byte within each halfword in parallel.
      val loadLo = Mux(lane(0), raw(15 downto 8), raw(7 downto 0))
      val loadHi = Mux(lane(0), raw(31 downto 24), raw(23 downto 16))
      val upper = Mux(lane === 2, raw(31 downto 24), raw(15 downto 8))
      val lb = loadSize === B"00"
      // Determine the sign lane before RAM data arrives. A halfword
      // always takes the high byte of its pair, even on lane zero.
      val odd = lane(0) || !lb
      val loSign = Cells.lut(0xca00, raw(7), raw(15), odd, !loadUnsigned && !lane(1))
      val hiSign = Cells.lut(0xca00, raw(23), raw(31), odd, !loadUnsigned && lane(1))
      val sign = loSign || hiSign
      val writeData = Bits(32 bits)
      // Keep address bits independent of the sign path. The word
      // selector fills bits 31:8 for LB and bits 31:16 for LH.
      insert(FILL) := load && !loadSize(1)
      insert(SIGN) := sign
      val takeUpper = load && !lb
      val takeWord = load && loadSize(1)
      // Group the lower lanes with the forwarded DSP word. Each LUT6
      // selects two local LUT5 outputs. Only a load in lanes 0/1 takes
      // the first pair. Fixed-target builds may lack RAM/APB read LUTs.
      val takeLowPair = load && !lane(1)
      for (i <- 0 until 8) {
        if (hasReadLuts && i < 4) {
          val lowPair = Cells.wide(raw(i), raw(i + 8), lane(0))
          val highOrResult = Cells.wide(ordinary(i), loadHi(i), load)
          writeData(i) := Cells.wide(lowPair, highOrResult, !takeLowPair, level = 6)
        } else {
          val selectedByte = Cells.wide(loadLo(i), loadHi(i), lane(1))
          writeData(i) := Cells.wide(ordinary(i), selectedByte, load)
        }
      }
      for (i <- 8 until 16) {
        if (hasReadLuts) {
          // The second byte comes from lane 3 only at offset 2, including
          // the old unaligned-load behaviour. Pair the existing read LUTs
          // directly. A LUT6 input must come from a LUT5, so pass the DSP
          // byte (including LB sign fill) through its matching local mux.
          val halfByte = Cells.wide(raw(i), raw(i + 16), lane === 2)
          val resultByte = Cells.wide(ordinary(i), False, False)
          writeData(i) := Cells.wide(resultByte, halfByte, takeUpper, level = 6)
        } else writeData(i) := Cells.wide(ordinary(i), upper(i - 8), takeUpper)
      }
      for (i <- 16 until 32)
        writeData(i) := Cells.wide(ordinary(i), raw(i), takeWord)
      output(REGFILE_WRITE_DATA).removeAssignments() := writeData
    }
  }
}

class AreaHazard(bus: DBusSimplePlugin, upperStart: Int) extends HazardSimplePlugin(bypassMemory = true) {
  override def build(pipeline: VexRiscv): Unit = {
    import pipeline._
    import pipeline.config._
    pipeline plug new Area {
      val mem = memory.input(INSTRUCTION)
      val rd = mem(11 downto 7)
      val wr = memory.input(REGFILE_WRITE_VALID) // already excludes x0
      val valid = memory.arbitration.isValid && wr
      val load = memory.input(bus.MEMORY_ENABLE)
      val ready = memory.input(BYPASSABLE_MEMORY_STAGE) &&
        (!load || memory.arbitration.isFiring)
      val forward = memory.output(REGFILE_WRITE_DATA)

      // The falling-edge write has already updated the RF for n-2.
      // Re-read a stalled EX instruction so a retiring producer is visible
      // even after the MEM stage advances to another instruction.
      val ex = execute.input(INSTRUCTION)
      def port(n: Int, lo: Int, key: Stageable[Bits], used: Bool): Bool = {
        val hit = valid && Cells.sameTag(rd, ex(lo, 5 bits))
        // MEM has priority over the synchronous RF. An outstanding load
        // stalls its consumer until the response can be forwarded.
        val rf = execute.insert(key)
        val value = Bits(32 bits)
        val forwardHit = (hit && ready).setName("memHit" + n)
        // Above the PC, JALR and RAS matching never consume the RS1 bits.
        // Only register operands need them. Gate these bits in the same
        // LUT as the bypass mux, leaving all 32 bits intact for MUL/shift.
        val pass = execute.input(SRC1_CTRL) === Src1CtrlEnum.RS
        for (i <- 0 until 32) {
          if (n == 0 && i >= upperStart)
            value(i) := Cells.lut(0xca00, rf(i), forward(i), forwardHit, pass)
          else
            value(i) := Cells.lut(0xcaca, rf(i), forward(i), forwardHit, False)
        }
        execute.input(key).removeAssignments() := value
        hit && !ready && used
      }
      val block1 = port(0, 15, RS1, execute.input(RS1_USE))
      val block2 = port(1, 20, RS2, execute.input(RS2_USE))
      val rawStall = (execute.arbitration.isValid && (block1 || block2)).setName("rawStall")
      execute.arbitration.haltByOther setWhen(rawStall)
    }
  }
}

class AreaSrc(pcWidth: Int) extends SrcPlugin(executeInsertion = true) {
  // U-immediates start at bit 12. At and above this boundary the PC is
  // always zero, so U-type instructions can use the PC slot on input B.
  val upperStart = scala.math.max(12, pcWidth)
  object SHAMT extends Stageable(Bits(5 bits))

  override def build(pipeline: VexRiscv): Unit = {
    import pipeline._
    import pipeline.config._
    execute plug new Area {
      import execute._
      val inst = input(INSTRUCTION)
      val imm = Riscv.IMM(inst)
      val s1 = input(SRC1_CTRL)
      val a = insert(SRC1)
      // Scope the temporary to the low slice so SpinalHDL can inline it.
      locally {
        val lower = Mux(s1 === Src1CtrlEnum.RS, input(RS1), B(0,32 bits)) |
             Mux(s1 === Src1CtrlEnum.PC_INCREMENT, B(4,32 bits), B(0,32 bits)) |
             Mux(s1 === Src1CtrlEnum.IMU, imm.u, B(0,32 bits)) |
             Mux(s1 === Src1CtrlEnum.URS1, inst(19 downto 15).resize(32), B(0,32 bits))
        // Split only the inputs, never the carry chain. In particular the
        // low PC and U-immediate can still carry into the relocated bits.
        // Only RS1 can contribute to bits 5 through 11. Gate those
        // bits after forwarding, retaining RS1 itself for JALR.
        for (i <- 0 until upperStart) {
          if (i >= 5 && i < 12)
            a(i) := Cells.wide(False, input(RS1)(i), s1 === Src1CtrlEnum.RS)
          else a(i) := lower(i)
        }
      }
      if (upperStart < 32) a(31 downto upperStart) := input(RS1)(31 downto upperStart)

      // Upper immediate bits/sign extension and LUI zeroing share LUTs.
      val b = insert(SRC2)
      val zero = input(SRC2_FORCE_ZERO)
      // OP and BRANCH consume rs2. I and S immediates share bits 10:5.
      // Jumps and AUIPC use PC, while LUI clears the low PC slice.
      // With DSP addition, its C input must be zero on MUL/shift.
      // Keep the raw shift amount separately before blanking SRC2.
      val blank = if (Cells.sharedAdd.get) {
        val shift = pipeline.service(classOf[AreaShift])
        input(pipeline.service(classOf[AreaMul]).IS_MUL) ||
          input(shift.SHIFT_CTRL) =/= shift.ShiftCtrlEnum.DISABLE
      } else False
      val rs = !inst(2) && inst(5) && (inst(6) ^ inst(4)) && !blank
      val pc = inst(2) && !zero
      val im = !inst(2) && !rs && !zero && !blank
      // Low immediate bits come from bits 11:7 for stores and 24:20
      // for I-type instructions. A dedicated mux handles the PC.
      val lowImm = Mux(inst(5), inst(11 downto 7), inst(24 downto 20))
      // PC is word aligned. Use the dedicated PC mux only for bits 4:2.
      val altLow = lowImm(4 downto 2) ## Mux(inst(2), B(0, 2 bits), lowImm(1 downto 0))
      // Shifts use the immediate or RS2, never the PC.
      val shamt = insert(SHAMT)
      for (i <- 0 until 5) {
        val alt = if (Cells.sharedAdd.get) {
          val src = Cells.lut(0xcaca, inst(20+i), input(RS2)(i), inst(5), False)
          shamt(i) := src
          val store = inst(5) && !inst(2) && !inst(4) && !inst(6)
          val clear = if (i < 2) inst(2) || zero else zero
          Cells.lut(0xf888, inst(i+7), store, src, !store && !clear && !blank)
        } else {
          val value = Cells.lut(0x00ca, altLow(i), input(RS2)(i), rs, zero)
          shamt(i) := value
          value
        }
        b(i) := (if (i < 2) alt else Cells.wide(alt, input(PC)(i), pc))
      }
      // I and S share bits 10:5. Gate the register and immediate in
      // one LUT, then take the registered PC on the dedicated mux.
      for (i <- 5 to 10) {
        val alt = Cells.lut(0xf888, rs, input(RS2)(i), im, inst(i+20))
        b(i) := Cells.wide(alt, input(PC)(i), pc)
      }
      val fill = !(rs || pc)
      val pick = rs || (im && inst(31))
      // For LUI/AUIPC the high pair is (0, imm.u) instead of (imm.u, 0).
      // PC+4 and zimm still get zero in the upper bits of both operands
      // where required. Register and sign-extended sources are unchanged.
      val upperFill = !(rs || s1 === Src1CtrlEnum.IMU)
      for (i <- 11 until 32) {
        if (i < upperStart) b(i) := Cells.select(input(PC)(i), input(RS2)(i), pick, fill)
        else b(i) := Cells.select(inst(i), input(RS2)(i), pick, upperFill)
      }

      if (!Cells.sharedAdd.get) {
        val sub = input(SRC_USE_SUB_LESS)
        val sum = Bits(32 bits)
        val carry = (0 until 32).foldLeft(sub) { (cin, i) =>
          val cell = new AddSubBit()
          cell.I0 := a(i)
          cell.I1 := b(i)
          cell.I3 := !sub
          cell.CIN := cin
          sum(i) := cell.SUM
          cell.COUT
        }
        insert(SRC_ADD) := sum
        insert(SRC_ADD_SUB) := sum
        insert(SRC_LESS) := !carry ^ (!input(SRC_LESS_UNSIGNED) && (a.msb ^ b.msb))
      }
    }
    decode.insert(SRC2_FORCE_ZERO) := decode.input(SRC_ADD_ZERO) && !decode.input(SRC_USE_SUB_LESS)
  }
}

class AreaAlu(shift: AreaShift, mul: AreaMul, csr: AreaCsr) extends IntAluPlugin {
  override def build(pipeline: VexRiscv): Unit = {
    import pipeline._
    import pipeline.config._
    execute plug new Area {
      import execute._
      val a = input(SRC1)
      val b = input(SRC2)
      // MUL and shifts share the DSP. Their use of the logic LUTs depends on the selected path.
      val dsp = input(mul.IS_MUL) || input(shift.SHIFT_CTRL) =/= shift.ShiftCtrlEnum.DISABLE
      // Reserve CSR accesses for the plugin read path. Bit 4 excludes
      // loads and stores, whose funct3 can otherwise look like SLT or OR.
      val csrRead = input(csr.IS_CSR)
      val ordinary = !dsp && !csrRead && input(INSTRUCTION)(4)
      val bitOp = input(ALU_CTRL) === AluCtrlEnum.BITWISE && ordinary
      val slt = input(ALU_CTRL) === AluCtrlEnum.SLT_SLTU && ordinary
      // XOR=100, OR=110, AND=111. Branch equality uses XOR, CSR
      // reads select AND with zero. MUL and shifts can reuse the LUTs.
      val ins = input(INSTRUCTION)
      val eqBranch = input(BRANCH_CTRL) === BranchCtrlEnum.B && !ins(14)
      val clearUpper = if (Cells.sharedAdd.get) {
        (input(mul.IS_MUL) && !ins(13 downto 12).orR) ||
        (input(shift.SHIFT_CTRL) =/= shift.ShiftCtrlEnum.DISABLE && !ins(14))
      } else False
      val codeLo = csrRead || (bitOp && (!ins(13) || ins(12))) || eqBranch || clearUpper
      val codeHi = csrRead || (bitOp && ins(13)) || (if (Cells.sharedAdd.get) dsp else False)
      val logic = Bits(32 bits)
      // Code 00 computes ~B for subtraction. For MUL/shift, B is
      // zero and the upper DSP needs either A OR 0 or A AND 0.
      val logicTable = if (Cells.sharedAdd.get) 0x8e63 else 0x8e6a
      for (i <- 0 until 32) {
        // Bit 11 feeds the CSR merge on the DSP C input. For bitwise
        // instructions and BEQ/BNE its A operand is always forwarded RS1.
        // Subtraction ignores A here (~B), CSR reads AND with zero, and
        // the upper DSP consumes only bits 31:21 of this logic word.
        // Retain the normal gated SRC1 for the arithmetic and CSR paths.
        val direct = i == 11 && Cells.sharedAdd.get && Cells.explicitMuxLut.getOrElse(true)
        val lhs = if (direct) input(RS1)(i) else a(i)
        logic(i) := Cells.lut(logicTable, lhs, b(i), codeLo, codeHi)
      }
      // On CSR reads SRC2 is zero. AND clears the word while
      // preserving SRC1 for the register or zimm CSR write operand.
      insert(mul.USE_LOGIC) := dsp || bitOp || csrRead
      insert(mul.IS_SLT) := slt
      // Leave the plugin write port at zero unless CsrPlugin overrides
      // it. This lets the mapper remove the mux on all zero CSR bits.
      insert(REGFILE_WRITE_DATA) := B(0,32 bits)
      insert(mul.LOGIC_DATA) := logic
    }
  }
}

class AreaShift extends LightShifterPlugin {
  override def build(pipeline: VexRiscv): Unit = () // shared DSP below
}

class AreaMul(shift: AreaShift) extends Plugin[VexRiscv] {
  object LOGIC_DATA extends Stageable(Bits(32 bits))
  object USE_LOGIC extends Stageable(Bool)
  object IS_SLT extends Stageable(Bool)
  object IS_MUL extends Stageable(Bool)
  object EX_RESULT extends Stageable(Bits(32 bits))
  object READY extends Stageable(Bool)
  override def setup(pipeline: VexRiscv): Unit = {
    import pipeline.config._
    val decoder = pipeline.service(classOf[DecoderService])
    decoder.addDefault(IS_MUL, False)
    decoder.add(Riscv.MULX, List(REGFILE_WRITE_VALID -> True, BYPASSABLE_EXECUTE_STAGE -> False,
      BYPASSABLE_MEMORY_STAGE -> True, RS1_USE -> True, RS2_USE -> True, IS_MUL -> True))
  }
  override def build(pipeline: VexRiscv): Unit = {
    import pipeline._
    import pipeline.config._
    execute plug new Area {
      import execute._
      val op = input(INSTRUCTION)(13 downto 12)
      val ctrl = input(shift.SHIFT_CTRL)
      val active = ctrl =/= shift.ShiftCtrlEnum.DISABLE
      val left = !input(INSTRUCTION)(14)
      // Share the register/immediate selector with the shifter.
      val inst = input(INSTRUCTION)
      val amount = input(pipeline.service(classOf[AreaSrc]).SHAMT).asUInt
      // Negate modulo 32 for SRL/SRA without a second carry chain.
      // Keep the least significant one and invert only the bits above it.
      val index = UInt(5 bits)
      index(0) := amount(0)
      for (i <- 1 until 5)
        index(i) := amount(i) ^ (!left && amount(i-1 downto 0).orR)
      val row = B(1,8 bits) |<< index(4 downto 2)
      val col = B(1,4 bits) |<< index(1 downto 0)
      val factor = Bits(32 bits)
      val mul = input(IS_MUL)
      val enabledCol = Mux(active, col, B(0, 4 bits))
      val zeroShift = row(0) && col(0)
      val pass = if (Cells.sharedAdd.get) !input(USE_LOGIC) else !active
      factor(0) := Mux(mul, input(RS2)(0), pass || (active && zeroShift))
      for (i <- 1 until 32)
        factor(i) := Cells.lut(0x88f0, row(i/4), enabledCol(i%4), input(RS2)(i), !mul)
      // The DSP internal registers hold the EX/MEM result.
      val unit = new ExMulShift
      val bus = pipeline.service(classOf[AreaDBus])
      unit.io.fill := memory.input(bus.FILL)
      unit.io.sign := memory.input(bus.SIGN)
      unit.io.logicData := input(LOGIC_DATA)
      unit.io.csrData := output(REGFILE_WRITE_DATA)
      if (Cells.sharedAdd.get) {
        val a = input(SRC1)
        val b = input(SRC2)
        val sub = input(SRC_USE_SUB_LESS) && !input(USE_LOGIC)
        unit.io.sum := a
        unit.io.rhs := b
        unit.io.sub := sub
        val result = unit.io.live
        insert(SRC_ADD) := result(31 downto 0)
        insert(SRC_ADD_SUB) := result(31 downto 0)
        insert(SRC_LESS) := !result(32) ^ (!input(SRC_LESS_UNSIGNED) && (a.msb ^ b.msb))
      } else unit.io.sum := input(SRC_ADD_SUB)
      unit.io.useLogic := input(USE_LOGIC)
      unit.io.slt := input(IS_SLT)
      unit.io.less := input(SRC_LESS)
      unit.io.factor := factor
      unit.io.op := op
      // Both +amount and -amount modulo 32 have index zero iff amount=0.
      unit.io.zeroShift := zeroShift
      unit.io.mul := mul
      unit.io.shift := active
      unit.io.left := left
      unit.io.arithmetic := inst(30)
      unit.io.ordinaryReady := input(BYPASSABLE_MEMORY_STAGE)
      unit.io.advance := !memory.arbitration.isStuck
      insert(EX_RESULT) := unit.io.writeData
      insert(READY) := unit.io.readyInMem
    }
  }
}
