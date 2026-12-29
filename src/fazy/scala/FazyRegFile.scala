package vexriscv.demo

import spinal.core._
import spinal.lib._
import vexriscv._
import vexriscv.plugin._

// Use the two clock inputs of each SDPB. The board supplies registered
// load responses. MEM write enable, address and data must meet half a cycle.
class FazyRegFile extends RegFilePlugin(vexriscv.plugin.SYNC, zeroBoot = true, x0Init = false, readInExecute = true) {
  override def build(cpu: VexRiscv): Unit = {
    import cpu._
    import cpu.config._
    cpu plug new Area {
      val rf = Mem(Bits(32 bits), 32).setName("RegFilePlugin_regFile")
      rf.addAttribute(Verilator.public)
      rf.init(List.fill(32)(B(0,32 bits)))
      // Both synchronous read ports hold their outputs throughout EX and
      // MEM. JALR takes its base from port 2 while port 1 supplies zero.
      val di = decode.input(INSTRUCTION)
      val read = !decode.arbitration.isStuck
      val useFirst = !di(2) && !(di(6) && di(4))
      val first = Mux(useFirst, di(19 downto 15), B(0, 5 bits))
      val second = Mux(di(2), di(19 downto 15), di(24 downto 20))
      execute.insert(RS1) := rf.readSync(first.asUInt, enable = read)
      execute.insert(RS2) := rf.readSync(second.asUInt, enable = read)

      // Commit once, including a load only when its response has arrived.
      // x0 is initialized in the bitstream and is never written.
      val cd = ClockDomain.current
      val write = new ClockingArea(cd.copy(config = cd.config.copy(clockEdge = FALLING))) {
        val port = rf.writePort.setName("lastStageRegFileWrite")
        port.address := memory.output(INSTRUCTION)(11 downto 7).asUInt
        port.valid := memory.arbitration.isFiring && memory.output(REGFILE_WRITE_VALID)
        port.data := memory.output(REGFILE_WRITE_DATA)
      }
    }
  }
}
