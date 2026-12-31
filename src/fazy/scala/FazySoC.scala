// Based on VexRiscv Murax.scala, upstream baf7dc82.
package vexriscv.demo

import spinal.core._
import spinal.lib._
import spinal.lib.bus.simple.{PipelinedMemoryBus, PipelinedMemoryBusConfig}
import spinal.lib.com.jtag.Jtag
import spinal.lib.com.spi.ddr.SpiXdrMaster
import spinal.lib.io.TriStateArray
import vexriscv.plugin._
import vexriscv.{VexRiscv, VexRiscvConfig, plugin}
import vexriscv.memory.MuraxDataSp4k

// Fixed Harvard board configuration, derived from the V4.5.1 SoC.
case class FazySoC(config: MuraxConfig, pcWidth: Int, socDsp: Int, boundsCheck: Boolean = false,
                   timerBits: Int = 32) extends Component {
  require(Set(0, 1, 3).contains(socDsp))
  import config._
  require(!genXip && !withNativeJtag && onChipRamSize == 8192 && gpioWidth == 1)

  val io = new Bundle {
    //Clocks / reset
    val asyncReset = in Bool()
    val mainClk = in Bool()
    val loaderHold = in Bool()
    val loaderCyc = in Bool()
    val loaderWe = in Bool()
    val loaderAdr = in UInt(32 bits)
    val loaderDat = in Bits(32 bits)
    val loaderSel = in Bits(4 bits)
    val loaderRdt = out Bits(32 bits)
    val debugPc = out Bits(32 bits)
    val debugMailbox = out Bits(40 bits)

    //Main components IO
    val jtag = ifGen(!config.withNativeJtag) (slave(Jtag()))

    //Peripherals IO
    val gpioA = master(TriStateArray(gpioWidth bits))

    val xip = ifGen(genXip)(master(SpiXdrMaster(xipConfig.ctrl.spi)))
  }

  val resetCtrlClockDomain = ClockDomain(
    clock = io.mainClk,
    config = ClockDomainConfig(
      resetKind = BOOT
    )
  )

  val resetCtrl = new ClockingArea(resetCtrlClockDomain) {
    val mainClkResetUnbuffered = Bool()

    // The feedback shift register cycles through the 63 nonzero states from 1.
    // Suppress the feedback at 0x20 so it enters zero and stays there.
    // Reset is asserted for the same 63 advances as the binary counter.
    val delay = Reg(Bits(6 bits)) init(1)
    val active = delay(4 downto 0).orR
    val feedback = (delay(5) ^ delay(4)) && active
    delay := delay(4 downto 0) ## feedback
    mainClkResetUnbuffered := delay.orR
    when(BufferCC(io.asyncReset)) { delay := 1 }

    //Create all reset used later in the design
    val mainClkReset = RegNext(mainClkResetUnbuffered)
    val systemReset  = RegNext(mainClkResetUnbuffered)
  }

  val systemClockDomain = ClockDomain(
    clock = io.mainClk,
    reset = resetCtrl.systemReset,
    frequency = FixedFrequency(coreFrequency)
  )

  val debugClockDomain = ClockDomain(
    clock = io.mainClk,
    reset = resetCtrl.mainClkReset,
    frequency = FixedFrequency(coreFrequency)
  )

  val system = new ClockingArea(systemClockDomain) {
    val pipelinedMemoryBusConfig = PipelinedMemoryBusConfig(
      addressWidth = 32,
      dataWidth = 32
    )

    val bigEndianDBus = config.cpuPlugins.exists(_ match{ case plugin : DBusSimplePlugin => plugin.bigEndian case _ => false})

    require(!pipelineDBus && !pipelineMainBus && !genXip)

    val cpu = new VexRiscv(VexRiscvConfig(
      withMemoryStage = true, withWriteBackStage = false,
      plugins = cpuPlugins += new DebugPlugin(debugClockDomain, hardwareBreakpointCount)))

    // GPIO input doubles as the single level-sensitive interrupt source.
    val fetch = cpu.plugins.collectFirst { case p: FazyFetch => p }.get
    if (fetch.interruptEnable) fetch.irqInput := io.gpioA.read(0)

    // Connect interrupts and debug in their respective clock domains.
    val timerInterrupt = False
    val externalInterrupt = False
    for(plugin <- cpu.plugins) plugin match{
      case plugin : CsrPlugin        => {
        plugin.externalInterrupt := externalInterrupt
        plugin.timerInterrupt := timerInterrupt
      }
      case plugin : DebugPlugin         => plugin.debugClockDomain{
        resetCtrl.systemReset setWhen(RegNext(plugin.io.resetOut))
        io.jtag <> plugin.io.bus.fromJtag()
      }
      case _ =>
    }

    val iBus = cpu.plugins.collectFirst { case p: IBusSimplePlugin => p.iBus }.get
    val dBus = cpu.plugins.collectFirst { case p: DBusSimplePlugin => p.dBus }.get
    val dataMaster = dBus.toPipelinedMemoryBus()
    dBus.rsp.error := False

    //****** MainBus slaves ********
    val spRam = new MuraxDataSp4k(withOutputClear = true)
    val ramBus = PipelinedMemoryBus(pipelinedMemoryBusConfig)
    ramBus <> spRam.io.bus
    // Instruction RAM has its own synchronous port. The loader writes both
    // memories while the CPU is held in reset. CPU stores affect only data RAM.
    require(!bigEndianDBus)
    val instructionRam = new FazyInstructionRam(onChipRamHexFile)
    // Word alignment is a protocol constraint in either configuration.
    val loaderAligned = io.loaderAdr(1 downto 0) === 0
    val loaderAddressValid = if (boundsCheck) io.loaderAdr < U(12288, 32 bits) && loaderAligned
                             else loaderAligned
    // Bit 13 selects the bank. The RAMs use only their physical address bits.
    val loaderData = io.loaderAdr(13)
    iBus.cmd.ready := !io.loaderHold
    val fetchRamEnable = iBus.cmd.fire
    instructionRam.io.cpuEnable := fetchRamEnable
    val loaderAccess = io.loaderHold && io.loaderCyc && loaderAddressValid
    instructionRam.io.loaderEnable := loaderAccess && !loaderData
    // Reset only the inactive SP output on the accepted loader access.
    // Both outputs then hold through the delayed USER1 capture.
    instructionRam.io.clearOutput := loaderAccess && loaderData
    val clearForLoader = loaderAccess && !loaderData
    // On narrow builds an accepted MMIO read clears only the RAM output,
    // so unused upper bits need no counter mux. With bounds checking keep
    // the previous RAM response for addresses outside the decoded windows.
    val narrowRead = timerBits < 32 && !boundsCheck
    if (narrowRead) {
      val clearForRead = dataMaster.cmd.fire && !dataMaster.cmd.write && dataMaster.cmd.address(31)
      spRam.io.clearOutput := clearForLoader || clearForRead
    } else spRam.io.clearOutput := clearForLoader
    instructionRam.io.loaderSelect := io.loaderHold
    instructionRam.io.loaderData := io.loaderDat
    instructionRam.io.loaderWrite := io.loaderWe
    // The fixed-latency IRAM reads on the falling edge. In the serial
    // core the request is stable until the next rising edge: EX blocks
    // fetch, MEM waits on registered readPending and loaderHold is synchronous.
    // Only the RAM data, not the response qualifier, crosses the half cycle.
    if (Cells.heldIram.get) iBus.rsp.valid := fetchRamEnable
    else iBus.rsp.valid := RegNext(iBus.cmd.fire) init(False)
    // The fetch unit clips every redirect, including traps, to pcWidth.
    // At most 13 bits address only the 8 KiB IRAM. Its output is ignored
    // until the first accepted request and held across Decode stalls.
    if (!boundsCheck || pcWidth <= 13) {
      iBus.rsp.inst := instructionRam.io.cpuData
      iBus.rsp.error := False
    } else {
      val inRange = (iBus.cmd.pc & U(0x80002000L, 32 bits)) === 0
      val validAddress = RegNextWhen(inRange, fetchRamEnable) init(False)
      iBus.rsp.inst := Mux(validAddress, instructionRam.io.cpuData, B(0, 32 bits))
      iBus.rsp.error := !validAddress
    }

    val cpuRamBus = PipelinedMemoryBus(pipelinedMemoryBusConfig)
    // The board wrapper holds the SoC in reset while the loader owns RAM.
    ramBus.cmd.valid := Mux(io.loaderHold, io.loaderCyc && loaderAddressValid && loaderData, cpuRamBus.cmd.valid)
    // Only bits 11:2 address both RAMs. In loader mode both banks
    // see the same word index. In CPU mode each receives its own bus.
    // The serial core shares the PC adder base LUT with the IRAM mux.
    // Select DRAM independently to keep its live DSP address off IRAM.
    val iramAddress = UInt(32 bits)
    val dramAddress = UInt(32 bits)
    for (i <- 0 until 32) {
      if (fetch.ramBase != null && i >= 2 && i <= 11) {
        iramAddress(i) := Cells.wide(fetch.ramBase(i-2), io.loaderAdr(i), io.loaderHold)
        dramAddress(i) := Mux(io.loaderHold, io.loaderAdr(i), cpuRamBus.cmd.address(i))
      } else if (i >= 2 && i <= 11) {
        iramAddress(i) := Cells.lut(0xcaca, iBus.cmd.pc(i), io.loaderAdr(i), io.loaderHold, False)
        dramAddress(i) := Cells.wide(cpuRamBus.cmd.address(i), iramAddress(i), io.loaderHold)
      } else {
        iramAddress(i) := Mux(io.loaderHold, io.loaderAdr(i), iBus.cmd.pc(i))
        dramAddress(i) := Mux(io.loaderHold, io.loaderAdr(i), cpuRamBus.cmd.address(i))
      }
    }
    instructionRam.io.address := iramAddress
    ramBus.cmd.address := dramAddress
    if (socDsp == 3) {
      ramBus.cmd.data := WriteSelector(io.loaderHold, io.loaderDat, cpuRamBus.cmd.data)
    } else if (cpu.service(classOf[FazyMul]).dspOutputReg) {
      // The two LUT5 outputs in a pair also feed the LUT6 selector.
      // Narrow stores duplicate the low half. Loader words never replicate.
      val high = cpu.service(classOf[FazyMul]).storeSource
      val replicate = !io.loaderHold && !dBus.cmd.size(1)
      for (i <- 0 until 16) {
        val lo = Cells.wide(cpuRamBus.cmd.data(i), io.loaderDat(i), io.loaderHold)
        val hi = Cells.wide(high(i), io.loaderDat(i + 16), io.loaderHold)
        ramBus.cmd.data(i) := lo
        ramBus.cmd.data(i + 16) := Cells.wide(hi, lo, replicate, level = 6)
      }
    } else {
      // Bits 31:8 already pass through a LUT to replicate SB/SH lanes.
      // Pair its output with the loader scan FF via the local wide mux.
      // The low byte comes directly from BSRAM and needs a normal mux.
      ramBus.cmd.data(7 downto 0) := Mux(io.loaderHold, io.loaderDat(7 downto 0), cpuRamBus.cmd.data(7 downto 0))
      for (i <- 8 until 32)
        ramBus.cmd.data(i) := Cells.wide(cpuRamBus.cmd.data(i), io.loaderDat(i), io.loaderHold)
    }
    ramBus.cmd.mask := Mux(io.loaderHold, io.loaderSel, cpuRamBus.cmd.mask)
    ramBus.cmd.write := Mux(io.loaderHold, io.loaderWe, cpuRamBus.cmd.write)
    cpuRamBus.cmd.ready := !io.loaderHold && ramBus.cmd.ready
    cpuRamBus.rsp.valid := !io.loaderHold && ramBus.rsp.valid
    cpuRamBus.rsp.data := ramBus.rsp.data
    // The OR folds into the USER1 scan register input LUT.
    io.loaderRdt := ramBus.rsp.data | instructionRam.io.loaderRead

    val timer = new MuraxCompactTimer(socDsp != 0, timerBits)
    val gpioACtrl = new CompactPmbGpio(fetch.interruptEnable)
    if (fetch.interruptEnable) {
      // Use the same second-stage sample for IRQ and GPIO readback.
      gpioACtrl.io.gpio.read(0) := fetch.irqSample
      io.gpioA.write := gpioACtrl.io.gpio.write
      io.gpioA.writeEnable := gpioACtrl.io.gpio.writeEnable
    } else io.gpioA <> gpioACtrl.io.gpio
    io.debugMailbox := 0

    val address = dataMaster.cmd.address
    val maskedHits = Bits(2 bits)
    if (boundsCheck) {
      // Retain the existing masked windows, including their high-bit aliases.
      maskedHits(0) := (address & U(0x80003000L, 32 bits)) === U(0x2000, 32 bits)
      maskedHits(1) := address(31) && address(30) && (address(29) || address(28))
    } else {
      // Only split RAM and MMIO. Never enable both slaves for one command.
      maskedHits(0) := !address(31)
      maskedHits(1) := address(31)
    }

    // All CPU slaves accept immediately unless the loader owns the bus.
    // Preserve the old word-aligned peripheral windows and GPIO aliases.
    val mmioValid = dataMaster.cmd.valid && maskedHits(1) && !io.loaderHold
    val deviceId = address(30 downto 28)
    val regIndex = address(4 downto 2)
    val gpioHit = mmioValid && deviceId === 7
    val timerHit = mmioValid && deviceId === 6
    val gpioSel = if (boundsCheck) gpioHit && regIndex <= 2 else gpioHit
    val timerSel = if (boundsCheck) timerHit && (regIndex === 0 || regIndex === 6) else timerHit
    def connectPeripheral(port: PipelinedMemoryBus, selected: Bool): Unit = {
      port.cmd.valid := selected
      port.cmd.address := (regIndex @@ U"00").resized
      port.cmd.write := dataMaster.cmd.write
      port.cmd.data := dataMaster.cmd.data
      port.cmd.mask := dataMaster.cmd.mask
    }
    connectPeripheral(timer.io.bus, timerSel)
    connectPeripheral(gpioACtrl.io.bus, gpioSel)
    cpuRamBus.cmd.payload := dataMaster.cmd.payload
    cpuRamBus.cmd.valid := dataMaster.cmd.valid && maskedHits(0) && !io.loaderHold
    dataMaster.cmd.ready := !io.loaderHold
    val readPending = RegNext(dataMaster.cmd.fire && !dataMaster.cmd.write) init(False)
    cpu.plugins.collectFirst { case p: FazyPipeline => p }.foreach { p =>
      if (p.loadPending != null) p.loadPending := readPending
    }
    dataMaster.rsp.valid := readPending

    // Both peripherals drive zero for unselected reads. Keep the RAM/MMIO
    // tag aligned with the response even if the next command changes address.
    // The upper bits have no GPIO source. Their RAM mask only needs
    // the delayed address bit since rsp.valid already qualifies the word.
    val mmioTag = RegNext(maskedHits(1))
    val mmioRead = readPending && mmioTag
    val readWord = Bits(32 bits)
    readWord(0) := Mux(mmioRead, timer.io.bus.rsp.data(0) | gpioACtrl.io.bus.rsp.data(0), cpuRamBus.rsp.data(0))
    for (i <- 1 until 32) {
      if (narrowRead && i >= timerBits) readWord(i) := cpuRamBus.rsp.data(i)
      else readWord(i) := (!mmioTag && cpuRamBus.rsp.data(i)) || timer.io.bus.rsp.data(i)
    }
    dataMaster.rsp.data := readWord
  }

  val cpuDebugPc = system.cpu.rework {
    val pc = out Bits(16 bits)
    pc := system.cpu.lastStagePc.asBits(15 downto 0)
    pc
  }
  io.debugPc := B(0, 16 bits) ## cpuDebugPc
}

// The original GPIO bank decodes only the low four address bits.
class CompactPmbGpio(synchronousInput: Boolean = false) extends Component {
  val io = new Bundle {
    val bus = slave(PipelinedMemoryBus(4, 32))
    val gpio = master(TriStateArray(1 bits))
  }
  val pins = if (synchronousInput) io.gpio.read else BufferCC(io.gpio.read)
  val output = Reg(Bits(1 bits))
  val enable = Reg(Bits(1 bits)) init(0)
  io.gpio.write := output
  io.gpio.writeEnable := enable
  val cmd = io.bus.cmd
  cmd.ready := True
  when(cmd.fire && cmd.write) {
    switch(cmd.address) {
      is(4) { output := cmd.data(0 downto 0) }
      is(8) { enable := cmd.data(0 downto 0) }
    }
  }
  val sample = cmd.address.mux(
    0 -> pins(0), 4 -> output(0), 8 -> enable(0), default -> False)
  val read = cmd.fire && !cmd.write
  io.bus.rsp.valid := RegNext(read) init(False)
  // Data is ignored on writes. Only the response valid bit needs write decode.
  io.bus.rsp.data := RegNext(cmd.valid && sample).asBits.resize(32)
}
