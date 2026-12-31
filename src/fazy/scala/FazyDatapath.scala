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
class FazyDBus(fullReadMux: Boolean = true) extends DBusSimplePlugin() {
  object LOAD_DATA extends Stageable(Bool)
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
      val slt = LogicOp.less(mem)
      // The falling-edge write samples the held instruction. FETCHED only
      // masks the next instruction for the MEM stall check, not for data.
      val load = input(LOAD_DATA)
      val raw = input(MEMORY_READ_DATA)
      val lane = input(MEMORY_ADDRESS_LOW)
      // Select the addressed byte once, then choose between that byte
      // and the ordinary result. The ordinary path is independent of lane.
      val bottom = Bits(8 bits)
      // A halfword uses the upper byte of the addressed pair. Keep the
      // original lane-3 behaviour for unaligned halfword and word loads.
      val second = Mux(lane === 2, raw(31 downto 24), raw(15 downto 8))
      if (!fullReadMux) {
        // With a narrow timer some RAM outputs bypass the board LUTs.
        // Leave those byte selectors to the mapper.
        val shifted = raw.subdivideIn(8 bits)
        bottom := Mux(load, shifted(lane), ordinary(7 downto 0))
      } else for (i <- 0 until 8) {
        // Lane 1 uses the same byte as a low halfword. Lane 3 must
        // bypass it for the low byte only, preserving the legacy result.
        val even = Cells.wide(raw(i), raw(i+16), lane(1))
        val odd = Cells.wide(second(i), raw(i+24), lane(1))
        val selected = Cells.wide(even, odd, lane(0), 6)
        bottom(i) := Mux(load, selected, ordinary(i))
      }
      val upperSign = second.msb
      val lb = mem(13 downto 12) === B"00"
      val sign = !mem(14) && Mux(lb, bottom.msb, upperSign)
      val writeData = Bits(32 bits)
      writeData(0) := bottom(0)
      writeData(7 downto 1) := Mux(slt, B(0, 7 bits), bottom(7 downto 1))
      val fill = slt || (load && !mem(13))
      val ext = slt || (load && lb)
      val pick = load && (mem(13) || sign)
      val selectUpper = pick || (load && mem(12))
      for (i <- 8 until 16)
        writeData(i) := Cells.select(ordinary(i), second(i - 8), selectUpper, ext)
      for (i <- 16 until 32)
        writeData(i) := Cells.select(ordinary(i), raw(i), pick, fill)
      output(REGFILE_WRITE_DATA).removeAssignments() := writeData
    }
  }
}

class FazySrc(pcWidth: Int, shift: FazyShift) extends SrcPlugin(executeInsertion = true) {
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
      // All immediate fields stay live on IRAM DO even across a redirect.
      val split = rawInst(5) && !rawInst(2)
      val fetch = pipeline.service(classOf[FazyFetch])
      val lowImm = if (fetch.directImm) input(fetch.IMM_LOW)
        else Mux(split, rawInst(11 downto 7), rawInst(24 downto 20))
      val inst = rawInst(31 downto 25) ## lowImm ## rawInst(19 downto 0)
      val s1 = input(SRC1_CTRL)
      val a = insert(SRC1)
      // The first operand selector masks rs1 on U and link operations.
      // Add 4 for links or the U-immediate bits that overlap the PC.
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
      val target = input(fetch.TARGET_PENDING)
      val pcSlot = input(fetch.PC_SLOT)
      val pcBase = input(fetch.PC_BASE).resize(32)
      val indirect = input(BRANCH_CTRL) === BranchCtrlEnum.JALR
      val jalr = target && indirect
      val pcAdd = pcSlot && !jalr
      val rs = !pcSlot && regOperand && !zeroTerm
      val pc = Mux(pcSlot, !jalr, inst(2) && !zero)
      val im = Mux(pcSlot, jalr, !inst(2) && !regOperand && !shifting)
      insert(LOW_IMM) := lowImm
      // The same one-hot register and immediate enables cover every
      // bit below the sign.
      val pcLow = if (fetch.compressed) 1 else 2
      val short = if (fetch.compressed) input(fetch.SHORT_INST) else null
      for (i <- 0 to 10) {
        val alt = Cells.lut(0xf888, rs, input(RS2)(i), im, inst(i+20))
        b(i) := (if (i < pcLow) alt else Cells.wide(alt, pcBase(i), pc))
      }
      val fill = !(rs || pc)
      val pick = rs || (im && inst(31))
      // For LUI/AUIPC the high pair is (0, imm.u) instead of (imm.u, 0).
      val zeros = PcMuxLayout.zeroInputs(pcWidth)
      // 0x2222 implements upperFill && !pcAdd in one shared LUT.
      val upperFill = pcAdd || !(rs || s1 === Src1CtrlEnum.IMU)
      val offsetFill = if (zeros.keys.exists(i => i >= 5 && i <= 10)) Cells.lut(0x2222, upperFill, pcAdd, False, False) else upperFill
      for (i <- 11 until 32) {
        if (i < upperStart) b(i) := Cells.select(pcBase(i), input(RS2)(i), pick, fill)
        else if (i >= 25 && i <= 30 && zeros.contains(i - 20)) {
          // During pcAdd, pick and offsetFill are both zero. Pass
          // the required bits of inst[30:25] through these unused LUTs.
          b(i) := Cells.select(inst(i), input(RS2)(i), pick, offsetFill)
        } else b(i) := Cells.select(inst(i), input(RS2)(i), pick, upperFill)
      }

      // The accumulator always stores the unshifted sum. The next step
      // reads its neighbour, so the adder only needs one feedback selector.
      val running = input(shift.RUNNING)
      val reverse = input(shift.REVERSE)
      val useA = Mux(pcSlot, jalr, !running && !reverse && Mux(mul, !inst(13 downto 12).orR && !a.msb, !inst(2) && !LogicOp.enabled(inst)))
      val directionLeft = input(shift.DOUBLE)
      val leftFill = if (Ff50.packed) feedback(31) else input(shift.TOP_BIT)
      val rightFill = if (Ff50.packed) feedback(0) else input(shift.TOP_BIT)
      val left = directionLeft && !(mul && leftFill)
      val lhs = Bits(32 bits)
      // Each paired offset uses a different B LUT that outputs zero
      // for PC+4. Unpaired bits use the regular PC_DELTA path.
      for (i <- 0 until 32) {
        // Low MUL inhibits left when TOP_BIT is set. Normal SLL fills zero.
        val up = if (i == 0) leftFill else feedback(i - 1)
        // A running serial operation holds its instruction and cannot be
        // a load. The writeback LUT then passes the accumulator unchanged.
        // Use the direct accumulator where a writeback LUT would lengthen
        // the carry path to a wide PC. This choice is made at elaboration.
        val down = if (i == 31) rightFill
          else if (PcMuxLayout.viaWriteback(pcWidth, i)) memory.output(REGFILE_WRITE_DATA)(i + 1)
          else feedback(i + 1)
        val normal = Cells.lut(0xf888, useA, a(i), left, up)
        val base = if (fetch.compressed && (i == 1 || i == 2)) {
          val linkBit = if (i == 1) short else !short
          normal || (!jalr && s1 === Src1CtrlEnum.PC_INCREMENT && linkBit)
        } else if (i == 2) normal || (!jalr && s1 === Src1CtrlEnum.PC_INCREMENT)
          else if (i >= 12 && i < upperStart) normal || (s1 === Src1CtrlEnum.IMU && inst(i))
          else normal
        // Share the right-shift input mux with the PC increment/offset.
        // For a direct target useA, rs and im are clear. This sets
        // the unused low bits to zero without a second mux. JALR still
        // adds the full unaligned operands before final alignment.
        if (zeros.contains(i)) {
          val data = Cells.wide(base, down, running && !directionLeft)
          // Pair two existing LUT outputs on the dedicated offset mux.
          // The first is zero for PC+4. JALR bypasses delta entirely.
          val offset = if (i >= 5 && i <= 10) b(i + 20) else input(fetch.PC_OFFSET)(i)
          val delta = Cells.wide(b(zeros(i)), offset, target)
          lhs(i) := Cells.wide(data, delta, pcAdd, 6)
        } else if (i >= pcLow && i < pcWidth) {
          val addrOrDown = Mux(pcAdd, input(fetch.PC_DELTA)(i), down)
          lhs(i) := Cells.wide(base, addrOrDown, pcAdd || (running && !directionLeft))
        } else lhs(i) := Cells.wide(base, down, running && !directionLeft)
      }
      val sub = !pcSlot && Mux(mul, input(shift.MUL_SUB), input(SRC_USE_SUB_LESS))
      // On entry to a negative reverse SRA, both operands are zero.
      // Invert B without setting CIN to initialize the word to -1.
      // Keep PC slots independent of stale or undefined instruction bits.
      val invert = sub || (!pcSlot && reverse && !running && inst(14) && inst(30) && a.msb)
      val sum = Bits(32 bits)
      val carry = (0 until 32).foldLeft(sub) { (cin, i) =>
        val cell = new AddSubBit()
        cell.I0 := lhs(i)
        cell.I1 := b(i)
        cell.I3 := !invert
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

private object LogicOp {
  def enabled(i: Bits): Bool =
    i(4) && !i(2) && i(14) && (i(13) || !i(12))
  def less(i: Bits): Bool =
    i(4) && !i(2) && !i(14) && i(13) && !(i(5) && i(25))
}

// Logic and pass-through share the LUT driving each accumulator bit.
class FazyAlu extends IntAluPlugin {
  object NONZERO extends Stageable(Bits(3 bits))
  override def build(pipeline: VexRiscv): Unit = {
    import pipeline._
    import pipeline.config._
    execute plug new Area {
      import execute._
      val a = input(SRC1)
      val sum = input(SRC_ADD_SUB)
      // Branches subtract. The first low MUL with RS1[31] clear passes
      // RS1 through the adder, so the same zero tree chooses its length.
      insert(NONZERO) := sum(31 downto 15).orR ## sum(14 downto 7).orR ## sum(6 downto 0).orR
      val bit0 = Mux(LogicOp.less(input(INSTRUCTION)), input(SRC_LESS), sum(0))
      // For bitwise operations the adder forwards operand B. Otherwise
      // the same LUT passes the arithmetic or serial result unchanged.
      val inst = input(INSTRUCTION)
      // funct3 100 / 110 / 111 select XOR / OR / AND. Right shifts
      // (101) and instructions outside OP/OP-IMM select pass-through.
      val logicGroup = inst(4) && !inst(2) && inst(14)
      val lo = logicGroup && (inst(12) === inst(13))
      val hi = logicGroup && inst(13)
      val result = Bits(32 bits)
      for (i <- 0 until 32) {
        val value = if (i == 0) bit0 else sum(i)
        result(i) := Cells.lut(0x8e6c, a(i), value, lo, hi)
      }
      insert(REGFILE_WRITE_DATA) := result
    }
  }
}

// Select at elaboration time only. Keep the stall-capable profiles for comparison.
private object Ff50 {
  val profile = sys.env.getOrElse("VEX_FF50", "acb")
  require(Set("base", "a", "ac", "acb", "state6").contains(profile))
  val sharedPhase = profile != "base"
  val unified = profile == "state6"
  val freeCount = unified || profile.startsWith("ac")
  val packed = unified || profile == "acb"
}

// Serial shifts and Zmmul share the EX hold, counter and writeback word.
// For N >= 16, use the multiplier's bit selector to feed the surviving
// 32-N bits of RS1 through the opposite end of the accumulator.
class FazyShift extends LightShifterPlugin {
  object REVERSE extends Stageable(Bool)
  object IS_MUL extends Stageable(Bool)
  object MUL_BIT extends Stageable(Bool)
  object RUNNING extends Stageable(Bool)
  object CONTINUE extends Stageable(Bool)
  object DOUBLE extends Stageable(Bool)
  object RIGHT extends Stageable(Bool)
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
      // EX valid distinguishes a serial iteration (11) from MEM (01).
      // Idle (00) and the first EX cycle (10) have phase clear.
      val phase = if (Ff50.unified) null else RegInit(False)
      val state = if (Ff50.unified) Reg(UInt(6 bits)) init(0) else null
      val running = if (Ff50.unified) {
        // 000000 idle, 00001R MEM (R = redirect), 000100 EX entry,
        // 1ccccc serial EX. All 32 counter values are live, including drain.
        pipeline.addPrePopTask(() => {
          val ex = pipeline.execute.arbitration.isValid
          val mem = pipeline.memory.arbitration.isValid
          ex.removeAssignments()
          ex.setAsComb()
          ex := state(5) || state(2)
          mem.removeAssignments()
          mem.setAsComb()
          mem := !state(5) && state(1)
        })
        state(5)
      } else if (Ff50.sharedPhase) {
        phase.setName("FazyPipeline_phase")
        // The upstream pipeline installs its default driver after plugins.
        // Replace only this valid register, keeping all consumers intact.
        pipeline.addPrePopTask(() => {
          val valid = pipeline.memory.arbitration.isValid
          valid.removeAssignments()
          valid.setAsComb()
          valid := phase && !arbitration.isValid
        })
        arbitration.isValid && phase
      } else phase.setName("execute_FazyShift_running")
      val count = if (Ff50.packed) UInt(5 bits) else Reg(UInt(5 bits))
      val firstAmount = Mux(input(INSTRUCTION)(5), input(RS2)(4 downto 0),
        input(INSTRUCTION)(24 downto 20)).asUInt
      // IRAM and the RF read ports hold N for the whole EX operation.
      val inst = input(INSTRUCTION)
      val shift = ctrl =/= ShiftCtrlEnum.DISABLE
      // At N=16 either direction needs 16 steps. Include the tie to
      // remove the low-nibble reduction from the first EX cycle.
      val reverse = shift && firstAmount(4)
      insert(REVERSE) := reverse
      val high = op.orR
      // Direction only steers feedback while a serial op is running.
      val right = Mux(mul, high, inst(14) ^ firstAmount(4))
      val position = Mux(running, count, U(31, 5 bits))
      // Only a reverse shift consumes the indexed bit. Its direction is
      // known from funct3 alone, independent of the shift amount in RS2.
      val index = Mux(Mux(mul, high, !inst(14)), ~position, position)
      // High products use inverted positions. Index zero is the drain
      // only while running, since the first cycle also selects bit zero.
      val drain = mul && high && running && count.andR
      // MUL always consumes bit 31 before loading its shortened count.
      // RS2[4:0] only controls a register shift, never the length of MUL.
      // Reverse shifts preload bit 0 or 31 in TOP_BIT, then run from
      // count 30 down to N-1. At N=16 the last step is count 15. Compare the
      // low nibble in two pairs without a second arithmetic carry chain.
      def comparePair(init: Int, bit: Int): Bool =
        Cells.lut(init, count(bit), count(bit + 1), firstAmount(bit), firstAmount(bit + 1))
      val lowGe = comparePair(0x8cef, 0)
      val highEq = comparePair(0x8421, 2)
      val highGt = comparePair(0x08ce, 2)
      val shiftMore = Mux(reverse, count(4) && (highGt || (highEq && lowGe)), count =/= 1)
      val more = Mux(mul, !running || Mux(high, !count.andR, count.orR),
        Mux(running, shiftMore, firstAmount.orR))
      // Let synthesis choose the RS1 bit selector. No writeback signal
      // is needed on any input of the multiplier selection tree.
      insert(MUL_BIT) := !drain && input(RS1)(index)
      insert(RUNNING) := running
      insert(DOUBLE) := running && !right
      if (Ff50.packed) insert(RIGHT) := right
      // Position is 31 on entry, so zero already implies running.
      insert(MUL_SUB) := !position.orR && op.xorR
      val step = arbitration.isValid && (mul || ctrl =/= ShiftCtrlEnum.DISABLE)
      val continue = step && more
      insert(CONTINUE) := continue
      // After consuming bit 31, MUL resumes at bit 6, 14 or 30.
      // High products always take all 32 steps followed by a drain.
      val groups = input(pipeline.service(classOf[FazyAlu]).NONZERO)
      val full = high || input(RS1).msb || groups(2)
      // Both shift funct3 encodings have bit 12 set, so high is true
      // and the full multiply seed is 30 for either reverse direction.
      val seed = Mux(mul || reverse, full ## (full || groups(1)) ## B"110", firstAmount.asBits)
      // The original profile has a fingerprinted placement. Preserve its
      // generated names and inline counter input for the release scripts.
      val nextCount = if (Ff50.freeCount) Mux(running, count - 1, seed.asUInt) else null
      if (Ff50.unified) {
        val fetch = pipeline.service(classOf[FazyFetch])
        count := state(4 downto 0)
        insert(fetch.TARGET_PENDING) := !state(5) && state(0)
        // On this board MEM commits and fetches on the same falling edge.
        // No redirect survives MEM. EX may still wait for command acceptance.
        // Preserve the generated net names of the fingerprinted PC13 mapping.
        val idleSlot = !arbitration.isValid
        idleSlot.setName(if (fetch.compressed) "when_FazyDatapath_l422" else "when_FazyDatapath_l418")
        when(idleSlot) {
          state := Mux(pipeline.decode.arbitration.isFiring, U(4, 6 bits), U(0, 6 bits))
        } elsewhen(arbitration.removeIt) {
          state := 0
        } elsewhen(continue) {
          state := (True ## nextCount).asUInt
        } elsewhen(arbitration.isFiring) {
          state := (B"00001" ## input(fetch.REDIRECT)).asUInt
        }
      } else if (Ff50.freeCount) {
        // Before the first iteration position is forced to 31. Once
        // running, MEM is empty and only EBREAK can halt EX externally.
        // Neither source can stall a shift or multiply on this board.
        if (Ff50.packed) {
          // The count is dead on exit from EX. Retain the redirect even
          // if the MEM instruction retires before fetch is accepted.
          val fetch = pipeline.service(classOf[FazyFetch])
          val redirectOrLsb = RegInit(False)
          val rest = RegNext(nextCount(4 downto 1))
          count := (rest ## redirectOrLsb).asUInt
          when(arbitration.isValid) {
            redirectOrLsb := Mux(continue, nextCount(0), input(fetch.REDIRECT))
          } elsewhen(input(fetch.FETCHED)) {
            redirectOrLsb := False
          }
          insert(fetch.TARGET_PENDING) := !arbitration.isValid && redirectOrLsb
        } else count := nextCount
      } else {
        val enable = continue && !arbitration.isStuckByOthers
        enable.setName(if (Ff50.sharedPhase) "when_FazyDatapath_l389" else "when_FazyDatapath_l366")
        when(enable) { count := Mux(running, count - 1, seed.asUInt) }
      }
      arbitration.haltItself setWhen(continue)
      if (!Ff50.unified) {
        val advance = !arbitration.isStuckByOthers
        advance.setName(if (Ff50.sharedPhase) "execute_FazyShift_advance" else "when_FazyDatapath_l370")
        when(advance) {
          phase := (if (Ff50.sharedPhase) arbitration.isFiring || continue else continue)
        }
        when(arbitration.removeIt) { phase := False }
      }
    }
  }
}

// Elaboration only. B bits above the PC and the two alignment bits are
// free during PC+4. Reserve 25..30 for the common branch/JAL offset.
// On the 13-bit board, pair offsets 3..11 with B[14] to B[22].
private object PcMuxLayout {
  // Input bit i shifts in bit i+1. Keep the original low-byte pairing
  // for narrow PCs. For wider PCs bypass writeback bits 1, 2 and 4.
  // On PC13 the shared halfword selector leaves a LUT at each writeback
  // bit 8..15. Use it for right-shift feedback except at the PC delta mux.
  def viaWriteback(width: Int, i: Int): Boolean =
    (width == 13 && i >= 7 && i <= 14 && i != 12) ||
      (i >= 15 && i >= width) || (i >= 4 && i <= 6) ||
      (width <= 16 && (i < 2 || i == 3))

  def zeroInputs(width: Int): Map[Int, Int] = {
    val free = if (width == 13) 14 to 22
      else (15 to 24) ++ Seq(14, 13, 12, 31)
    val zeros = free.filter(_ >= width) ++ Seq(0, 1)
    val offsets = (3 to 11).filter(i => i < width &&
      (i < 5 || i == 11 || i + 20 >= width))
    // When not all offsets fit, prioritize the shared B/JAL field.
    val selected = if (offsets.size <= zeros.size) offsets
      else offsets.sortBy(i => if (i >= 5 && i <= 10) 0 else 1)
    selected.zip(zeros).toMap
  }
}
