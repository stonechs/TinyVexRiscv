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
  def wide(a: Bool, b: Bool, sel: Bool, level: Int = 5): Bool = {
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
    val low = half
    dBus.cmd.data.removeAssignments() := Mux(size(1), rs2(31 downto 16), low) ## low

    memory plug new Area {
      import memory._
      val mem = input(INSTRUCTION)
      val ordinary = input(REGFILE_WRITE_DATA)
      val load = input(MEMORY_ENABLE)
      val raw = input(MEMORY_READ_DATA)
      val lane = input(MEMORY_ADDRESS_LOW)
      // The sign is shared by both extension slices.
      val loadLo = Mux(lane(0), raw(15 downto 8), raw(7 downto 0))
      val byteSign = Cells.wide(loadLo.msb, Mux(lane(0), raw(31), raw(23)), lane(1))
      val upperSign = Mux(lane === 2, raw(31), raw(15))
      val lb = mem(13 downto 12) === B"00"
      val sign = !mem(14) && Mux(lb, byteSign, upperSign)
      val writeData = Bits(32 bits)
      val fill = load && !mem(13)
      // Pair the normal result and low half with the two upper bytes.
      // Both inputs of the level-6 mux must be level-5 muxes.
      for (i <- 0 until 8) {
        val lo = Cells.wide(ordinary(i), loadLo(i), load)
        val hi = Cells.wide(raw(i + 16), raw(i + 24), lane(0))
        writeData(i) := Cells.wide(lo, hi, load && lane(1), 6)
      }
      val ext = load && lb
      val selectUpper = load && (!lb || sign)
      // Only the aligned upper halfword needs raw[31:24]. Keep the
      // normal result, byte fill and raw[15:8] in a single LUT per bit.
      val highHalf = load && !lb && lane === 2
      for (i <- 8 until 16) {
        val normal = Cells.select(ordinary(i), raw(i), selectUpper, ext)
        writeData(i) := Cells.wide(normal, raw(i + 16), highHalf)
      }
      val pick = load && (mem(13) || sign)
      // Redirects retain two offset bits in the high writeback slice.
      // Only jumps write with opcode bit 6 set. PC+4 fits below bit 30
      // and pick is false for jumps, so the existing fill LUT emits zero.
      val shared = cpu.service(classOf[FazySrc]).shareOffset
      val upperFill = fill || mem(6)
      for (i <- 16 until 32) {
        val clear = if (shared && i >= 30) upperFill else fill
        writeData(i) := Cells.select(ordinary(i), raw(i), pick, clear)
      }
      output(REGFILE_WRITE_DATA).removeAssignments() := writeData
    }
  }
}

class FazySrc(pcWidth: Int, shift: FazyShift) extends SrcPlugin(executeInsertion = true) {
  val shareOffset = pcWidth < 30
  object HIGH_IMM extends Stageable(Bits(7 bits))
  object LOW_IMM extends Stageable(Bits(5 bits))
  // Above both the low 12 bits and the PC, U-immediates can use the PC slot.
  val upperStart = scala.math.max(12, pcWidth)

  override def build(pipeline: VexRiscv): Unit = {
    import pipeline._
    import pipeline.config._
    execute plug new Area {
      import execute._
      val rawInst = input(INSTRUCTION)
      val feedback = memory.input(REGFILE_WRITE_DATA)
      // rs1 has already been read. Only the U immediate needs these
      // five bits on the ALU path. Keep INSTRUCTION intact for tracing.
      val inst = input(HIGH_IMM) ## input(shift.IMM_OR_COUNT) ##
        feedback(19 downto 15) ## rawInst(14 downto 0)
      val s1 = input(SRC1_CTRL)
      val a = insert(SRC1)
      // The first operand selector masks rs1 on U and link operations.
      // The two exceptional bits add 4 or the low U-immediate bit.
      a := input(RS1)

      // Upper immediate bits/sign extension and LUI zeroing share LUTs.
      val b = insert(SRC2)
      val zero = input(SRC2_FORCE_ZERO)
      // OP and BRANCH consume rs2. I and S immediates share bits 10:5.
      // Jumps and AUIPC use PC, while LUI clears the low PC slice.
      // Shifts pass A through the adder. A zero multiplier bit also clears B.
      val mul = input(shift.IS_MUL)
      val shifting = input(shift.SHIFT_CTRL) =/= shift.ShiftCtrlEnum.DISABLE
      val zeroTerm = shifting || (mul && !input(shift.MUL_BIT))
      val regOperand = !inst(2) && inst(5) && (inst(6) || inst(4))
      // JALR uses the normal rs1 + I-immediate path in the target
      // slot. Direct branches and JAL use the PC and redirect offset.
      val fetch = pipeline.service(classOf[FazyFetch])
      val target = input(fetch.TARGET_PENDING)
      val pcSlot = input(fetch.PC_SLOT)
      val pcBase = input(fetch.PC_BASE).resize(32)
      val indirect = input(BRANCH_CTRL) === BranchCtrlEnum.JALR
      val jalr = target && indirect
      val pcAdd = pcSlot && !jalr
      val rs = !pcSlot && regOperand && !zeroTerm
      val pc = Mux(pcSlot, !jalr, inst(2) && !zero)
      val im = Mux(pcSlot, jalr, !inst(2) && !regOperand && !shifting)
      // Issue has already selected the B/S or I/J field in IMM_OR_COUNT.
      val lowImm = inst(24 downto 20)
      insert(LOW_IMM) := lowImm
      // PC is word aligned. Use the dedicated PC mux only for bits 4:2.
      for (i <- 0 until 5) {
        // For the aligned PC and for LUI, bits 1:0 are both zero.
        // Fold the mask into the register/immediate LUT on those bits.
        val clear = if (i < 2) !(im || rs) else zero || zeroTerm
        val alt = Cells.lut(0x00ca, lowImm(i), input(RS2)(i), rs, clear)
        b(i) := (if (i < 2) alt else Cells.wide(alt, pcBase(i), pc))
      }
      // I and S share bits 10:5. Gate the register and immediate in
      // one LUT. The same mux takes the held fetch PC.
      for (i <- 5 to 10) {
        val alt = Cells.lut(0xf888, rs, input(RS2)(i), im, inst(i+20))
        b(i) := Cells.wide(alt, pcBase(i), pc)
      }
      val fill = !(rs || pc)
      val pick = rs || (im && inst(31))
      // For LUI/AUIPC the high pair is (0, imm.u) instead of (imm.u, 0).
      // PC+4 and zimm still get zero in the upper bits of both operands
      // where required. Register and sign-extended sources are unchanged.
      val upperFill = !(rs || s1 === Src1CtrlEnum.IMU)
      for (i <- 11 until 32) {
        if (i < upperStart) b(i) := Cells.select(pcBase(i), input(RS2)(i), pick, fill)
        else b(i) := Cells.select(inst(i), input(RS2)(i), pick, upperFill)
      }

      // The accumulator always stores the unshifted sum. The next step
      // reads its neighbour, so the adder only needs one feedback selector.
      val running = input(shift.RUNNING)
      val useA = Mux(pcSlot, jalr, !running && !mul && !inst(2))
      val left = input(shift.DOUBLE)
      val lhs = Bits(32 bits)
      for (i <- 0 until 32) {
        val up = if (i == 0) False else feedback(i - 1)
        val down = if (i == 31) input(shift.TOP_BIT) else feedback(i + 1)
        val normal = Cells.lut(0xf888, useA, a(i), left, up)
        val base = if (i == 2) normal || (!jalr && s1 === Src1CtrlEnum.PC_INCREMENT)
          else if (i == 12 && upperStart > 12) normal || (s1 === Src1CtrlEnum.IMU && inst(12))
          else normal
        // Share the right-shift input mux with the PC increment/offset.
        // For a direct target useA, rs and im are clear. This sets
        // both low pairs to zero without a second mux. JALR still
        // adds the full unaligned operands before final alignment.
        if (i >= 2 && i < pcWidth) {
          val addrOrDown = Mux(pcAdd, input(fetch.PC_DELTA)(i), down)
          lhs(i) := Cells.wide(base, addrOrDown, pcAdd || (running && !left))
        } else lhs(i) := Cells.wide(base, down, running && !left)
      }
      val sub = !pcSlot && Mux(mul, input(shift.MUL_SUB), input(SRC_USE_SUB_LESS))
      val sum = Bits(32 bits)
      val carry = (0 until 32).foldLeft(sub) { (cin, i) =>
        val cell = new AddSubBit()
        cell.I0 := lhs(i)
        cell.I1 := b(i)
        cell.I3 := !sub
        cell.CIN := cin
        sum(i) := cell.SUM
        cell.COUT
      }
      insert(SRC_ADD) := sum
      insert(SRC_ADD_SUB) := sum
      insert(SRC_LESS) := !carry ^ (!input(SRC_LESS_UNSIGNED) && (a.msb ^ b.msb))
      // For subtraction COUT means no borrow. Only MULH sign-extends
      // both inputs, so bit 32 needs their sign parity only in that case.
      val signedMul = inst(13 downto 12) === B"01"
      insert(shift.MUL_TOP) := carry ^ sub ^ (signedMul && (lhs.msb ^ b.msb))
    }
    decode.insert(SRC2_FORCE_ZERO) := decode.input(SRC_ADD_ZERO) && !decode.input(SRC_USE_SUB_LESS)
  }
}

// Ordinary integer operations and branch comparison share the logic word.
class FazyAlu extends IntAluPlugin {
  object NONZERO extends Stageable(Bits(3 bits))
  override def build(pipeline: VexRiscv): Unit = {
    import pipeline._
    import pipeline.config._
    execute plug new Area {
      import execute._
      val a = input(SRC1)
      val b = input(SRC2)
      val inst = input(INSTRUCTION)
      val bitOp = inst(4) && !inst(2) && inst(14) && (inst(13) || !inst(12))
      // Only XOR/OR/AND, SLT, branch equality and MUL prefix
      // detection consume this word. BEQ and BNE both select XOR.
      val mul = input(pipeline.service(classOf[FazyShift]).IS_MUL)
      val codeLo = !mul && (!inst(13) || (inst(14) && inst(12)))
      // MUL starts at rs1[31]. When it is zero the gated B operand is
      // zero and OR returns rs1. When it is one, OR keeps bit 31 set.
      // Either way the branch reduction tree can classify the prefix.
      val codeHi = mul || (inst(14) && inst(13))
      val logic = Bits(32 bits)
      for (i <- 0 until 32)
        logic(i) := Cells.lut(0x8e60, a(i), b(i), codeLo, codeHi)
      insert(NONZERO) := logic(31 downto 15).orR ## logic(14 downto 7).orR ## logic(6 downto 0).orR
      // MULHSU and MULHU have the SLT/SLTU funct3 codes.
      val slt = inst(4) && !inst(2) && inst(14 downto 13) === B"01" && !mul
      val useLogic = bitOp || slt
      val result = Bits(32 bits)
      val sum = input(SRC_ADD_SUB)
      result(0) := Mux(useLogic, logic(0) || (slt && input(SRC_LESS)), sum(0))
      for (i <- 1 until 32)
        result(i) := Cells.wide(sum(i), logic(i), useLogic)
      insert(REGFILE_WRITE_DATA) := result
    }
  }
}

// Serial shifts and Zmmul share the EX hold, counter and writeback word.
class FazyShift extends LightShifterPlugin {
  object IS_MUL extends Stageable(Bool)
  object IMM_OR_COUNT extends Stageable(Bits(5 bits))
  object MUL_BIT extends Stageable(Bool)
  object RUNNING extends Stageable(Bool)
  object DOUBLE extends Stageable(Bool)
  object MUL_SUB extends Stageable(Bool)
  object TOP_BIT extends Stageable(Bool)
  object MUL_TOP extends Stageable(Bool)
  override def setup(pipeline: VexRiscv): Unit = {
    super.setup(pipeline)
    import pipeline.config._
    val decoder = pipeline.service(classOf[DecoderService])
    decoder.addDefault(IS_MUL, False)
    decoder.add(Riscv.MULX, List(IS_MUL -> True, RS1_USE -> True, RS2_USE -> True,
      REGFILE_WRITE_VALID -> True, BYPASSABLE_EXECUTE_STAGE -> False,
      BYPASSABLE_MEMORY_STAGE -> True))
  }

  override def build(pipeline: VexRiscv): Unit = {
    import pipeline._
    import pipeline.config._
    execute plug new Area {
      import execute._
      val ctrl = input(SHIFT_CTRL)
      val mul = input(IS_MUL)
      val op = input(INSTRUCTION)(13 downto 12)
      val running = RegInit(False)
      val count = Reg(UInt(5 bits))
      val topBit = Reg(Bool())
      insert(TOP_BIT) := topBit
      // Select the B/S field at issue, before count is reused by serial EX.
      // U, I and J instructions still capture the original bits 24:20.
      val di = decode.output(INSTRUCTION)
      val seed = Mux(di(5) && !di(2), di(11 downto 7), di(24 downto 20))
      insert(IMM_OR_COUNT) := count.asBits
      // A first register shift takes rs2, while the first multiply
      // starts at bit 31. Immediate shifts and later steps use count.
      val initialReg = !running && input(INSTRUCTION)(5)
      val firstAmount = Mux(mul, U(31, 5 bits), input(RS2)(4 downto 0).asUInt)
      // Shifts capture rs1 first. MUL finishes on the last add, while
      // high products drain the final 33-bit sum through the right input.
      val high = op.orR
      val drain = mul && high && running && count === 31
      val position = Mux(running, count, U(31, 5 bits))
      val index = Mux(high, ~position, position)
      val amount = Mux(initialReg, firstAmount, count)
      val more = !drain && (amount =/= 0 || (mul && high))
      insert(MUL_BIT) := !drain && input(RS1)(index)
      insert(RUNNING) := running
      insert(DOUBLE) := running && Mux(mul, !high, ctrl === ShiftCtrlEnum.SLL)
      insert(MUL_SUB) := position === 0 && op.xorR
      val step = arbitration.isValid && (mul || ctrl =/= ShiftCtrlEnum.DISABLE)
      val nextCount = amount - 1
      // MUL consumes bit 31 first, then resumes at bit 6, 14 or 30.
      when(mul && !high && !running) {
        val groups = input(pipeline.service(classOf[FazyAlu]).NONZERO)
        nextCount(4) := groups(2)
        nextCount(3) := groups(2) || groups(1)
      }
      val issue = decode.arbitration.isFiring
      when(issue || (step && !arbitration.isStuckByOthers && more)) {
        for (i <- 0 until 5)
          count(i) := Cells.wide(nextCount(i), seed(i), issue)
      }
      when(step) {
        arbitration.haltItself setWhen(more)
        when(!arbitration.isStuckByOthers) {
          running := more
          when(more) {
            // High product carry or arithmetic shift fill for the next step.
            topBit := Mux(mul, input(MUL_TOP),
              ctrl === ShiftCtrlEnum.SRA && input(SRC_ADD_SUB).msb)
          }
        }
      }
      when(arbitration.removeIt) { running := False }
    }
  }
}
