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
      // Read only on Decode -> EX. The previous MEM write occurs on
      // the falling edge before this rising edge. Both ports hold their
      // outputs through multicycle EX and through the JALR target add.
      val read = decode.arbitration.isFiring
      val di = decode.input(INSTRUCTION)
      // Both addresses connect directly to the synchronous read ports.
      // Hold rs1 through the target cycle even when JALR writes rs1.
      val fetch = cpu.service(classOf[FazyFetch])
      val addresses = if (fetch.compactRf) execute.input(fetch.RF_FIELDS) else null
      val first = if (fetch.compactRf) addresses(9 downto 5) else di(19 downto 15)
      val second = if (fetch.compactRf) addresses(14 downto 10) else di(24 downto 20)
      execute.insert(RS1) := rf.readSync(first.asUInt, enable = read)
      execute.insert(RS2) := rf.readSync(second.asUInt, enable = read)

      // Commit once, including a load only when its response has arrived.
      // x0 is initialized in the bitstream and is never written.
      val cd = ClockDomain.current
      val write = new ClockingArea(cd.copy(config = cd.config.copy(clockEdge = FALLING))) {
        val port = rf.writePort.setName("lastStageRegFileWrite")
        port.address := (if (fetch.compactRf) addresses(4 downto 0)
          else memory.output(INSTRUCTION)(11 downto 7)).asUInt
        // FazyPipeline decodes rd and the write enable (excluding x0)
        // from IRAM DO, which changes only after this edge.
        port.valid := memory.arbitration.isFiring && memory.output(REGFILE_WRITE_VALID)
        port.data := memory.output(REGFILE_WRITE_DATA)
      }
    }
  }
}
