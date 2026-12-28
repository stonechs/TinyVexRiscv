package vexriscv.demo

import spinal.core._

// Register the result in the DSP. CE follows MEM advancement, including
// outstanding bus transactions. The product and word selector must hold together.
private class RegisteredMultiplier extends BlackBox {
  setDefinitionName("MULT36X36")
  addGeneric("AREG", spinal.core.B(0, 1 bits))
  addGeneric("BREG", spinal.core.B(0, 1 bits))
  addGeneric("PIPE_REG", spinal.core.B(0, 1 bits))
  addGeneric("OUT0_REG", spinal.core.B(1, 1 bits))
  addGeneric("OUT1_REG", spinal.core.B(0, 1 bits))
  addGeneric("MULT_RESET_MODE", "SYNC")
  val A, B = in Bits(36 bits)
  val ASIGN, BSIGN, CLK, CE, RESET = in Bool()
  val DOUT = out Bits(72 bits)
}

// One DSP block, two macro halves. The legacy path registers the low result after
// its ALU. The shared path uses the upper CREG and PIPE_REG instead.
private class HalfProduct(upper: Boolean) extends BlackBox {
  setDefinitionName("MULTALU36X18")
  addGeneric("MULTALU36X18_MODE", 0)
  addGeneric("PIPE_REG", spinal.core.B(if (upper) 1 else 0, 1 bits))
  addGeneric("OUT_REG", spinal.core.B(if (upper || Cells.sharedAdd.get) 0 else 1, 1 bits))
  addGeneric("MULT_RESET_MODE", "SYNC")
  if (upper && Cells.sharedAdd.get) addGeneric("CREG", spinal.core.B(1, 1 bits))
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
    val logicData, csrData, sum, factor = in Bits(32 bits)
    val useLogic, slt, less = in Bool()
    val rhs = if (Cells.sharedAdd.get) in(Bits(32 bits)) else null
    val sub = if (Cells.sharedAdd.get) in Bool() else null
    val live = if (Cells.sharedAdd.get) out(Bits(33 bits)) else null
    val fill, sign = in Bool()
    val op = in Bits(2 bits)
    val zeroShift = in Bool()
    val mul, shift, left, arithmetic, ordinaryReady, advance = in Bool()
    val writeData = out Bits(32 bits)
    val readyInMem = out Bool()
  }
  noIoPrefix()
  val a = if (Cells.sharedAdd.get) io.sum else {
    val selected = Bits(32 bits)
    for (i <- 0 until 32)
      selected(i) := Cells.wide(io.sum(i), io.logicData(i), io.useLogic)
    selected | io.csrData
  }
  val b = io.factor
  val signedA = (io.shift && io.arithmetic) || (io.mul && io.op.xorR)
  val signedB = io.mul && !io.op(1) && (if (Cells.sharedAdd.get) io.op(0) else True)
  // Without shared addition, A[32] becomes bit zero of the high word.
  // This gives SLT/SLTU a zero-extended result without clearing A[31:0].
  val extend = signedA && a.msb
  val low = !io.slt && !((io.mul && io.op.orR) || (io.shift && !io.left && !io.zeroShift))
  // Duplicate sub in bit 0 of both terms. Their carry implements +1 in a-b.
  val x = if (Cells.sharedAdd.get) B(3 bits, default -> extend) ## a ## io.sub
          else B(3 bits, default -> extend) ## (extend || (io.slt && io.less)) ## a
  val product = if (Cells.dualDsp.getOrElse(true)) {
    val lower = new HalfProduct(false)
    val upper = new HalfProduct(true)
    for (m <- Seq(lower, upper)) {
      m.ASIGN := True
      m.BSIGN := True
      m.CASI := 0
      m.ACCLOAD := False
      m.CLK := ClockDomain.current.readClockWire
      m.CE := io.advance
      m.RESET := False
    }
    // BL is always unsigned. Only BH carries the sign of B.
    lower.A := b(15 downto 0).resize(18)
    lower.B := x
    upper.A := B(2 bits, default -> (signedB && b.msb)) ## b(31 downto 16)
    if (Cells.sharedAdd.get) {
      // Factor is 1 for addition, 0 for logic/CSR, RS2 or a power of two
      // for MUL/shift. A logic operation uses C alone.
      val alt = io.sub || (io.useLogic && !io.mul && !io.shift)
      val word = Bits(32 bits)
      for (i <- 0 until 32)
        word(i) := Cells.wide(io.rhs(i), io.logicData(i), alt)
      val addend = word | io.csrData
      lower.C := (addend ## io.sub).resize(54)
      io.live := lower.DOUT(33 downto 1)
      // PIPE_REG and CREG capture on the same EX/MEM edge. For low-word
      // results truncate the upper product so it cannot carry into U[39].
      upper.B := x(35 downto 33) ## io.logicData(31 downto 21) ## x(21 downto 0)
      val cross = (lower.DOUT.asSInt >> 16).resize(54).asBits
      val c = cross(53 downto 18) ## Mux(io.slt, io.less, cross(17)) ## cross(16 downto 0)
      // In the two unused legs, route the existing factor LUTs into
      // the LUT5 inputs. Selecting both levels with low preserves C.
      val middle = if (Cells.explicitMuxLut.getOrElse(true)) {
        val mid = Bits(10 bits)
        for (i <- 0 until 10) {
          val hi = Cells.wide(c(39+i), b(2*i+1), low)
          val lo = Cells.wide(b(2*i+2), lower.DOUT(1+i), low)
          mid(i) := Cells.wide(hi, lo, low, level = 6)
        }
        mid
      } else Mux(low, lower.DOUT(10 downto 1), c(48 downto 39))
      upper.C := lower.DOUT(15 downto 11) ## middle ## c(38 downto 0)
      upper.DOUT(48 downto 0) ## upper.DOUT(53 downto 39)
    } else {
      upper.B := x
      lower.C := 0
      upper.C := (lower.DOUT.asSInt >> 16).resize(54).asBits
      (upper.DOUT(47 downto 0) ## lower.DOUT(15 downto 0)).setName("unit_DOUT")
    }
  } else {
    val unit = new RegisteredMultiplier
    unit.A := x
    unit.B := B(4 bits, default -> (signedB && b.msb)) ## b
    unit.ASIGN := True
    unit.BSIGN := True
    unit.CLK := ClockDomain.current.readClockWire
    unit.CE := io.advance
    unit.RESET := False
    unit.DOUT
  }
  val lowReg = RegNextWhen(low, io.advance)
  // During narrow loads the upper word mux supplies sign or zero.
  // Keep bits 1:0 (the load address) outside the fill feedback path.
  val pick = Mux(io.fill, io.sign, lowReg)
  for (i <- 0 until 8)
    io.writeData(i) := Cells.lut(0xcaca, product(i+32), product(i), lowReg, False)
  for (i <- 8 until 32)
    io.writeData(i) := Cells.select(product(i+32), product(i), pick, io.fill)
  io.readyInMem := io.ordinaryReady || io.mul || io.shift
}
