package vexriscv.demo

import spinal.core._
import spinal.lib._
import spinal.lib.bus.amba3.apb._

// Gowin CUP mode propagates the carry for a one-bit increment.
private class TimerIncrementBit extends BlackBox {
  setDefinitionName("ALU")
  addGeneric("ALU_MODE", 6)
  val I0, I1, I3, CIN = in Bool()
  val SUM, COUT = out Bool()
}

// Commands are triggered by an APB write access. PWDATA is ignored.
// A start command clears the counter and starts it on the next cycle.
class MuraxCompactTimer(useDsp: Boolean, timerBits: Int = 32) extends Component {
  require(Set(20, 24, 32).contains(timerBits))
  val io = new Bundle {
    val apb = slave(Apb3(addressWidth = 5, dataWidth = 32))
    val cycleCount = out Bits(32 bits)
  }
  val access = io.apb.PSEL(0) && io.apb.PENABLE
  val command = access && io.apb.PWRITE
  val start = command && io.apb.PADDR === U(0x00, 5 bits)
  val running = RegInit(False)
  when(start) { running := True }
  val counter = if (useDsp) {
    // The low 32 bits wrap independently of the unused high bits.
    val tick = new TimerAccumulator
    tick.A := 1
    tick.B := 0
    tick.CASI := 0
    tick.ACCLOAD := True
    tick.ASIGN := False
    tick.BSIGN := False
    tick.CE := running
    tick.RESET := start || ClockDomain.current.isResetActive
    tick.DOUT(timerBits-1 downto 0).asUInt
  } else {
    // systemReset is generated and stretched in this same clock domain.
    val countDomain = ClockDomain.current.copy(
      config = ClockDomain.current.config.copy(resetKind = SYNC))
    val counter = countDomain(Reg(UInt(timerBits bits)) init(0))
    // Clear wins over a carry, including a restart on the wrap cycle.
    // A single ALU chain drives the low bits. Each group of four upper
    // FFs has a common enable and four independent LUT4 next-state bits.
    val low = sys.env.getOrElse("FAZY_TIMER_LOW", timerBits.toString).toInt
    require(low >= 4 && low <= timerBits && (timerBits - low) % 4 == 0)
    val next = UInt(low bits)
    val overflow = (0 until low).foldLeft(True: Bool) { (carry, i) =>
      val bit = new TimerIncrementBit
      bit.I0 := counter(i)
      bit.I1 := False
      bit.I3 := False
      bit.CIN := carry
      next(i) := bit.SUM
      bit.COUT
    }
    when(start) { counter(low-1 downto 0) := 0 } elsewhen(running) {
      counter(low-1 downto 0) := next
    }
    (low until timerBits by 4).foldLeft(overflow) { (enable, base) =>
      val digit = counter(base+3 downto base)
      val advanced = UInt(4 bits)
      advanced(0) := !digit(0)
      for (i <- 1 until 4) advanced(i) := digit(i) ^ digit(i-1 downto 0).andR
      when(start) { counter(base+3 downto base) := 0 } elsewhen(running && enable) {
        counter(base+3 downto base) := advanced
      }
      enable && digit.andR
    }
    counter
  }
  io.cycleCount := counter.asBits.resize(32)
  io.apb.PRDATA := Mux(io.apb.PADDR === U(0x18, 5 bits), counter.asBits.resize(32), B(0, 32 bits))
  io.apb.PREADY := True
  io.apb.PSLVERROR := False
}
