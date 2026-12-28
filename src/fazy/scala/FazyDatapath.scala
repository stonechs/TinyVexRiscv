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
      // Redirects retain five offset bits in the high writeback slice.
      // Only jumps write with opcode bit 6 set. PC+4 fits below bit 27
      // and pick is false for jumps, so the existing fill LUT emits zero.
      val shared = cpu.service(classOf[FazySrc]).shareOffset
      val upperFill = fill || mem(6)
      for (i <- 16 until 32) {
        val clear = if (shared && i >= 27) upperFill else fill
        writeData(i) := Cells.select(ordinary(i), raw(i), pick, clear)
      }
      output(REGFILE_WRITE_DATA).removeAssignments() := writeData
    }
  }
}

class FazySrc(pcWidth: Int, shift: FazyShift) extends SrcPlugin(executeInsertion = true) {
  val shareOffset = pcWidth < 27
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
      // Shifts pass A through the adder. A zero multiplier bit also clears B.
      val mul = input(shift.IS_MUL)
      val shifting = input(shift.SHIFT_CTRL) =/= shift.ShiftCtrlEnum.DISABLE
      val zeroTerm = shifting || (mul && !input(shift.MUL_BIT))
      val regOperand = !inst(2) && inst(5) && (inst(6) || inst(4))
      // On the flushed cycle, reuse the B operand mux for the target
      // base. A JALR reads the held port 2, while JAL and B use EX PC.
      val fetch = pipeline.service(classOf[FazyFetch])
      val target = input(fetch.TARGET_PENDING)
      val pcSlot = input(fetch.PC_SLOT)
      val sequential = pcSlot && !target
      val indirect = input(BRANCH_CTRL) === BranchCtrlEnum.JALR
      val rs = Mux(target, indirect, regOperand && !zeroTerm)
      val pc = Mux(target, !indirect, inst(2) && !zero)
      // SRAI sets instruction bit 30. Do not add it as immediate bit 10.
      val im = !inst(2) && !regOperand && !shifting
      // B and S use bits 11:7. J and JALR share bits 24:20 with I.
      val lowImm = Mux(inst(5) && !inst(2), inst(11 downto 7), inst(24 downto 20))
      insert(LOW_IMM) := lowImm
      // PC is word aligned. Use the dedicated PC mux only for bits 4:2.
      for (i <- 0 until 5) {
        // For the aligned PC and for LUI, bits 1:0 are both zero.
        // Fold the mask into the register/immediate LUT on those bits.
        val clear = (if (i < 2) Mux(target, !indirect, pcSlot || inst(2)) else zero) || zeroTerm
        val alt = Cells.lut(0x00ca, lowImm(i), input(RS2)(i), rs, clear)
        b(i) := (if (i < 2) alt else Cells.wide(alt, input(PC)(i), pc || sequential))
      }
      // I and S share bits 10:5. Gate the register and immediate in
      // one LUT. The same mux takes the fetch or reconstructed EX PC.
      for (i <- 5 to 10) {
        val alt = Cells.lut(0xf888, rs, input(RS2)(i), im, inst(i+20))
        b(i) := Cells.wide(alt, input(PC)(i), pc || sequential)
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

      // The accumulator always stores the unshifted sum. The next step
      // reads its neighbour, so the adder only needs one feedback selector.
      val running = input(shift.RUNNING)
      val useA = !running && !mul
      val left = input(shift.DOUBLE)
      val lhs = Bits(32 bits)
      for (i <- 0 until 32) {
        val up = if (i == 0) False else feedback(i - 1)
        val down = if (i == 31) input(shift.TOP_BIT) else feedback(i + 1)
        val base = Cells.lut(0xf888, useA, a(i), left, up)
        // Share the right-shift input mux with the PC increment/offset.
        if (i < pcWidth) {
          val addrOrDown = Mux(pcSlot, input(fetch.PC_DELTA)(i), down)
          lhs(i) := Cells.wide(base, addrOrDown, pcSlot || (running && !left))
        } else lhs(i) := Cells.wide(base, down, running && !left)
      }
      val sub = !pcSlot && Mux(mul, input(shift.MUL_SUB), input(SRC_USE_SUB_LESS))
      val sum = Bits(32 bits)
      val carry = (0 until 32).foldLeft(sub) { (cin, i) =>
        val cell = new AddSubBit()
        cell.I0 := lhs(i)
        // Only the unshared high bits need a separate base selection.
        cell.I1 := (if (i < 11 || i >= pcWidth) b(i)
          else Cells.wide(b(i), input(fetch.PC_BASE)(i), sequential))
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
      // MULHSU and MULHU have the SLT/SLTU funct3 codes.
      val slt = inst(4) && !inst(2) && inst(14 downto 13) === B"01" && !(inst(5) && inst(25))
      val codeLo = (input(BRANCH_CTRL) === BranchCtrlEnum.B) || (bitOp && (!inst(13) || inst(12)))
      val codeHi = bitOp && inst(13)
      val logic = Bits(32 bits)
      for (i <- 0 until 32)
        logic(i) := Cells.lut(0x8e60, a(i), b(i), codeLo, codeHi)
      insert(LOGIC) := logic
      val useLogic = bitOp || slt
      val result = Bits(32 bits)
      val sum = input(SRC_ADD_SUB)
      result(0) := Mux(slt, input(SRC_LESS), Mux(bitOp, logic(0), sum(0)))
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
      // Capture immediate bits 24:20 on issue. Only a continuing shift
      // or multiply replaces them; rs2 has already been read by then.
      when(decode.arbitration.isFiring) {
        count := decode.output(INSTRUCTION)(24 downto 20).asUInt
      }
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
      when(arbitration.isValid && (mul || ctrl =/= ShiftCtrlEnum.DISABLE)) {
        arbitration.haltItself setWhen(more)
        when(!arbitration.isStuckByOthers) {
          running := more
          when(more) {
            count := amount - 1
            // MUL always consumes bit 31 first. Skip only a zero prefix:
            // resume at bit 6, 14 or 30. All three indices end in 110.
            // Keep the first bit selection and the MULH* scan unchanged.
            when(mul && !high && !running) {
              val upper = input(RS1)(31 downto 15).orR
              count(4) := upper
              count(3) := upper || input(RS1)(14 downto 7).orR
            }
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
