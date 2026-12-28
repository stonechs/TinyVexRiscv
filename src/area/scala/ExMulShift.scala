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

// One DSP block, two macro halves. Register the lower result after
// its ALU and the upper product before its ALU on the same EX/MEM edge.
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
    val logicData, csrData, sum, factor = in Bits(32 bits)
    val useLogic, slt, less = in Bool()
    val fill, sign = in Bool()
    val op = in Bits(2 bits)
    val zeroShift = in Bool()
    val mul, shift, left, arithmetic, ordinaryReady, advance = in Bool()
    val writeData = out Bits(32 bits)
    val readyInMem = out Bool()
  }
  noIoPrefix()
  val selected = Bits(32 bits)
  for (i <- 0 until 32)
    selected(i) := Cells.wide(io.sum(i), io.logicData(i), io.useLogic)
  // Only implemented CSR read bits need an OR. The selected word
  // is zero during CSR accesses, and csrData is zero otherwise.
  val a = selected | io.csrData
  val b = io.factor
  val signedA = (io.shift && io.arithmetic) || (io.mul && io.op.xorR)
  val signedB = io.mul && !io.op(1)
  // With factor one, A[32] becomes bit zero of the high word.
  // This gives SLT/SLTU a zero-extended result without clearing A[31:0].
  val extend = signedA && a.msb
  val x = B(3 bits, default -> extend) ## (extend || (io.slt && io.less)) ## a
  val product = if (Cells.dualDsp.getOrElse(true)) {
    val lower = new HalfProduct(false)
    val upper = new HalfProduct(true)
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
    // BL is always unsigned. Only BH carries the sign of B.
    lower.A := b(15 downto 0).resize(18)
    lower.C := 0
    upper.A := B(2 bits, default -> (signedB && b.msb)) ## b(31 downto 16)
    // U = X * BH + (T >>> 16), T = X * BL. The signed cross term
    // must be extended even when X is negative and BH is zero.
    upper.C := (lower.DOUT.asSInt >> 16).resize(54).asBits
    (upper.DOUT(47 downto 0) ## lower.DOUT(15 downto 0)).setName("unit_DOUT")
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
  val low = !io.slt && !((io.mul && io.op.orR) || (io.shift && !io.left && !io.zeroShift))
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
