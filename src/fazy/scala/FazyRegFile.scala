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
      // Select x0 at the narrow address port when SRC1 contributes a
      // constant. JALR still needs its original rs1 for the target, so
      // route it through the otherwise unused second port. Read the held
      // EX instruction on a stall, including a pending JALR dependency.
      val stalled = execute.arbitration.isStuck
      val ex = execute.input(INSTRUCTION)
      val di = decode.input(INSTRUCTION)
      // Use the same major-opcode mask as FazyPipeline.regSources.
      // SYSTEM instructions never consume port 1 on this core.
      def usesFirst(i: Bits): Bool = !i(2) && !(i(6) && i(4))
      val fromDecode = !stalled && usesFirst(di)
      val fromEx = stalled && usesFirst(ex)
      val first = UInt(5 bits)
      for (i <- 0 until 5)
        first(i) := Cells.lut(0xf888, di(15+i), fromDecode, ex(15+i), fromEx)
      // Select the JALR base independently on both sides of the
      // stall mux. A stalled instruction must re-read its own address.
      // The I-type immediate must not accidentally address a nonzero
      // register. In both the decode and hold paths JALR still reads rs1.
      def secondTag(i: Bits) = if (SharedAdd.zeroPort) {
        val base = i(6 downto 0) === B(0x67,7 bits)
        val data = !i(2) && i(5) && !(i(6) && i(4))
        val addr = Bits(5 bits)
        for (k <- 0 until 5)
          addr(k) := Cells.lut(0xf888, i(15+k), base, i(20+k), data)
        addr
      } else Mux(i(2), i(19 downto 15), i(24 downto 20))
      val nextTag = secondTag(di)
      val heldTag = secondTag(ex)
      val second = Bits(5 bits)
      for (i <- 0 until 5)
        second(i) := Cells.wide(nextTag(i), heldTag(i), stalled)
      execute.insert(RS1) := rf.readSync(first)
      execute.insert(RS2) := rf.readSync(second.asUInt)

      // Commit once, including a load only when its response has arrived.
      // x0 is initialized in the bitstream and is never written.
      val cd = ClockDomain.current
      val write = new ClockingArea(cd.copy(config = cd.config.copy(clockEdge = FALLING))) {
        val port = rf.writePort.setName("lastStageRegFileWrite")
        port.address := memory.output(INSTRUCTION)(11 downto 7).asUInt
        // FazyPipeline excludes rd=x0 before registering the write
        // enable. The MEM tag and enable share the same advance signal.
        port.valid := memory.arbitration.isFiring && memory.output(REGFILE_WRITE_VALID)
        port.data := memory.output(REGFILE_WRITE_DATA)
      }
    }
  }
}
