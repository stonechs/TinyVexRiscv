package vexriscv.demo
import spinal.core._
import vexriscv._
import vexriscv.plugin._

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
  def rhsMuxMode(bit: Int): Int = if (bit < 16) 1 else 2
  val wideMuxMode = ScopeProperty(2) // 0: infer, 1: selected paths, 2: all wide() sites
  def wide(a: Bool, b: Bool, sel: Bool, level: Int = 5, minMode: Int = 1): Bool = {
    if (wideMuxMode.get < minMode) return Mux(sel, b, a)
    val cell = new WideMux(level)
    cell.I0 := a
    cell.I1 := b
    cell.S0 := sel
    cell.O
  }
  def lut(table: Int, a: Bool, b: Bool, c: Bool, d: Bool): Bool = {
    val cell = new GowinLut(table)
    cell.I0 := a
    cell.I1 := b
    cell.I2 := c
    cell.I3 := d
    cell.F
  }
  def select(a: Bool, b: Bool, pick: Bool, fill: Bool): Bool =
    lut(0xf0ca, a, b, pick, fill)
}

// Retain the stock transaction and stall protocol, and specialize both
// data paths for the little-endian board. No second writeback mux after MEM.
class FazyDBus extends DBusSimplePlugin() {
  object FILL extends Stageable(Bool)
  object SIGN extends Stageable(Bool)
  override def build(cpu: VexRiscv): Unit = {
    super.build(cpu)
    import cpu._
    import cpu.config._
    val rs2 = execute.input(RS2)
    val size = dBus.cmd.size
    val half = Mux(size === 0, rs2(7 downto 0), rs2(15 downto 8)) ## rs2(7 downto 0)
    val mul = cpu.service(classOf[FazyMul])
    val low = if (mul.dspOutputReg) execute.input(mul.STORE_HALF) else half
    dBus.cmd.data.removeAssignments() := Mux(size(1), rs2(31 downto 16), low) ## low

    memory plug new Area {
      import memory._
      val mem = input(INSTRUCTION)
      val ordinary = input(REGFILE_WRITE_DATA)
      val load = input(MEMORY_ENABLE)
      val raw = input(MEMORY_READ_DATA)
      val lane = input(MEMORY_ADDRESS_LOW)
      // Select the byte within each halfword in parallel.
      val loadLo = Mux(lane(0), raw(15 downto 8), raw(7 downto 0))
      val loadHi = Mux(lane(0), raw(31 downto 24), raw(23 downto 16))
      val byte = Mux(lane(1), loadHi, loadLo)
      val upper = Mux(lane === 2, raw(31 downto 24), raw(15 downto 8))
      val lb = mem(13 downto 12) === B"00"
      val writeData = Bits(32 bits)
      val registered = cpu.service(classOf[FazyMul]).dspOutputReg
      // External FF outputs cannot directly drive a dedicated LUT mux.
      if (!registered) writeData(7 downto 0) := Mux(load, byte, ordinary(7 downto 0))
      val fill = load && !mem(13)
      if (registered) {
        // During narrow loads the feedback LUTs supply the extension
        // byte(s). Its bottom byte still carries the original address.
        insert(FILL) := fill && !execute.arbitration.isValid
        // The DSP already retains the address low bits through MEM.
        // Select the correct sign within each halfword in parallel.
        val odd = mem(12) || lane(0)
        val high = lane(1) && !(mem(12) && lane(0))
        val signLo = Cells.lut(0xca00, raw(7), raw(15), odd, !mem(14) && !high)
        val signHi = Cells.lut(0xca00, raw(23), raw(31), odd, !mem(14) && high)
        insert(SIGN) := signLo || signHi
        // Pair the DSP result with byte 0, then fold byte 1 and the
        // selected high byte into the same dedicated LUT6 writeback mux.
        val otherByte = load && lane.orR
        for (i <- 0 until 8) {
          val base = Cells.wide(ordinary(i), raw(i), load, minMode = 2)
          val highByte = Cells.wide(raw(i + 16), raw(i + 24), lane(0), minMode = 2)
          val other = Cells.wide(highByte, raw(i + 8), !lane(1), minMode = 2)
          writeData(i) := Cells.wide(base, other, otherByte, level = 6, minMode = 2)
        }
        val takeUpper = load && !lb
        val takeWord = load && mem(13)
        val byteMuxLevel = if (cpu.service(classOf[FazySrc]).pcWidth == 13) 6 else 5
        for (i <- 8 until 16) {
          val highByte = Cells.wide(raw(i), raw(i + 16), lane === 2, minMode = 2)
          writeData(i) := Cells.wide(highByte, ordinary(i), !takeUpper, level = byteMuxLevel, minMode = 2)
        }
        for (i <- 16 until 32)
          writeData(i) := Cells.wide(ordinary(i), raw(i), takeWord, minMode = 2)
      } else {
        // Byte loads fill the next eight bits with the sign or zero.
        // Other loads select the upper byte of the addressed halfword.
        val ext = load && lb
        // Compute the extension for bits 15:8 directly from the byte
        // lanes. This path does not wait for the halfword sign selection.
        val selectUpper = {
          val signedByte = load && lb && !mem(14)
          val lo = signedByte && !lane(1)
          val hi = signedByte && lane(1)
          val x = Cells.lut(0xca00, raw(7), raw(15), lane(0), lo)
          val y = Cells.lut(0xca00, raw(23), raw(31), lane(0), hi)
          x || y || (load && !lb)
        }
        for (i <- 8 until 16)
          writeData(i) := Cells.select(ordinary(i), upper(i - 8), selectUpper, ext)
        val sign = !mem(14) && Mux(lb, byte.msb, upper.msb)
        val pick = load && (mem(13) || sign)
        for (i <- 16 until 32)
          writeData(i) := Cells.select(ordinary(i), raw(i), pick, fill)
      }
      output(REGFILE_WRITE_DATA).removeAssignments() := writeData
    }
  }
}

// Insert an EX bubble after every instruction. Decode may advance while
// MEM commits, so the synchronous RF reads after the falling-edge write.
class FazyHazard extends HazardSimplePlugin() {
  override def build(pipeline: VexRiscv): Unit = {
    import pipeline._
    pipeline plug new Area {
      val serialStall = execute.arbitration.isValid.setName("serialStall")
      decode.arbitration.haltByOther setWhen(serialStall)
    }
  }
}

class FazySrc(val pcWidth: Int) extends SrcPlugin(executeInsertion = true) {
  object EX_TARGET extends Stageable(Bool)
  object USE_UPPER extends Stageable(Bool)
  object LOGIC_B extends Stageable(Bits(32 bits))
  object REDIRECT extends Stageable(Bool)
  object PC_INC extends Stageable(Bool)
  object SHAMT extends Stageable(Bits(5 bits))
  // Above both the low 12 bits and the PC, U-immediates can use the PC slot.
  val upperStart = scala.math.max(12, pcWidth)

  override def build(pipeline: VexRiscv): Unit = {
    import pipeline._
    import pipeline.config._
    execute plug new Area {
      import execute._
      val inst = input(INSTRUCTION)
      val imm = Riscv.IMM(inst)
      val s1 = input(SRC1_CTRL)
      val share = pipeline.service(classOf[FazyMul]).dspOutputReg && pcWidth == 13
      insert(USE_UPPER) := s1 === Src1CtrlEnum.IMU
      val a = insert(SRC1)
      val exActive = arbitration.isValid
      // Equality uses the logic path. Unlinked jumps need no link sum.
      // Select the target operands before the comparison resolves.
      val early = insert(EX_TARGET)
      // In this opcode group only jumps with a link write a register.
      early := exActive && inst(6) && !input(REGFILE_WRITE_VALID) &&
        (inst(2) || !inst(14 downto 13).orR)
      val ordinary = exActive && !early
      // MEM redirects and valid EX are mutually exclusive (FazyHazard).
      val redirect = early || input(REDIRECT)
      val seqPc = !exActive && !input(REDIRECT)
      // Only a valid branch/jump can consume the MEM displacement.
      val indirect = inst(2) && !inst(3)
      val lowImm = Mux(inst(5) && !inst(2), inst(11 downto 7), inst(24 downto 20))
      // The B and J displacements share bits 10:5 with I and S. Select
      // the offset on A, saving B's existing PC and RF paths for the base.
      val offset = Mux(inst(3), imm.j_sext, Mux(inst(2), imm.i_sext, imm.b_sext))
      val ordinaryA = input(RS1) |
        Mux(s1 === Src1CtrlEnum.PC_INCREMENT, B(4,32 bits), B(0,32 bits)) |
        Mux(s1 === Src1CtrlEnum.IMU, imm.u, B(0,32 bits))
      for (i <- 0 until pcWidth if !share || i < 3 || i > 10) {
        val disp = if (i == 0) inst(20)
                   else if (i <= 4) lowImm(i)
                   else if (i <= 10) inst(i+20)
                   else if (i == 11) Mux(inst(3), inst(20), Mux(inst(2), inst(31), lowImm(0)))
                   else offset(i)
        // Only JALR may contribute bit zero to the address carry.
        val useDisp = if (i == 0) redirect && indirect else redirect
        val alt = Cells.lut(0xf888, ordinary, ordinaryA(i), useDisp, disp)
        // Share B's PC mux for sequential fetch and EX. Only PC[12:11]
        // still uses the original A-side fetch path.
        a(i) := (if (i == 2) Cells.wide(alt, input(PC_INC), seqPc)
                 else if (i < 11) alt
                 else Cells.wide(alt, decode.input(PC)(i), seqPc))
      }
      // U-immediate bits above the PC are already supplied by B.
      if (pcWidth < upperStart) a(upperStart-1 downto pcWidth) := ordinaryA(upperStart-1 downto pcWidth)
      if (upperStart < 32) a(31 downto upperStart) := input(RS1)(31 downto upperStart)

      // In MEM take PC for B/J, port 2 for JALR, or the low word address for fetch.
      val b = insert(SRC2)
      val useReg = inst(5) && (inst(6) || inst(4))
      val normal = exActive && !inst(2)
      val rs = (normal && useReg) || (redirect && indirect)
      val logicB = insert(LOGIC_B)
      val pc = Mux(ordinary, inst(2) && (inst(6) || !inst(5)), redirect && !indirect)
      val im = normal && !useReg
      val shamt = insert(SHAMT)
      val lowPc = input(PC)
      val usePc = pc || seqPc
      for (i <- 0 to 10) {
        val data = if (i < 5) lowImm(i) else inst(i+20)
        if (share && i >= 3) {
          // Fold the two low immediate sources and their enables into one LUT per bit.
          val disp = if (i < 5) {
            val useLow = inst(5) && !inst(2)
            Cells.lut(0xf888, (im || redirect) && useLow, inst(i+7),
                       (im || redirect) && !useLow, inst(i+20))
          } else Cells.lut(0x8888, im || redirect, data, False, False)
          val regOrImm = Cells.wide(disp, input(RS2)(i), rs)
          // PC[10:3] is already driven by the reconstruction LUTs.
          // Select it directly instead of repeating the immediate mux.
          a(i) := Cells.wide(disp, input(RS1)(i), ordinary)
          b(i) := Cells.wide(regOrImm, lowPc(i), usePc)
          logicB(i) := regOrImm
          if (i < 5) shamt(i) := regOrImm
        } else {
          val alt = Cells.lut(0xf888, rs, input(RS2)(i), im, data)
          if (i < 5) shamt(i) := alt
          logicB(i) := alt
          b(i) := (if (i < 2) alt && !pc else Cells.wide(alt, lowPc(i), usePc))
        }
      }
      val fill = !(rs || pc)
      val pick = rs || (im && inst(31))
      // For LUI/AUIPC the high pair is (0, imm.u) instead of (imm.u, 0).
      // PC+4 and zimm still get zero in the upper bits of both operands
      // where required. Register and sign-extended sources are unchanged.
      // Reuse the same register/immediate choice across the word.
      val upperFill = !(rs || s1 === Src1CtrlEnum.IMU)
      for (i <- 11 until 32) {
        if (i < upperStart) {
          b(i) := Cells.select(input(PC)(i), input(RS2)(i), pick && !pc, fill)
          logicB(i) := (if (share) Cells.wide(pick, input(RS2)(i), rs, minMode = Cells.rhsMuxMode(i))
                        else Mux(rs, input(RS2)(i), inst(31)))
        } else {
          b(i) := (if (share) Cells.wide(pick, input(RS2)(i), rs, minMode = Cells.rhsMuxMode(i))
                   else Cells.select(inst(i), input(RS2)(i), pick, upperFill))
          logicB(i) := b(i)
        }
      }

      val dspAdd = pipeline.service(classOf[FazyMul]).dspOutputReg
      val chainWidth = if (dspAdd) scala.math.max(pcWidth, 13) else 32
      val sub = if (dspAdd) False else ordinary && input(SRC_USE_SUB_LESS)
      val sum = Bits(32 bits)
      val carry = (0 until chainWidth).foldLeft(sub) { (cin, i) =>
        val cell = new AddSubBit()
        cell.I0 := a(i)
        cell.I1 := b(i)
        cell.I3 := !sub
        cell.CIN := cin
        sum(i) := cell.SUM
        cell.COUT
      }
      // For I/S offsets the bits above the PC are all copies of the
      // sign. Only a carry or borrow can change the upper address.
      if (chainWidth < 32) {
        val negative = b(chainWidth-1)
        val up = carry && !negative
        val down = !carry && negative
        for (i <- chainWidth until 32) {
          val toggle = if (i == chainWidth) carry ^ negative else {
            val prefix = a(i-1 downto chainWidth)
            (up && prefix.andR) || (down && !prefix.orR)
          }
          sum(i) := a(i) ^ toggle
        }
      }
      insert(SRC_ADD) := sum
      insert(SRC_ADD_SUB) := sum
      if (!dspAdd) insert(SRC_LESS) := !carry ^ (!input(SRC_LESS_UNSIGNED) && (a.msb ^ b.msb))
    }
    decode.insert(SRC2_FORCE_ZERO) := decode.input(SRC_ADD_ZERO) && !decode.input(SRC_USE_SUB_LESS)
  }
}

class FazyAlu(shift: FazyShift, mul: FazyMul) extends IntAluPlugin {
  override def build(pipeline: VexRiscv): Unit = {
    import pipeline._
    import pipeline.config._
    execute plug new Area {
      import execute._
      // Keep the XOR inputs independent of the low PC/offset muxes.
      val a = input(RS1)
      val b = input(pipeline.service(classOf[FazySrc]).LOGIC_B)
      // On multiply and shift, SRC1 is rs1. Pass it through the fourth
      // logic function to avoid another word-wide mux at the DSP input.
      val dsp = input(mul.IS_MUL) || input(shift.SHIFT_CTRL) =/= shift.ShiftCtrlEnum.DISABLE
      // Both predicates exclude shift funct3 values 001 and 101.
      // Only the multiply flag is needed to disambiguate the OP group.
      val inst = input(INSTRUCTION)
      def integer = if (mul.dspOutputReg) inst(4) && !inst(2) else !inst(2)
      def excludeMul = if (mul.dspOutputReg) !input(mul.IS_MUL) else !dsp
      val bitOp = integer && inst(14) && (inst(13) || !inst(12)) && excludeMul
      val slt = integer && !inst(14) && inst(13) && excludeMul
      // Only the unlinked conditional early target needs an XOR here.
      // Ordered branches need code 00 to pass rs1 to the DSP adder.
      def compareEq = if (mul.dspOutputReg) input(pipeline.service(classOf[FazySrc]).EX_TARGET) && !inst(2)
                      else inst(6 downto 2) === B"11000"
      val codeLo = compareEq || (bitOp && (!inst(13) || inst(12)))
      val codeHi = bitOp && inst(13)
      val logic = Bits(32 bits)
      // Code 00 passes rs1 into the DSP or clears the ordinary OR input.
      val logicTable = if (mul.dspOutputReg) 0x8e6a else 0x8e60
      for (i <- 0 until 32)
        logic(i) := Cells.lut(logicTable, a(i), b(i), codeLo, codeHi)
      if (mul.dspOutputReg) {
        insert(mul.LOGIC_DATA) := logic
        insert(mul.USE_LOGIC) := dsp || bitOp
        insert(mul.IS_SLT) := slt
      } else {
        insert(mul.USE_SUM) := !dsp && !bitOp && !slt
        insert(mul.LOGIC_OR_SLT) := logic | (slt && input(SRC_LESS)).asBits.resize(32)
      }
      insert(REGFILE_WRITE_DATA) := B(0,32 bits)
    }
  }
}

class FazyShift extends LightShifterPlugin {
  override def build(pipeline: VexRiscv): Unit = () // shared DSP below
}

class FazyMul(shift: FazyShift, val dspOutputReg: Boolean) extends Plugin[VexRiscv] {
  object STORE_HALF extends Stageable(Bits(16 bits))
  var storeSource: Bits = null
  object USE_SUM extends Stageable(Bool)
  object LOGIC_OR_SLT extends Stageable(Bits(32 bits))
  def branchLogic = if (dspOutputReg) LOGIC_DATA else LOGIC_OR_SLT
  object USE_LOGIC extends Stageable(Bool)
  object IS_SLT extends Stageable(Bool)
  object LOGIC_DATA extends Stageable(Bits(32 bits))
  object IS_MUL extends Stageable(Bool)
  object SAVED_IMM extends Stageable(Bits(15 bits))
  object LOAD_LANE extends Stageable(Bits(2 bits))
  object EX_RESULT extends Stageable(Bits(32 bits))
  override def setup(pipeline: VexRiscv): Unit = {
    import pipeline.config._
    val decoder = pipeline.service(classOf[DecoderService])
    decoder.addDefault(IS_MUL, False)
    decoder.add(Riscv.MULX, List(REGFILE_WRITE_VALID -> True, IS_MUL -> True))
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
      // Shifts use the register/immediate selection before the PC mux.
      val inst = input(INSTRUCTION)
      val amount = input(pipeline.service(classOf[FazySrc]).SHAMT).asUInt
      // Negation modulo 32 retains the least significant one and
      // complements all bits above it. Share the low prefix across lanes.
      val index = UInt(5 bits)
      index(0) := amount(0)
      for (i <- 1 until 5)
        index(i) := amount(i) ^ (!left && amount(i-1 downto 0).orR)
      val row = B(1,8 bits) |<< index(4 downto 2)
      val col = B(1,4 bits) |<< index(1 downto 0)
      val factor = Bits(32 bits)
      // Scala elaboration emits one implementation. Keep stable RTL
      // hierarchy names for the timing reports and clocked testbenches.
      if (dspOutputReg) {
        val mul = input(IS_MUL)
        val bus = pipeline.service(classOf[FazyDBus])
        val store = input(bus.MEMORY_ENABLE) && input(bus.MEMORY_STORE)
        val sb = store && inst(13 downto 12) === B"00"
        // MUL starts with Yhi. High products start with Ylo.
        // A right shift by 1..16 already fits the upper DSP window.
        val second = RegInit(False).setName("dual18Second")
        val extra = mul || (active && inst(14) && amount(4) && amount(3 downto 0).orR)
        val first = (arbitration.isValid && !second && extra).setName("dual18First")
        arbitration.haltItself setWhen(first)
        val advance = !memory.arbitration.isStuck && (first || !arbitration.isStuck)
        // EX and MEM never overlap. The second-beat flag also lifts
        // a large left shift in MEM, then clears before the next EX.
        val lift = active && !inst(14) && amount(4)
        when(advance) { second := first || (arbitration.isValid && lift) }
        val upper = Mux(mul, op.orR, active && inst(14) && (second || amount.orR))
        val highWord = RegNextWhen(arbitration.isValid && upper, advance).setName("dual18High")
        val passLo = arbitration.isValid && (store || mul)
        val passHi = arbitration.isValid && (store || (mul && (op.orR === second)))
        // Decode the one-hot shift as a 4x4 grid. LUT 0xf888 selects
        // (row & column) | (data & passLo). SB takes the completed
        // low byte as data for the next byte. The high halfword mux
        // shares each lane LUT with the RAM write path.
        // In arithmetic mode the signed multiplier is +1 or -1.
        // Share the existing row/column factor decoder for all ones.
        val subtract = input(SRC_USE_SUB_LESS) && !input(USE_LOGIC)
        // The low two bits select a column. Negation modulo 4
        // exchanges columns 1 and 3. Subtraction enables all four.
        val columns = Bits(4 bits)
        for (i <- 0 until 4) {
          val table = 0xff00 | (1 << i) | (1 << (4 + ((4 - i) & 3)))
          columns(i) := Cells.lut(table, amount(0), amount(1), inst(14), subtract)
        }
        val lanes = Bits(4 bits)
        // Right shift uses -row with a borrow from the low two bits.
        val borrow = amount(1 downto 0).orR
        for (i <- 0 until 4) {
          val rowTable = (1 << i) | (1 << (4 + i)) |
                         (1 << (8 + ((4 - i) & 3))) | (1 << (15 - i))
          val hit = Cells.lut(rowTable, amount(2), amount(3), borrow, inst(14))
          lanes(i) := arbitration.isValid && (subtract || (active && !second && hit))
        }
        for (i <- 0 until 16) {
          val data = if (i < 8) input(RS2)(i)
                     else Cells.wide(input(RS2)(i), factor(i-8), sb, minMode = 2)
          val lane = Cells.lut(0xf888, lanes(i/4), columns(i%4), data, passLo)
          factor(i) := lane
          factor(i+16) := Cells.wide(lane, input(RS2)(i+16), passHi, minMode = 2)
        }
        insert(STORE_HALF) := factor(15 downto 0)
        storeSource = out(Bits(16 bits)).setName("storeSource")
        storeSource := factor(31 downto 16)
        val source = pipeline.service(classOf[FazySrc])
        val joinUpper = source.pcWidth == 13
        val unit = new ExMulShift(joinUpper)
        unit.setName("execute_FazyMul_unit")
        unit.io.factor := factor(31 downto 16)
        // Only comparisons consume arithmetic bit 32. The unsigned flag
        // is funct3 bit 0 for SLT/SLTI and bit 1 for ordered branches.
        val signedCompare = !Mux(inst(4), inst(12), inst(13))
        unit.io.signedA := Mux(input(USE_LOGIC), inst(30) || (mul && op.xorR), signedCompare)
        unit.io.signedB := subtract || (second && op === B"01")
        unit.io.left := second && !highWord
        unit.io.right := highWord
        unit.io.ordinary := !(mul || active)
        val di = decode.output(INSTRUCTION)
        unit.io.execute := arbitration.isValid
        insert(LOAD_LANE) := unit.io.addressLane
        unit.io.preload := di(19 downto 15) ## di(31) ## di(29 downto 26) ## di(24 downto 20)
        insert(SAVED_IMM) := unit.io.immediate
        unit.io.clear := !arbitration.isValid && !memory.arbitration.isStuck && !decode.arbitration.isFiring
        unit.io.logicData := input(LOGIC_DATA)
        unit.io.useLogic := input(USE_LOGIC)
        if (joinUpper) {
          // Reuse the logic LUTs for RS1 on the feedback MUX5s.
          // Bit 12 also carries the low bit of a U immediate.
          val bit2 = input(RS1)(2) || (input(SRC1_CTRL) === Src1CtrlEnum.PC_INCREMENT)
          unit.io.lhs := input(SRC1)(31 downto 16) ## input(LOGIC_DATA)(15 downto 13) ##
                         (input(RS1)(12) || (input(source.USE_UPPER) && inst(12))) ##
                         input(LOGIC_DATA)(11 downto 3) ##
                         bit2 ## input(SRC1)(1 downto 0)
          // Upper bits of the address chain are independent of SRC2.
          // At the DSP input, combine U immediates and bitwise results
          // with the shared register / sign-extension path.
          unit.io.rhs(12 downto 0) := input(SRC2)(12 downto 0)
          val useOther = input(USE_LOGIC) || input(source.USE_UPPER)
          for (i <- 13 until 32) {
            val other = Cells.wide(inst(i), input(LOGIC_DATA)(i), input(USE_LOGIC), minMode = Cells.rhsMuxMode(i))
            unit.io.rhs(i) := Cells.wide(input(SRC2)(i), other, useOther, level = 6, minMode = Cells.rhsMuxMode(i))
          }
        } else {
          unit.io.lhs := input(SRC1)
          unit.io.rhs := input(SRC2)
        }
        unit.io.slt := input(IS_SLT)
        insert(SRC_LESS) := unit.io.less
        unit.io.fill := memory.input(bus.FILL)
        unit.io.sign := memory.input(bus.SIGN)
        unit.io.advance := advance
        insert(EX_RESULT) := unit.io.writeData
      } else {
        for (i <- 0 until 32)
          factor(i) := Cells.lut(0x88f0, row(i/4), col(i%4), input(RS2)(i), active)
        // Keep the DSP and its high/low mux together across synthesis.
        val unit = new ExMulShiftExternal
        unit.setName("execute_FazyMul_unit")
        unit.io.rs1 := input(RS1)
        unit.io.factorOrRs2 := factor
        unit.io.op := op
        unit.io.isProduct := inst(25)
        // Both +amount and -amount modulo 32 have index zero iff amount=0.
        unit.io.zeroShift := row(0) && col(0)
        unit.io.mul := input(IS_MUL)
        unit.io.shift := active
        unit.io.left := left
        unit.io.arithmetic := inst(30)
        unit.io.ordinary := output(REGFILE_WRITE_DATA) | input(LOGIC_OR_SLT)
        unit.io.sum := input(SRC_ADD_SUB)
        unit.io.useSum := input(USE_SUM)
        insert(EX_RESULT) := unit.io.writeData
      }
    }
  }
}
