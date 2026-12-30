package vexriscv.demo

import spinal.core._
import spinal.lib._
import spinal.lib.bus.simple.PipelinedMemoryBus

// Gowin CUP mode propagates the carry for a one-bit increment.
private class TimerIncrementBit extends BlackBox {
  setDefinitionName("ALU")
  addGeneric("ALU_MODE", 6)
  val I0, I1, I3, CIN = in Bool()
  val SUM, COUT = out Bool()
}

// Commands are triggered by a bus write. Write data is ignored.
// A start command clears the counter and starts it on the next cycle.
class MuraxCompactTimer(useDsp: Boolean, timerBits: Int = 32) extends Component {
  require(Set(20, 24, 32).contains(timerBits))
  val io = new Bundle {
    val bus = slave(PipelinedMemoryBus(5, 32))
    val cycleCount = out Bits(32 bits)
  }
  val cmd = io.bus.cmd
  cmd.ready := True
  val start = cmd.fire && cmd.write && cmd.address === 0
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
    val next = UInt(timerBits bits)
    (0 until timerBits).foldLeft(True: Bool) { (carry, i) =>
      val bit = new TimerIncrementBit
      bit.I0 := counter(i)
      bit.I1 := False
      bit.I3 := False
      bit.CIN := carry
      next(i) := bit.SUM
      bit.COUT
    }
    when(start) { counter := 0 } elsewhen(running) { counter := next }
    counter
  }
  io.cycleCount := counter.asBits.resize(32)
  // Read the live count in the response cycle, as on the old bridge.
  val read = cmd.fire && !cmd.write
  io.bus.rsp.valid := RegNext(read) init(False)
  // Writes have no response. Keep the address match off the write decode.
  io.bus.rsp.data := Mux(RegNext(cmd.valid && cmd.address === 0x18), io.cycleCount, B(0, 32 bits))
}
