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
      val rf = Mem(Bits(32 bits), 64).setName("RegFilePlugin_regFile")
      rf.addAttribute(Verilator.public)
      rf.init(List.fill(64)(B(0,32 bits)))
      // Decode advances only when EX is empty. The previous instruction
      // is then in MEM and writes on the preceding falling edge.
      // Keep the old JALR base through MEM even when rd aliases rs1.
      val di = decode.input(INSTRUCTION)
      val usesFirst = !di(2) && !(di(6) && di(4))
      // A spare address bit selects an initialized zero page when rs1
      // is not used. Writes always address the lower 32 words.
      val first = (!usesFirst ## di(19 downto 15)).asUInt
      val second = Mux(di(2), di(19 downto 15), di(24 downto 20)).asUInt.resize(6)
      execute.insert(RS1) := rf.readSync(first, enable = !decode.arbitration.isStuck)
      execute.insert(RS2) := rf.readSync(second, enable = !decode.arbitration.isStuck)

      // Commit once, including a load only when its response has arrived.
      // x0 is initialized in the bitstream and is never written.
      val cd = ClockDomain.current
      val write = new ClockingArea(cd.copy(config = cd.config.copy(clockEdge = FALLING))) {
        val port = rf.writePort.setName("lastStageRegFileWrite")
        port.address := memory.output(INSTRUCTION)(11 downto 7).asUInt.resize(6)
        // Decode the held instruction directly, including the rd=x0 guard.
        port.valid := memory.arbitration.isFiring && memory.output(REGFILE_WRITE_VALID)
        port.data := memory.output(REGFILE_WRITE_DATA)
      }
    }
  }
}
