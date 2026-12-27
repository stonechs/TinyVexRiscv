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

class ExMulShift extends Component {
  val io = new Bundle {
    val logicData, sum = in Bits(32 bits)
    val factor = in Bits(16 bits)
    val useLogic, slt, less = in Bool()
    val fill, sign, left, right = in Bool()
    val signedA, signedB, ordinary, clear, advance = in Bool()
    val writeData = out Bits(32 bits)
  }
  noIoPrefix()
  val a = Bits(32 bits)
  for (i <- 0 until 32)
    a(i) := Cells.wide(io.sum(i), io.logicData(i), io.useLogic)

  private val unit = new RegisteredMultiplier
  val product = unit.DOUT
  // EX feeds C with P >> 16 or P << 16. In MEM, reuse both
  // halves for normal, upper and left-shifted writeback windows.
  val lo = Bits(16 bits)
  val hi = Bits(16 bits)
  val right = io.right
  val left = io.left
  val pick = Mux(io.fill, io.sign, right)
  val lowFill = io.fill || left
  for (i <- 0 until 16) {
    lo(i) := (if (i < 8) Cells.lut(0x00ca, product(i), product(i+16), right, left)
              else Cells.select(product(i), product(i+16), pick, lowFill))
    val top = Cells.select(product(i+16), product(i+32), pick, io.fill)
    hi(i) := Cells.wide(top, product(i), left)
  }
  io.writeData := hi ## lo
  val feedback = B(22 bits, default -> product(48)) ## hi ## lo
  unit.C := feedback | (io.slt && io.less).asBits.resize(54)
  val neg = io.signedB && io.factor.msb
  unit.A := neg ## neg ## (io.factor | io.ordinary.asBits.resize(16))
  unit.B := B(4 bits, default -> (io.signedA && io.logicData.msb)) ## a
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
