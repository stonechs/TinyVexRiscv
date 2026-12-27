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

  def sameTag(a: Bits, b: Bits): Bool = {
    def pair(i: Int) = lut(0x8421, a(i), a(i+1), b(i), b(i+1))
    pair(1) && pair(3) && (a(0) === b(0))
  }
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
      // Select the byte within each halfword in parallel.
      val loadLo = Mux(lane(0), raw(15 downto 8), raw(7 downto 0))
      val loadHi = Mux(lane(0), raw(31 downto 24), raw(23 downto 16))
      val byte = Mux(lane(1), loadHi, loadLo)
      val upper = Mux(lane === 2, raw(31 downto 24), raw(15 downto 8))
      val lb = mem(13 downto 12) === B"00"
      val sign = !mem(14) && Mux(lb, byte.msb, upper.msb)
      val writeData = Bits(32 bits)
      val fill = load && !mem(13)
      writeData(7 downto 0) := Mux(load, byte, ordinary(7 downto 0))
      val ext = load && lb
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
      output(REGFILE_WRITE_DATA).removeAssignments() := writeData
    }
  }
}

// Interlock the consumer only. MEM commits on the falling edge and
// FazyRegFile re-reads the held EX instruction on the next rising edge.
class FazyHazard extends HazardSimplePlugin() {
  override def build(pipeline: VexRiscv): Unit = {
    import pipeline._
    import pipeline.config._
    pipeline plug new Area {
      val rd = memory.input(INSTRUCTION)(11 downto 7)
      val ex = execute.input(INSTRUCTION)
      // REGFILE_WRITE_VALID excludes x0. Keep the hazard active on the
      // load response cycle too: RF has not yet sampled that result.
      val writer = memory.arbitration.isValid && memory.input(REGFILE_WRITE_VALID)
      val block1 = execute.input(RS1_USE) && Cells.sameTag(rd, ex(19 downto 15))
      val block2 = execute.input(RS2_USE) && Cells.sameTag(rd, ex(24 downto 20))
      val rawStall = (execute.arbitration.isValid && writer && (block1 || block2)).setName("rawStall")
      execute.arbitration.haltByOther setWhen(rawStall)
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
      val rs = !inst(2) && inst(5) && (inst(6) || inst(4))
      val pc = inst(2) && !zero
      val im = !inst(2) && !rs
      // B and S use bits 11:7. J and JALR share bits 24:20 with I.
      val lowImm = Mux(inst(5) && !inst(2), inst(11 downto 7), inst(24 downto 20))
      insert(LOW_IMM) := lowImm
      val shamt = insert(SHAMT)
      // PC is word aligned. Use the dedicated PC mux only for bits 4:2.
      for (i <- 0 until 5) {
        // For the aligned PC and for LUI, bits 1:0 are both zero.
        // Fold the mask into the register/immediate LUT on those bits.
        val clear = if (i < 2) inst(2) else zero
        val alt = Cells.lut(0x00ca, lowImm(i), input(RS2)(i), rs, clear)
        shamt(i) := alt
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
    decode.insert(SRC2_FORCE_ZERO) := decode.input(SRC_ADD_ZERO) && !decode.input(SRC_USE_SUB_LESS)
  }
}

// Ordinary integer operations and branch comparison share the logic word.
class FazyAlu extends IntAluPlugin {
  object LOGIC extends Stageable(Bits(32 bits))
  override def build(pipeline: VexRiscv): Unit = {
    import pipeline._
    import pipeline.config._
    execute plug new Area {
      import execute._
      val a = input(SRC1)
      val b = input(SRC2)
      val inst = input(INSTRUCTION)
      val bitOp = inst(4) && !inst(2) && inst(14) && (inst(13) || !inst(12))
      val slt = inst(4) && !inst(2) && inst(14 downto 13) === B"01"
      val codeLo = (input(BRANCH_CTRL) === BranchCtrlEnum.B) || (bitOp && (!inst(13) || inst(12)))
      val codeHi = bitOp && inst(13)
      val logic = Bits(32 bits)
      for (i <- 0 until 32)
        logic(i) := Cells.lut(0x8e60, a(i), b(i), codeLo, codeHi)
      insert(LOGIC) := logic
      val sumEnable = !bitOp && !slt
      insert(REGFILE_WRITE_DATA) := logic |
        (input(SRC_ADD_SUB) & B(32 bits, default -> sumEnable)) |
        (slt && input(SRC_LESS)).asBits.resize(32)
    }
  }
}

// Serial shifts and Zmmul share the EX hold, counter and low-word feedback.
class FazyShift extends LightShifterPlugin {
  object IS_MUL extends Stageable(Bool)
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
      // A multiply starts at zero and wraps to 31 after consuming bit 0.
      val amount = Mux(running, count, Mux(mul, U(0, 5 bits), input(SRC2)(4 downto 0).asUInt))
      val more = (mul && !running) || amount > 1
      val base = Mux(running, memory.input(REGFILE_WRITE_DATA), input(SRC1))

      // [upper:base] starts at [0:rs1]. Add rs2 when the next multiplier
      // bit is set, then shift the pair right. RS2 is stable while EX holds.
      // MULH sign-extends both addends. MULH and MULHSU subtract the last
      // partial product because bit 31 of signed rs1 has negative weight.
      val upper = Reg(Bits(32 bits))
      val signedB = op === B"01"
      val subtract = !more && op.xorR
      val acc = Mux(running, upper, B(0, 32 bits))
      val term = input(RS2) & B(32 bits, default -> base(0))
      val a = (signedB && acc.msb) ## acc
      val b = (signedB && term.msb) ## term
      val sum = Bits(33 bits)
      (0 until 33).foldLeft(subtract) { (cin, i) =>
        val cell = new AddSubBit()
        cell.I0 := a(i)
        cell.I1 := b(i)
        cell.I3 := !subtract
        cell.CIN := cin
        sum(i) := cell.SUM
        cell.COUT
      }
      val nextUpper = sum(32 downto 1)
      val fill = Mux(mul, sum(0), ctrl === ShiftCtrlEnum.SRA && base.msb)
      val step = Mux(ctrl === ShiftCtrlEnum.SLL, base |<< 1, fill ## base(31 downto 1))
      when(arbitration.isValid && (mul || ctrl =/= ShiftCtrlEnum.DISABLE)) {
        output(REGFILE_WRITE_DATA) := Mux(mul && !more && op.orR, nextUpper,
          Mux(!mul && amount === 0, base, step))
        arbitration.haltItself setWhen(more)
        when(!arbitration.isStuckByOthers) {
          running := more
          when(more) {
            count := amount - 1
            when(mul) { upper := nextUpper }
          }
        }
      }
      when(arbitration.removeIt) { running := False }
    }
  }
}
