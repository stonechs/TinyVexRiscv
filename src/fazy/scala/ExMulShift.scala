package vexriscv.demo

import spinal.core._

// One DSP macro uses its two 18x18 multipliers and internal adder.
private class RegisteredMultiplier extends BlackBox {
  setDefinitionName("MULTALU36X18")
  addGeneric("MULTALU36X18_MODE", 0)
  addGeneric("OUT_REG", spinal.core.B(1, 1 bits))
  addGeneric("MULT_RESET_MODE", "SYNC")
  val A = in Bits(18 bits)
  val B = in Bits(36 bits)
  val C = in Bits(54 bits)
  val CASI = in Bits(55 bits)
  val ASIGN, BSIGN, ACCLOAD, CLK, CE, RESET = in Bool()
  val DOUT = out Bits(54 bits)
  val CASO = out Bits(55 bits)
}

class ExMulShift(joinUpper: Boolean = false) extends Component {
  val io = new Bundle {
    val logicData, lhs, rhs = in Bits(32 bits)
    val factor = in Bits(16 bits)
    val useLogic, slt, execute = in Bool()
    val preload = in Bits(15 bits)
    val immediate = out Bits(15 bits)
    val addressLane = out Bits(2 bits)
    val less = out Bool()
    val fill, sign, left, right = in Bool()
    val signedA, signedB, ordinary, clear, advance = in Bool()
    val writeData = out Bits(32 bits)
  }
  noIoPrefix()
  val a = Bits(32 bits)
  for (i <- 0 until 32)
    a(i) := (if (joinUpper && i >= 13) io.rhs(i)
             else Cells.wide(io.rhs(i), io.logicData(i), io.useLogic))

  private val unit = new RegisteredMultiplier
  val product = unit.DOUT
  // EX feeds C with P >> 16 or P << 16. In MEM, reuse both
  // halves for normal, upper and left-shifted writeback windows.
  val lo = Bits(16 bits)
  val hi = Bits(16 bits)
  val right = io.right
  val left = io.left
  // SLT/SLTU use bit 32 of the extended difference. Zero the rest
  // of the word in the same LUTs that implement load sign extension.
  val slt = product(53)
  val fill = io.fill || slt
  // A valid SLT or narrow load never selects the upper window.
  // Decode clears the window flag together with the preloaded sign.
  val pick = right || (io.fill && io.sign)
  val lowFill = fill || left
  val clearByte = left || slt
  for (i <- 0 until 16) {
    if (joinUpper) {
      // P[31:16] feeds both windows. Keep the load sign off byte 0.
      // Byte 1 shares the fill value with its upper-half counterpart.
      val mask = if (i < 8) clearByte else lowFill
      val center = if (i < 8) Cells.lut(0x2222, product(i+16), mask, False, False)
                   else Cells.lut(0xcaca, product(i+16), pick, mask, False)
      lo(i) := Cells.wide(center, product(i), !right && !mask, minMode = 2)
      val regular = Cells.wide(center, product(i), left, minMode = 2)
      val extended = Cells.wide(product(i+32), pick, fill, minMode = 2)
      hi(i) := Cells.wide(regular, extended, !left && (right || fill), level = 6, minMode = 2)
    } else {
      lo(i) := (if (i < 8) Cells.lut(0x00ca, product(i), product(i+16), right, clearByte)
                else Cells.select(product(i), product(i+16), pick, lowFill))
      val top = Cells.select(product(i+16), product(i+32), pick, fill)
      hi(i) := Cells.wide(top, product(i), left, minMode = 2)
    }
  }
  // A load stores its address in the registered sum. Take the lane
  // before the shift and SLT output selectors on the half-cycle path.
  io.addressLane := product(1 downto 0)
  io.less := product(32)
  io.writeData := hi ## lo(15 downto 1) ## Mux(slt, product(32), lo(0))
  val feedback = hi ## lo
  // C holds the first operand for arithmetic and the partial product
  // for multiply/shift. Only bit 32 needs arithmetic sign extension.
  val sign = io.signedA && io.lhs.msb
  // For arithmetic the upper logic lanes pass rs1 through their LUT4.
  // Reuse those outputs to drive the dedicated addend selectors.
  val addend = Bits(32 bits)
  for (i <- 0 until 32)
    addend(i) := (if (i < 16) Cells.wide(io.lhs(i), feedback(i), io.useLogic)
                  else Cells.wide(io.logicData(i), feedback(i), io.useLogic))
  // During Decode reuse the SLT zero-fill tag to suppress stale feedback
  // on the first EX beat. The feedback path taps lo before the bit-0 mux.
  // A branch/jump uses factor +/-1 and may retry in MEM. Bias bit 35
  // so that adding the signed operand cannot carry into the displacement.
  io.immediate := product(52 downto 50) ## product(47 downto 36)
  // Four states per bit: Decode input, held displacement, zero, one.
  // In feedback mode the select input doubles as the replicated sign.
  val feedbackMode = io.execute && io.useLogic
  val selectHeld = io.execute && (!io.useLogic || product(48))
  val extend = feedbackMode && product(48)
  val held = Bits(10 bits)
  for (i <- 0 until 10) {
    if (joinUpper) {
      // Decode loads the next displacement, EX preserves it for a
      // redirect retry. Both paths replicate the sign during feedback.
      val fresh = Cells.wide(extend, io.preload(i), !feedbackMode, minMode = 2)
      val saved = Cells.wide(extend, product(i+36), !feedbackMode, minMode = 2)
      held(i) := Cells.wide(fresh, saved, io.execute, level = 6, minMode = 2)
    } else {
      held(i) := Cells.select(io.preload(i), product(i+36), selectHeld, feedbackMode)
    }
  }
  val upper = extend ## Mux(feedbackMode, B(2 bits, default -> product(48)), io.preload(11 downto 10)) ##
    held ## (!feedbackMode || product(48)) ## extend ## extend
  // Complementary bits 49 and 48 keep C[49:0] in [2^48, 3*2^48).
  // A signed 49-bit product cannot change bits 53:50.
  unit.C := (io.slt || !io.execute) ## io.preload(14 downto 12) ## !upper.msb ## upper ##
    Mux(io.useLogic, product(48), sign) ## addend
  val neg = io.signedB && io.factor.msb
  unit.A := neg ## neg ## (io.factor | io.ordinary.asBits.resize(16))
  unit.B := B(4 bits, default -> (io.signedA && a.msb)) ## a
  unit.ASIGN := True
  unit.BSIGN := True
  unit.CASI := 0
  unit.ACCLOAD := False
  unit.CLK := ClockDomain.current.readClockWire
  unit.CE := io.advance
  unit.RESET := io.clear
}

// With external writeback, ordinary results use the external FFs.
// FazyPipeline registers the merged word once at the EX/MEM boundary.
class ExMulShiftExternal extends Component {
  setDefinitionName("ExMulShift")
  val io = new Bundle {
    val rs1, factorOrRs2, ordinary = in Bits(32 bits)
    val sum = in Bits(32 bits)
    val useSum = in Bool()
    val op = in Bits(2 bits)
    val zeroShift = in Bool()
    val isProduct = in Bool()
    val mul, shift, left, arithmetic = in Bool()
    val writeData = out Bits(32 bits)
  }
  noIoPrefix()
  // The factor is always positive, even when its bit 31 is set.
  // Valid multiply instructions set bit 25. MUL only uses the low word,
  // so its sign extension does not affect the result. For shifts bit 30
  // selects arithmetic right shift.
  val signedA = io.arithmetic || (io.isProduct && io.op.xorR)
  val signedB = io.isProduct && !io.op(1)
  val a = ((signedA && io.rs1.msb) ## io.rs1).asSInt
  val b = ((signedB && io.factorOrRs2.msb) ## io.factorOrRs2).asSInt
  val product = (a * b).asBits
  // Right shift by zero uses factor 1 and must return the low word.
  val low = !(io.op(1) || (io.op(0) && io.isProduct) || (!io.left && !io.zeroShift))
  val dsp = io.mul || io.shift
  // The ALU drives zero for MUL and shift.
  // A single LUT per bit selects low/high and forces zero for non-DSP ops.
  val result = Bits(32 bits)
  for (i <- 0 until 32)
    result(i) := Cells.lut(0xac00, product(i), product(i+32), low, dsp)
  // (sum & useSum) | DSP | logic/SLT, one LUT4 per output bit.
  for (i <- 0 until 32)
    io.writeData(i) := Cells.lut(0xfff8, io.sum(i), io.useSum, result(i), io.ordinary(i))
}
