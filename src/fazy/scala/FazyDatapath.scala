package vexriscv.demo

import spinal.core._
import vexriscv._
import vexriscv.plugin._

// Explicit Gowin cells for combinational datapath logic.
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
  // The _12 suffix enables the two previously tested EX changes together.
  val cPortTrial = sys.env.getOrElse("ATTO_CPORT", "base")
  def decodePair = heldIram.get && cPortTrial.endsWith("_12")
  // Elaboration-local choice shared by the SoC and its CPU subcomponents.
  val explicitMux2 = ScopeProperty(true)
  val sharedAdd = ScopeProperty(false)
  val heldIram = ScopeProperty(false)
  def preloadWidth = if (heldIram.get) 24 else 17
  def rfSecondAddress(di: Bits) = Mux(di(2), di(19 downto 15), di(24 downto 20))
  def encodeWord(di: Bits) = di(31 downto 7) ## di(6) ## di(4) ## di(2) ## (di(5) ^ di(3))

  def wide(a: Bool, b: Bool, sel: Bool, level: Int = 5): Bool = {
    if (explicitMux2.get) {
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
        // The result LUTs fill the extension bytes. The bottom
        // byte of the DSP result still carries the original address.
        insert(FILL) := fill
        // The low result byte is independent of sign fill. Loads can
        // therefore reuse bit 7 directly, even during a pending read.
        val halfSign = Mux(lane === 2, raw(31), raw(15))
        if (Cells.sharedAdd.get && !Cells.explicitMux2.get) {
          // Inferred muxes put the full byte writeback selection on the
          // RAM-to-RF half-cycle path. Select the sign in parallel instead.
          // Preserve the original halfword lane rule even for lane 3.
          val high = lane(1) && (lb || !lane(0))
          val odd = !lb || lane(0)
          val loSign = Cells.lut(0xca00, raw(7), raw(15), odd, !high && !mem(14))
          val hiSign = Cells.lut(0xca00, raw(23), raw(31), odd, high && !mem(14))
          insert(SIGN) := loSign || hiSign
        } else insert(SIGN) := !mem(14) && Mux(lb, writeData(7), halfSign)
        // Pair the DSP result with byte 1. The other LUT6 input
        // selects byte 0 or one of the two bytes in the upper half.
        val otherByte = load && lane =/= 1
        for (i <- 0 until 8) {
          val base = Cells.wide(ordinary(i), raw(i + 8), load)
          // Infer the byte 2/3 selector. Only the two inputs of the
          // final LUT6 mux need dedicated LUT5 muxes.
          val highByte = Mux(lane(0), raw(i + 24), raw(i + 16))
          val other = Cells.wide(highByte, raw(i), !lane(1))
          writeData(i) := Cells.wide(base, other, otherByte, level = 6)
        }
        val takeUpper = load && !lb
        val takeWord = load && mem(13)
        for (i <- 8 until 16) {
          // Infer the halfword byte selector so the packer can place it
          // independently of the final RAM versus DSP writeback mux.
          val highByte = Mux(lane === 2, raw(i + 16), raw(i))
          writeData(i) := Cells.wide(highByte, ordinary(i), !takeUpper)
        }
        for (i <- 16 until 32)
          writeData(i) := Cells.wide(ordinary(i), raw(i), takeWord)
      } else {
        val sign = !mem(14) && Mux(lb, byte.msb, upper.msb)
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
        val pick = load && (mem(13) || sign)
        for (i <- 16 until 32)
          writeData(i) := Cells.select(ordinary(i), raw(i), pick, fill)
      }
      output(REGFILE_WRITE_DATA).removeAssignments() := writeData
    }
  }
}

// While EX is occupied, hold Decode regardless of source and destination.
// A stalled MEM already holds upstream stages. On its final cycle the RF
// writes on the falling edge before the next EX read on the rising edge.
class FazyHazard extends HazardSimplePlugin() {
  override def build(pipeline: VexRiscv): Unit = {
    import pipeline._
    pipeline plug new Area {
      val serialStall = Bool().setName("serialStall")
      serialStall := execute.arbitration.isValid
      decode.arbitration.haltByOther setWhen(serialStall)
    }
  }
}

class FazySrc(pcWidth: Int) extends SrcPlugin(executeInsertion = true) {
  object LOW_IMM extends Stageable(Bits(5 bits))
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
      val a = insert(SRC1)
      // Scope the temporary to the low slice so SpinalHDL can inline it.
      locally {
        val lower = input(RS1) |
             Mux(s1 === Src1CtrlEnum.PC_INCREMENT, B(4,32 bits), B(0,32 bits)) |
             Mux(s1 === Src1CtrlEnum.IMU, imm.u, B(0,32 bits))
        // Split only the inputs, never the carry chain. In particular the
        // low PC and U-immediate can still carry into the relocated bits.
        a(upperStart-1 downto 0) := lower(upperStart-1 downto 0)
      }
      // For PC+4 and U-type additions, port 1 reads x0. Keep a single
      // full-width carry chain and connect its upper A bits directly.
      if (upperStart < 32) a(31 downto upperStart) := input(RS1)(31 downto upperStart)

      // Upper immediate bits/sign extension and LUI zeroing share LUTs.
      val b = insert(SRC2)
      val zero = input(SRC2_FORCE_ZERO)
      // OP and BRANCH consume rs2. I and S immediates share bits 10:5.
      // Jumps and AUIPC use PC, while LUI clears the low PC slice.
      val isRs = !inst(2) && inst(5) && (inst(6) || inst(4))
      // The MAC C port must contribute zero for MUL and shifts. Keep the
      // independent five-bit shift amount, then mask the arithmetic RHS.
      val blank = if (Cells.sharedAdd.get) {
        val shift = pipeline.service(classOf[FazyShift])
        input(pipeline.service(classOf[FazyMul]).IS_MUL) ||
          input(shift.SHIFT_CTRL) =/= shift.ShiftCtrlEnum.DISABLE
      } else False
      val rs = isRs && !blank
      val pc = inst(2) && !zero
      val im = !inst(2) && !isRs && !blank
      // B and S use bits 11:7. J and JALR share bits 24:20 with I.
      val lowImm = if (Cells.heldIram.get)
        input(pipeline.service(classOf[FazyMul]).SAVED_WORD)(21 downto 17)
      else Mux(inst(5) && !inst(2), inst(11 downto 7), inst(24 downto 20))
      insert(LOW_IMM) := lowImm
      val shamt = insert(SHAMT)
      // PC is word aligned. Use the dedicated PC mux only for bits 4:2.
      for (i <- 0 until 5) {
        // For the aligned PC and for LUI, bits 1:0 are both zero.
        // Fold the mask into the register/immediate LUT on those bits.
        val clear = if (i < 2) inst(2) else zero
        val alt = if (Cells.sharedAdd.get) {
          // OP, branch and store take RS2 here. For packed immediates
          // the arithmetic RHS can select the saved low bits directly.
          val src = Cells.lut(0xcaca, lowImm(i), input(RS2)(i), inst(5), False)
          shamt(i) := src
          val store = inst(5) && !inst(2) && !inst(4) && !inst(6)
          if (Cells.heldIram.get) Cells.lut(0xf888, rs, input(RS2)(i), im, lowImm(i))
          else Cells.lut(0xf888, inst(i+7), store, src, !store && !clear && !blank)
        } else {
          val data = Cells.lut(0x00ca, lowImm(i), input(RS2)(i), isRs, clear || blank)
          shamt(i) := data
          data
        }
        b(i) := (if (i < 2 || Cells.sharedAdd.get) alt else Cells.wide(alt, input(PC)(i), pc))
      }
      // I and S share bits 10:5. Gate the register and immediate in
      // one LUT, then take the registered PC on the dedicated mux.
      for (i <- 5 to 10) {
        val alt = Cells.lut(0xf888, rs, input(RS2)(i), im, inst(i+20))
        b(i) := (if (Cells.sharedAdd.get) alt else Cells.wide(alt, input(PC)(i), pc))
      }
      val fill = !(rs || pc)
      val pick = rs || (im && inst(31))
      // For LUI/AUIPC the high pair is (0, imm.u) instead of (imm.u, 0).
      // PC+4 and zimm still get zero in the upper bits of both operands
      // where required. Register and sign-extended sources are unchanged.
      val upperFill = !(rs || s1 === Src1CtrlEnum.IMU)
      for (i <- 11 until 32) {
        if (i < upperStart) b(i) := Cells.select(input(PC)(i), input(RS2)(i), pick, fill)
        else {
          // Instruction bit i maps to i - 3 after opcode compression.
          val upper = if (Cells.heldIram.get && i >= 15 && i <= 24)
            input(pipeline.service(classOf[FazyMul]).SAVED_WORD)(i - 3)
          else inst(i)
          b(i) := Cells.select(upper, input(RS2)(i), pick, upperFill)
        }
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

class FazyAlu(shift: FazyShift, mul: FazyMul) extends IntAluPlugin {
  override def build(pipeline: VexRiscv): Unit = {
    import pipeline._
    import pipeline.config._
    execute plug new Area {
      import execute._
      val a = input(SRC1)
      val b = input(SRC2)
      // On multiply and shift, SRC1 is rs1. Pass it through the fourth
      // logic function to avoid another word-wide mux at the DSP input.
      val dsp = input(mul.IS_MUL) || input(shift.SHIFT_CTRL) =/= shift.ShiftCtrlEnum.DISABLE
      // Only integer OP/OP-IMM need bitwise or SLT writeback. Loads
      // must send the address sum to the DSP regardless of funct3.
      val ordinary = if (mul.dspOutputReg) !dsp && input(INSTRUCTION)(4) else !dsp
      // Decode funct3 directly. 100/110/111 are XOR/OR/AND, 01x
      // selects SLT/SLTU. Exclude U-type and link instructions.
      val inst = input(INSTRUCTION)
      val bitOp = ordinary && !inst(2) && inst(14) && (inst(13) || !inst(12))
      val slt = ordinary && !inst(2) && inst(14 downto 13) === B"01"
      // For BEQ/BNE, codeHi is zero and setting codeLo selects XOR.
      // Other branches use SRC_LESS and never write a register.
      val xorBranch = (input(BRANCH_CTRL) === BranchCtrlEnum.B) &&
        (if (Cells.sharedAdd.get) !inst(14) else True)
      // During MUL/shift the C-port RHS is blank and the bitwise result
      // is free. OR with zero passes A, AND with zero masks the top bits.
      val clearUpper = if (Cells.sharedAdd.get) {
        // MUL has funct3=000. In the shift group only SLL needs masking.
        (input(mul.IS_MUL) && !inst(13 downto 12).orR) ||
          (input(shift.SHIFT_CTRL) =/= shift.ShiftCtrlEnum.DISABLE && !inst(14))
      } else null
      def bitLo = xorBranch || (bitOp && (!inst(13) || inst(12)))
      def bitHi = bitOp && inst(13)
      val codeLo = if (Cells.sharedAdd.get) bitLo || clearUpper else bitLo
      val codeHi = if (Cells.sharedAdd.get) bitHi || dsp else bitHi
      val logic = Bits(32 bits)
      // Code 00 passes rs1 into the DSP or clears the ordinary OR input.
      // In the encoded MAC path code 00 complements B for SUB and SLT.
      val logicTable = if (Cells.sharedAdd.get) 0x8e63 else if (mul.dspOutputReg) 0x8e6a else 0x8e60
      for (i <- 0 until 32)
        logic(i) := Cells.lut(logicTable, a(i), b(i), codeLo, codeHi)
      if (mul.dspOutputReg) {
        insert(mul.LOGIC_DATA) := logic
        insert(mul.USE_LOGIC) := dsp || bitOp
        insert(mul.IS_SLT) := slt
      } else {
        insert(mul.USE_SUM) := ordinary && !bitOp && !slt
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
  object SAVED_IMM extends Stageable(Bits(17 bits))
  object SAVED_WORD extends Stageable(Bits(29 bits))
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
      // Shifts use the register/immediate selection before the PC mux.
      val inst = input(INSTRUCTION)
      val amount = input(pipeline.service(classOf[FazySrc]).SHAMT).asUInt
      val index = if (Cells.sharedAdd.get) {
        // Negation modulo 32 flips only bits above the lowest one.
        val out = UInt(5 bits)
        out(0) := amount(0)
        // For a right shift, propagate the borrow out of the two
        // column bits once, then negate the three group bits.
        out(1) := amount(1) ^ (!left && amount(0))
        val borrow = !left && amount(1 downto 0).orR
        out(2) := amount(2) ^ borrow
        out(3) := amount(3) ^ (borrow || (!left && amount(2)))
        out(4) := amount(4) ^ (borrow || (!left && amount(3 downto 2).orR))
        out
      } else Mux(left, amount, U(0,5 bits) - amount)
      val row = B(1,8 bits) |<< index(4 downto 2)
      val col = B(1,4 bits) |<< index(1 downto 0)
      val factor = Bits(32 bits)
      // Scala elaboration emits one implementation. Keep stable RTL
      // hierarchy names for the timing reports and clocked testbenches.
      if (dspOutputReg) {
        // Decode the one-hot shift factor as four bytes of eight bits.
        // The local LUT5 muxes pass rs2[7:0] when not shifting. On SB,
        // enable byte 1 as well, so it duplicates byte 0 without a
        // separate byte-wide store mux. SH, SW and MUL pass rs2 through.
        val mul = input(IS_MUL)
        val bus = pipeline.service(classOf[FazyDBus])
        val storeOrMul = mul || (input(bus.MEMORY_ENABLE) && input(bus.MEMORY_STORE))
        val sb = storeOrMul && !mul && inst(13 downto 12) === B"00"
        val copyByte = if (Cells.sharedAdd.get) False else sb
        val lanes = (active.asBits.resize(4) |<< index(4 downto 3)) | (B"00" ## copyByte ## False)
        // With no EX instruction the upper product must be zero, so
        // the upper C register can hold the next Decode payload.
        val groups = if (Cells.decodePair) {
          // Right shift by 4*q+r needs row ~q when r!=0, or (~q+1) mod 8
          // when r==0. Mirror the three bits and rotate the one-hot result.
          // The low two column bits still use the existing store LUTs.
          val mirror = amount(4 downto 2) ^ Mux(left, U(0,3 bits), U(7,3 bits))
          val rows = B(1,8 bits) |<< mirror
          val bump = !left && !amount(1 downto 0).orR
          val enable = active && arbitration.isValid
          val selected = Bits(8 bits)
          for (k <- 0 until 8)
            selected(k) := enable && Mux(bump, rows((k+7)%8), rows(k))
          selected
        } else (active && arbitration.isValid).asBits.resize(8) |<< index(4 downto 2)
        val passHigh = if (Cells.sharedAdd.get) storeOrMul && arbitration.isValid else storeOrMul
        def storeColumn(i: Int) = {
          // An index mod 4 leaves two LUT inputs for shift select and
          // the store bit. The same LUT feeds the JTAG write-data mux.
          val table = 0xaa | ((3 << (2*(i%4))) << 8)
          Cells.lut(table, input(RS2)(i), index(0), index(1), active)
        }
        val inByte: Int => Bool = if (Cells.sharedAdd.get) {
          // Each pair has the same column while shifting. Stores
          // already have the low nibble at the shamt selector.
          val columns = Array.fill(8)(Bool())
          for (i <- 0 until 4) columns(i) := columns(i+4)
          for (i <- 4 until 8) columns(i) := storeColumn(i)
          (i: Int) => columns(i)
        } else {
          val bits = Bits(8 bits)
          for (i <- 0 until 8)
            bits(i) := Cells.wide(input(RS2)(i), index(2 downto 0) === i, active)
          (i: Int) => bits(i)
        }
        val zeroShift = inByte(0) && (if (Cells.sharedAdd.get) groups(0) else lanes(0))
        // Bit operations select C alone (factor zero). Stores must use
        // factor one for the address, so only the high half transports data.
        val passLow = if (Cells.sharedAdd.get) mul else storeOrMul
        val one = if (Cells.sharedAdd.get) !input(USE_LOGIC) else !active
        factor(0) := Mux(passLow, input(RS2)(0), one || zeroShift)
        for (i <- 1 until 32) {
          val pass = if (i < 16 && Cells.sharedAdd.get) mul
                     else if (i >= 8 && i < 16) storeOrMul && !sb else passHigh
          val lane = if (Cells.sharedAdd.get) groups(i/4) else lanes(i/8)
          factor(i) := Cells.lut(0x88f0, inByte(i%8), lane, input(RS2)(i), !pass)
        }
        insert(STORE_HALF) := (if (Cells.sharedAdd.get) {
          val low = input(RS2)(7 downto 0)
          // The loader's LUT5 cannot select directly between an RF
          // BSRAM output and a scan FF. Keep a LUT on the low byte.
          val driven = Bits(8 bits)
          for (i <- 0 until 8)
            driven(i) := (if (i < 4) amount(i) else inByte(i))
          Mux(sb, low, input(RS2)(15 downto 8)) ## driven
        } else factor(15 downto 0))
        storeSource = out(Bits(16 bits)).setName("storeSource")
        storeSource := factor(31 downto 16)
        // Both half products advance together on the EX/MEM edge.
        val unit = new ExMulShift
        unit.setName("execute_FazyMul_unit")
        unit.io.factor := factor
        unit.io.op := op
        // Both +amount and -amount modulo 32 have index zero iff amount=0.
        unit.io.zeroShift := zeroShift
        unit.io.mul := mul
        unit.io.shift := active
        unit.io.left := left
        unit.io.arithmetic := inst(30)
        unit.io.logicData := input(LOGIC_DATA)
        unit.io.useLogic := input(USE_LOGIC)
        if (Cells.sharedAdd.get) {
          unit.io.execute := arbitration.isValid
          if (Cells.heldIram.get) {
            val di = decode.output(INSTRUCTION)
            val encoded = Cells.encodeWord(di)
            // S/B and I/J/U use disjoint low fields. OP gets RS2 from
            // the RF, so it does not consume this immediate. The RF
            // address supplies bits 19:15 of both U immediates.
            val low = Mux(di(5) && !di(2), di(11 downto 7), di(24 downto 20))
            val fields = encoded(28 downto 22) ## low ##
              Cells.rfSecondAddress(di) ## encoded(11 downto 9) ## encoded(3 downto 0)
            // C[48:39] doubles as feedback in EX. Feed its ten selectors
            // with inst[31:25] and the low three RF address bits in Decode.
            // Use the same wiring map in reverse when reading the DSP.
            val order = (0 until 7) ++ (17 until 24) ++ (7 until 17)
            val saved = Bits(24 bits)
            for (i <- order.indices) {
              unit.io.preload(i) := fields(order(i))
              saved(order(i)) := unit.io.savedImm(i)
            }
            // Restore logical field positions without storing a second copy.
            insert(SAVED_WORD) := saved(23 downto 4) ## saved(16 downto 12) ## saved(3 downto 0)
          } else {
            unit.io.preload := decode.output(INSTRUCTION)(31 downto 15)
            insert(SAVED_IMM) := unit.io.savedImm
          }
          val a = input(SRC1)
          val b = input(SRC2)
          val sub = input(SRC_USE_SUB_LESS) && !input(USE_LOGIC)
          // (2*a+sub) + (2*(b XOR -sub)+sub) = 2*(a + (b XOR -sub) + sub).
          val rhs = {
            val c = Bits(32 bits)
            val invertOrLogic = sub || (input(USE_LOGIC) && !mul && !active)
            for (i <- 0 until 32) {
              val alt = input(LOGIC_DATA)(i)
              if (i >= 2 && i <= 10) {
                // Link and AUIPC use PC regardless of the ALU operation.
                // Keep one local LUT5 for the two ALU results, then select
                // PC once without duplicating it across a LUT6 pair.
                val pc = inst(2) && !(inst(5) && !inst(6))
                c(i) := Mux(pc, input(PC)(i), Cells.wide(b(i), alt, invertOrLogic))
              } else c(i) := Cells.wide(b(i), alt, invertOrLogic)
            }
            c.setName("encodedAddend")
          }
          unit.io.sum := a
          unit.io.addend := rhs ## sub
          insert(SRC_ADD) := unit.io.live(31 downto 0)
          insert(SRC_ADD_SUB) := unit.io.live(31 downto 0)
          insert(SRC_LESS) := !unit.io.live(32) ^ (!input(SRC_LESS_UNSIGNED) && (a.msb ^ b.msb))
        } else unit.io.sum := input(SRC_ADD_SUB)
        unit.io.slt := input(IS_SLT)
        unit.io.less := input(SRC_LESS)
        unit.io.ordinaryReady := input(BYPASSABLE_MEMORY_STAGE)
        unit.io.fill := memory.input(bus.FILL)
        unit.io.sign := memory.input(bus.SIGN)
        unit.io.advance := !execute.arbitration.isStuck
        insert(EX_RESULT) := unit.io.writeData
        insert(READY) := unit.io.readyInMem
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
        unit.io.ordinaryReady := input(BYPASSABLE_MEMORY_STAGE)
        insert(EX_RESULT) := unit.io.writeData
        insert(READY) := unit.io.readyInMem
      }
    }
  }
}
