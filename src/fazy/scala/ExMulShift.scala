package vexriscv.demo

import spinal.core._

private class HalfProduct(upper: Boolean) extends BlackBox {
  setDefinitionName("MULTALU36X18")
  addGeneric("MULTALU36X18_MODE", 0)
  addGeneric("PIPE_REG", spinal.core.B(if (upper) 1 else 0, 1 bits))
  addGeneric("OUT_REG", spinal.core.B(if (upper || Cells.sharedAdd.get) 0 else 1, 1 bits))
  if (Cells.sharedAdd.get && upper) addGeneric("CREG", spinal.core.B(1, 1 bits))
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
    val execute = if (Cells.sharedAdd.get) in Bool() else null
    val preload = if (Cells.sharedAdd.get) in(Bits(Cells.preloadWidth bits)) else null
    val savedImm = if (Cells.sharedAdd.get) out(Bits(Cells.preloadWidth bits)) else null
    val addend = if (Cells.sharedAdd.get) in(Bits(33 bits)) else null
    val live = if (Cells.sharedAdd.get) out(Bits(33 bits)) else null
    val fill, sign = in Bool()
    val op = in Bits(2 bits)
    val zeroShift = in Bool()
    val mul, shift, left, arithmetic, ordinaryReady, advance = in Bool()
    val writeData = out Bits(32 bits)
    val readyInMem = out Bool()
  }
  noIoPrefix()
  // Encoded arithmetic uses SRC1 directly. The logic result enters via C.
  val a = if (Cells.sharedAdd.get) io.sum else {
    val word = Bits(32 bits)
    for (i <- 0 until 32)
      word(i) := Cells.wide(io.sum(i), io.logicData(i), io.useLogic)
    word
  }
  val b = io.factor
  val signedA = (io.shift && io.arithmetic) || (io.mul && io.op.xorR)
  // A low MUL is modulo 2^32. Treat its upper half as unsigned so that
  // the contribution cannot borrow from the payload above bit 48.
  val signedB = io.mul && !io.op(1) && (if (Cells.sharedAdd.get) io.op(0) else True)
  // For SLT/SLTU put the comparison at bit 32 and use factor one.
  val extend = signedA && a.msb
  // Scaling by two leaves a carry-in bit for subtraction. For other
  // operations both trailing bits are zero, including signed products.
  val x = if (Cells.sharedAdd.get) B(3 bits, default -> extend) ## a ## io.addend(0)
          else B(3 bits, default -> extend) ## (extend || (io.slt && io.less)) ## a
  val bl = b(15 downto 0).resize(18)
  val bh = B(2 bits, default -> (signedB && b.msb)) ## b(31 downto 16)
  private val lower = new HalfProduct(false)
  private val upper = new HalfProduct(true)
  val low = !io.slt && !((io.mul && io.op.orR) || (io.shift && !io.left && !io.zeroShift))
  lower.B := x
  // Only U[16:0] contributes to a low result. Bound the unsigned upper
  // product to 38 bits so adding the carry cannot reach U[39].
  if (Cells.sharedAdd.get) {
    // The ALU already masks bits 31:21 on MUL and SLL. On SRA by
    // zero, bh is zero so the extension of the unused operand is harmless.
    val gatedUpper = io.logicData(31 downto 21).setName("gatedUpper")
    upper.B := x(35 downto 33) ## gatedUpper ## x(21 downto 0)
  } else upper.B := x
  for (m <- Seq(lower, upper)) {
    m.ASIGN := True
    m.BSIGN := True
    m.CASI := 0
    m.ACCLOAD := False
    m.CLK := ClockDomain.current.readClockWire
    m.CE := io.advance
    m.RESET := False
  }
  // Decode and EX alternate. With A zero, the existing upper pipeline
  // registers return C unchanged. CE holds both operands on retries.
  upper.A := bh
  val product = if (Cells.sharedAdd.get) {
    // Store data also travels on factor. Its address still requires A=1.
    lower.A := bl
    lower.C := io.addend.resize(54)
    io.live := lower.DOUT(33 downto 1)
    // For SLT, T is an unsigned 33-bit sum after rescaling. The upper
    // product is zero. Replace its carry with the architectural comparison.
    val cross = (lower.DOUT.asSInt >> 16).resize(54).asBits
    val c = cross(53 downto 18) ## Mux(io.slt, io.less, cross(17)) ## cross(16 downto 0)
    // U[53:49] never contributes to a high product. For high-word
    // operations U[48:39] needs the original sign extension instead.
    val middle = if (Cells.heldIram.get && Cells.explicitMux2.get) {
      // Decode stores the packed immediate and RF address. EX chooses
      // product bits or the sign-extended carry. The factor bus is not
      // a source for these bits, so no fourth mux input is needed.
      val mid = Bits(10 bits)
      // C[48:39] is entirely sign extension of lower.DOUT[53].
      // Only change the mux network. CE still holds the DSP on retries.
      Cells.cPortTrial.takeWhile(_ != '_') match {
        case "lut" =>
          for (i <- 0 until 10) {
            val result = Cells.lut(0xcaca, c(39+i), lower.DOUT(1+i), low, False)
            mid(i) := Cells.lut(0xcaca, io.preload(7+i), result, io.execute, False)
          }
        case "hot" =>
          val takePreload = !io.execute
          val takeLow = io.execute && low
          val takeHigh = io.execute && !low
          val highBit = takeHigh && lower.DOUT(53)
          for (i <- 0 until 10) {
            val data = Cells.lut(0xf888, io.preload(7+i), takePreload, lower.DOUT(1+i), takeLow)
            mid(i) := data || highBit
          }
        case "share" =>
          val useSign = io.execute && !low
          val data = Mux(io.execute, lower.DOUT(10 downto 1), io.preload(16 downto 7))
          mid := Mux(useSign, B(10 bits, default -> lower.DOUT(53)), data)
        case "base" =>
          for (i <- 0 until 10)
            mid(i) := Mux(io.execute, Mux(low, lower.DOUT(1+i), c(39+i)), io.preload(7+i))
      }
      mid
    } else if (Cells.explicitMux2.get) {
      val mid = Bits(10 bits)
      for (i <- 0 until 10) {
        val hi = Cells.wide(c(39+i), b(2*i+1), low)
        val lo = Cells.wide(b(2*i+2), lower.DOUT(1+i), low)
        mid(i) := Cells.wide(hi, lo, low, level = 6)
      }
      mid
    } else Mux(low, lower.DOUT(10 downto 1), c(48 downto 39))
    val n = Cells.preloadWidth
    io.savedImm := (if (Cells.heldIram.get && Cells.explicitMux2.get)
      upper.DOUT(23 downto 17) ## upper.DOUT(48 downto 39) ## upper.DOUT(6 downto 0)
    else upper.DOUT(n-1 downto 0))
    // Bits 16:7 already enter at C[48:39] in the packed implementation.
    // Leave their original C positions connected directly to feedback.
    val bottom = Bits(n bits)
    for (i <- 0 until n) {
      val moved = Cells.heldIram.get && Cells.explicitMux2.get && i >= 7 && i <= 16
      bottom(i) := (if (moved) c(i) else Mux(io.execute, c(i), io.preload(i)))
    }
    upper.C := lower.DOUT(15 downto 11) ## middle ## c(38 downto n) ## bottom
    upper.DOUT(48 downto 0) ## upper.DOUT(53 downto 39)
  } else {
    lower.A := bl
    lower.C := 0
    upper.C := (lower.DOUT.asSInt >> 16).resize(54).asBits
    upper.DOUT(47 downto 0) ## lower.DOUT(15 downto 0)
  }
  // Right shift by zero uses factor 1 and must return the low word.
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
