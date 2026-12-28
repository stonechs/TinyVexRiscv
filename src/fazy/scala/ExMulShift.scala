package vexriscv.demo

import spinal.core._

// Both 36x18 products are captured on the same edge. The upper macro
// adds C after its pipeline register, the lower one uses its output register.
private class HalfProduct(upper: Boolean) extends BlackBox {
  setDefinitionName("MULTALU36X18")
  addGeneric("MULTALU36X18_MODE", 0)
  addGeneric("PIPE_REG", spinal.core.B(if (upper) 1 else 0, 1 bits))
  addGeneric("OUT_REG", spinal.core.B(if (upper) 0 else 1, 1 bits))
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
    val logicData, sum, factor = in Bits(32 bits)
    val useLogic, slt, less = in Bool()
    val fill, sign = in Bool()
    val op = in Bits(2 bits)
    val zeroShift = in Bool()
    val mul, shift, left, arithmetic, ordinaryReady, advance = in Bool()
    val writeData = out Bits(32 bits)
    val readyInMem = out Bool()
  }
  noIoPrefix()
  // Pair each carry sum with its logic LUT using the local wide mux.
  val a = Bits(32 bits)
  for (i <- 0 until 32)
    a(i) := Cells.wide(io.sum(i), io.logicData(i), io.useLogic)
  val b = io.factor
  val signedA = (io.shift && io.arithmetic) || (io.mul && io.op.xorR)
  val signedB = io.mul && !io.op(1)
  // For SLT/SLTU put the comparison at bit 32 and use factor one.
  val extend = signedA && a.msb
  val x = B(3 bits, default -> extend) ## (extend || (io.slt && io.less)) ## a
  val bl = b(15 downto 0).resize(18)
  val bh = B(2 bits, default -> (signedB && b.msb)) ## b(31 downto 16)
  private val lower = new HalfProduct(false)
  private val upper = new HalfProduct(true)
  for (m <- Seq(lower, upper)) {
    m.B := x
    m.ASIGN := True
    m.BSIGN := True
    m.CASI := 0
    m.ACCLOAD := False
    m.CLK := ClockDomain.current.readClockWire
    m.CE := io.advance
    m.RESET := False
  }
  lower.A := bl
  lower.C := 0
  upper.A := bh
  upper.C := (lower.DOUT.asSInt >> 16).resize(54).asBits
  // T = x * bl, U = x * bh + floor(T / 65536).
  val product = upper.DOUT(47 downto 0) ## lower.DOUT(15 downto 0)
  // Right shift by zero uses factor 1 and must return the low word.
  val low = !io.slt && !((io.mul && io.op.orR) || (io.shift && !io.left && !io.zeroShift))
  val lowReg = RegNextWhen(low, io.advance)
  // The extension depends only on the load response and the low byte.
  // Keep the address bits independent of these MEM-stage controls.
  val pick = Mux(io.fill, io.sign, lowReg)
  for (i <- 0 until 8)
    io.writeData(i) := Cells.lut(0xcaca, product(i+32), product(i), lowReg, False)
  for (i <- 8 until 32)
    io.writeData(i) := Cells.select(product(i+32), product(i), pick, io.fill)
  io.readyInMem := io.ordinaryReady || io.mul || io.shift
}

// With external writeback, ordinary results bypass the multiplier.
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
    val mul, shift, left, arithmetic, ordinaryReady = in Bool()
    val writeData = out Bits(32 bits)
    val readyInMem = out Bool()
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
  io.readyInMem := io.ordinaryReady || dsp
}
