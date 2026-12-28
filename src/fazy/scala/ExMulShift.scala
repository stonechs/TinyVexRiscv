package vexriscv.demo

import spinal.core._

// LL and the cross products feed the final registered HH multiply-add.
private class CornerProduct extends BlackBox {
  setDefinitionName("MULT18X18")
  val A, B, SIA, SIB = in Bits(18 bits)
  val ASIGN, BSIGN, ASEL, BSEL, CLK, CE, RESET = in Bool()
  val DOUT = out Bits(36 bits)
  val SOA, SOB = out Bits(18 bits)
}

private class CrossSum extends BlackBox {
  setDefinitionName("MULTADDALU18X18")
  addGeneric("MULTADDALU18X18_MODE", 0)
  val A0, A1, B0, B1, SIA, SIB = in Bits(18 bits)
  val C = in Bits(54 bits)
  val CASI = in Bits(55 bits)
  val ASIGN, BSIGN, ASEL, BSEL = in Bits(2 bits)
  val ACCLOAD, CLK, CE, RESET = in Bool()
  val DOUT = out Bits(54 bits)
  val CASO = out Bits(55 bits)
  val SOA, SOB = out Bits(18 bits)
}

private class FinalProduct extends BlackBox {
  setDefinitionName("MULTALU18X18")
  addGeneric("MULTALU18X18_MODE", 0)
  addGeneric("OUT_REG", spinal.core.B(1, 1 bits))
  addGeneric("MULT_RESET_MODE", "SYNC")
  val A, B = in Bits(18 bits)
  val C, D = in Bits(54 bits)
  val CASI = in Bits(55 bits)
  val ASIGN, BSIGN, DSIGN, ACCLOAD, CLK, CE, RESET = in Bool()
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
  // SLT uses bit 32 of A and factor 1, just as in the wide multiplier.
  val extend = signedA && a.msb
  val al = a(15 downto 0).resize(18)
  val ah = extend ## (extend || (io.slt && io.less)) ## a(31 downto 16)
  val bl = b(15 downto 0).resize(18)
  val bh = B(2 bits, default -> (signedB && b.msb)) ## b(31 downto 16)
  private def corner(x: Bits, y: Bits): Bits = {
    val m = new CornerProduct
    m.A := x
    m.B := y
    m.ASIGN := True
    m.BSIGN := True
    m.ASEL := False
    m.BSEL := False
    m.SIA := 0
    m.SIB := 0
    m.CLK := ClockDomain.current.readClockWire
    m.CE := True
    m.RESET := False
    m.DOUT
  }
  val ll = corner(al, bl)
  private val cross = new CrossSum
  cross.A0 := ah
  cross.B0 := bl
  cross.A1 := al
  cross.B1 := bh
  cross.C := ll(31 downto 16).resize(54)
  cross.ASIGN := B"11"
  cross.BSIGN := B"11"
  cross.ASEL := 0
  cross.BSEL := 0
  cross.SIA := 0
  cross.SIB := 0
  cross.CASI := 0
  cross.ACCLOAD := False
  cross.CLK := ClockDomain.current.readClockWire
  cross.CE := True
  cross.RESET := False

  // P = ll[15:0] + (cross << 16) + (hh << 32).
  // Low needs only concatenation. High adds the signed carry to HH.
  val high = io.slt || (io.mul && io.op.orR) || (io.shift && !io.left && !io.zeroShift)
  val lowWord = cross.DOUT(15 downto 0) ## ll(15 downto 0)
  private val last = new FinalProduct
  last.A := ah
  last.B := Mux(high, bh, B(0, 18 bits))
  last.C := Mux(high, cross.DOUT(47 downto 16), lowWord).resize(54)
  last.D := 0
  last.ASIGN := True
  last.BSIGN := True
  last.DSIGN := False
  last.CASI := 0
  last.ACCLOAD := False
  last.CLK := ClockDomain.current.readClockWire
  last.CE := io.advance
  last.RESET := False
  val word = last.DOUT(31 downto 0)
  // Leave the low address bits intact and feed the dedicated load muxes.
  for (i <- 0 until 8)
    io.writeData(i) := Cells.lut(0xaaaa, word(i), False, False, False)
  for (i <- 8 until 32)
    io.writeData(i) := Cells.lut(0xcaca, word(i), io.sign, io.fill, False)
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
