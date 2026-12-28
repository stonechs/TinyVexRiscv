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
  // A MUX2_LUT6/7/8 tree must start with MUX2_LUT5 cells. Each
  // needs a local LUT on one pin. Pack a spare pin of an existing LUT
  // alongside a raw signal. Only the raw input is selected.
  def leaf(raw: Bool, local: Bool): Bool = wide(local, raw, True)

  def any5(a: Bool, b: Bool, c: Bool, d: Bool, e: Bool): Bool =
    wide(a || b || c || d, True, e)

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
class FazyDBus(fullReadMux: Boolean = true) extends DBusSimplePlugin() {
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
      // Each raw byte comes from the board read-data LUTs. Pair each
      // lane with the ordinary result first, then select the byte. On a
      // non-load every lane carries the same result regardless of address.
      val bottom = Bits(8 bits)
      if (!fullReadMux) {
        // With a narrow timer some RAM outputs bypass the board LUTs.
        // Leave those byte selectors to the mapper.
        val shifted = raw.subdivideIn(8 bits)
        bottom := Mux(load, shifted(lane), ordinary(7 downto 0))
      } else for (i <- 0 until 8) {
        val bytes = (0 until 4).map(j => Cells.wide(ordinary(i), raw(8*j+i), load))
        val lo = Cells.wide(bytes(0), bytes(1), lane(0), 6)
        val hi = Cells.wide(bytes(2), bytes(3), lane(0), 6)
        bottom(i) := Cells.wide(lo, hi, lane(1), 7)
      }
      val upperSign = Mux(lane === 2, raw(31), raw(15))
      val lb = mem(13 downto 12) === B"00"
      val sign = !mem(14) && Mux(lb, bottom.msb, upperSign)
      val writeData = Bits(32 bits)
      writeData(7 downto 0) := bottom
      val fill = load && !mem(13)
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
      // Decode holds the EX controls until MEM commits. A jump writes
      // PC+4 and leaves its offset in the upper feedback slice. For
      // PCs up to 15 bits all link bits above bit 15 are zero, so the
      // whole upper half can use the same load-fill / link-clear enable.
      val src = cpu.service(classOf[FazySrc])
      val branch = execute.input(BRANCH_CTRL)
      val link = branch === BranchCtrlEnum.JAL || branch === BranchCtrlEnum.JALR
      val upperFill = fill || link
      for (i <- 16 until 32) {
        val clear = if (src.shareOffset && (src.upperStart <= 15 || i >= 25)) upperFill else fill
        writeData(i) := Cells.select(ordinary(i), raw(i), pick, clear)
      }
      output(REGFILE_WRITE_DATA).removeAssignments() := writeData
    }
  }
}

class FazySrc(pcWidth: Int, shift: FazyShift) extends SrcPlugin(executeInsertion = true) {
  val shareOffset = pcWidth < 25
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
      // Issue already assembled the low I/S field. The same one-hot
      // register and immediate enables now cover every bit below the sign.
      // An aligned PC contributes nothing on the bottom two bits.
      for (i <- 0 to 10) {
        val alt = Cells.lut(0xf888, rs, input(RS2)(i), im, inst(i+20))
        b(i) := (if (i < 2) alt else Cells.wide(alt, pcBase(i), pc))
      }
      val fill = !(rs || pc)
      val pick = rs || (im && inst(31))
      // For LUI/AUIPC the high pair is (0, imm.u) instead of (imm.u, 0).
      // PC+4 and zimm still get zero in the upper bits of both operands
      // where required. Register and sign-extended sources are unchanged.
      val upperFill = pcAdd || !(rs || s1 === Src1CtrlEnum.IMU)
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
      // These B bits are zero for PC+4. The others either contain
      // PC bits or are already paired with the writeback seed muxes.
      val zeros = Seq(0, 1, 13, 14, 20, 21, 22, 23, 24)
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
        if (pcWidth == 13 && i >= 3 && i <= 11) {
          val data = Cells.wide(base, down, running && !left)
          val delta = Cells.wide(b(zeros(i - 3)), input(fetch.PC_OFFSET)(i), target)
          lhs(i) := Cells.wide(data, delta, pcAdd, 6)
        } else if (i >= 2 && i < pcWidth) {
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
      // Five-input OR uses one LUT4 and the dedicated level-5 mux.
      // Keep the middle and high groups parallel for the branch path.
      import Cells.any5
      def group(i: Int): Bool =
        any5(logic(i), logic(i+1), logic(i+2), logic(i+3), logic(i+4))
      val high = any5(logic(30), logic(31), group(15), group(20), group(25))
      val middle = Cells.wide(logic(12) || logic(13) || logic(14), True, group(7))
      val low = logic(5) || logic(6) || group(0)
      insert(NONZERO) := high ## middle ## low
      // MULHSU and MULHU have the SLT/SLTU funct3 codes.
      val slt = inst(4) && !inst(2) && inst(14 downto 13) === B"01" && !mul
      val useLogic = bitOp || slt
      val result = Bits(32 bits)
      val sum = input(SRC_ADD_SUB)
      // Inside useLogic, funct3[2] separates bit operations from SLT(U).
      // For SLT(U) the logic word is zero, so only bit 0 needs the carry test.
      result(0) := Mux(useLogic, logic(0) || (!inst(14) && input(SRC_LESS)), sum(0))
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
  object CONTINUE extends Stageable(Bool)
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
      // Select the B/S field at issue, before count is reused by serial EX.
      // U, I and J instructions still capture the original bits 24:20.
      val di = decode.output(INSTRUCTION)
      val split = di(5) && !di(2)
      insert(IMM_OR_COUNT) := count.asBits
      // Store the number of remaining steps. Register shifts load rs2
      // unchanged, immediate shifts retain the amount captured at issue.
      // Only a high product has a final drain after the last add.
      val initialReg = !running && input(INSTRUCTION)(5)
      val high = op.orR
      val nextCount = count - 1
      val drain = mul && high && running && !count.orR
      val position = Mux(running, nextCount, U(31, 5 bits))
      val index = Mux(high, ~position, position)
      val more = Mux(initialReg, mul || input(RS2)(4 downto 0).orR,
        Mux(running && !(mul && high), count =/= 1, count.orR))
      // The upper load-result LUTs anchor the low half of the scan.
      val wb = memory.output(REGFILE_WRITE_DATA)
      val leaves = (0 until 16).map(i => Cells.leaf(input(RS1)(i), wb(16+i)))
      val pairs = (6 to 8).foldLeft(leaves) { (row, level) =>
        row.grouped(2).map(p => Cells.wide(p(0), p(1), index(level-6), level)).toVector
      }
      val lo = Mux(index(3), pairs(1), pairs(0))
      // Each group fixes index[2:1]. Select +0/+8/+1/+9 by index[0,3].
      // Select three bits with one LUT3 and its adjacent level-5 mux.
      // The fourth uses an index LUT as the unused pin of a second mux.
      // Share the fourth-bit selector across all four groups.
      val fourth = index(3) && index(0)
      val upper = (0 until 4).map { group =>
        val k = 16 + 2 * group
        val first = Mux(index(3), input(RS1)(k+8), input(RS1)(k))
        val triple = Cells.wide(first, input(RS1)(k+1), index(0))
        val last = Cells.leaf(input(RS1)(k+9), index(group))
        Cells.wide(triple, last, fourth, 6)
      }
      val hi = Cells.wide(Cells.wide(upper(0), upper(1), index(1), 7),
        Cells.wide(upper(2), upper(3), index(1), 7), index(2), 8)
      insert(MUL_BIT) := !drain && Mux(index(4), hi, lo)
      insert(RUNNING) := running
      // Once running, funct3[2] alone distinguishes left from right
      // shift. The upper instruction bits already hold feedback data.
      insert(DOUBLE) := running && !Mux(mul, high, input(INSTRUCTION)(14))
      insert(MUL_SUB) := running && count === 1 && op.xorR
      val step = arbitration.isValid && (mul || ctrl =/= ShiftCtrlEnum.DISABLE)
      val continue = step && more
      insert(CONTINUE) := continue
      // After consuming bit 31, MUL resumes at bit 6, 14 or 30.
      // High products always take all 32 steps followed by a drain.
      val groups = input(pipeline.service(classOf[FazyAlu]).NONZERO)
      val mulStart = (high || groups(2)) ## (high || groups(2) || groups(1)) ## B"111"
      val start = Mux(mul, mulStart, input(RS2)(4 downto 0))
      val issue = decode.arbitration.isFiring
      val second = Mux(issue, split, initialReg)
      when(issue || (continue && !arbitration.isStuckByOthers && (running || input(INSTRUCTION)(5)))) {
        for (i <- 0 until 5) {
          val regular = Cells.wide(nextCount(i), di(20+i), issue)
          val initial = Cells.wide(start(i), di(7+i), issue)
          count(i) := Cells.wide(regular, initial, second, 6)
        }
      }
      arbitration.haltItself setWhen(continue)
      when(!arbitration.isStuckByOthers) {
        running := continue
      }
      when(arbitration.removeIt) { running := False }
    }
  }
}
