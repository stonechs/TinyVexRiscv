package vexriscv.demo

import spinal.core._
import vexriscv._
import vexriscv.plugin._

object GenerateFazy {
  def main(args: Array[String]): Unit = {
    val width = args(0).toInt
    val compressed = sys.env.get("VEX_COMPRESSED").contains("1")
    require(!compressed || (width == 13 && Ff50.unified), "Compressed fetch requires PC13 state6")
    val debugAlignment = args(1).toBoolean
    val interruptEnable = args.lift(5).getOrElse("0") match {
      case "1" => true
      case "0" => false
      case value => throw new IllegalArgumentException(s"InterruptEnable must be 0 or 1, got $value")
    }
    SpinalConfig(noRandBoot = true, headerWithRepoHash = false, targetDirectory = sys.env("VEX_OUT")).generateVerilog {
      val cfg = MuraxConfig.default.copy(coreFrequency = 20 MHz, gpioWidth = 1,
        pipelineDBus = false, onChipRamHexFile = sys.env("VEX_BOOT_HEX"))
      val plugins = cfg.cpuPlugins
      val timerBits = args.lift(6).getOrElse("32").toInt
      val bus = new FazyDBus(fullReadMux = timerBits == 32)
      plugins --= plugins.collect { case p: CsrPlugin => p }.toList
      val branch = new FazyBranch(debugAlignment, width)
      val shift = new FazyShift
      val src = new FazySrc(width, shift)
      for (i <- plugins.indices) plugins(i) = plugins(i) match {
        case _: DBusSimplePlugin => bus
        case _: IBusSimplePlugin => new FazyFetch(width, branch, interruptEnable, compressed)
        case _: BranchPlugin => branch
        // Initialize both synchronous RF copies in the FPGA image. x0
        // stays zero across warm resets because writes to rd=0 are blocked
        // by FazyPipeline throughout MEM.
        case _: RegFilePlugin => new FazyRegFile
        case _: HazardSimplePlugin => new NoHazardPlugin
        case _: IntAluPlugin => new FazyAlu
        case _: SrcPlugin => src
        case _: LightShifterPlugin => shift
        case other => other
      }
      plugins += new FazyPipeline(bus, src, shift)
      val boundsCheck = args.lift(4).getOrElse("0") match {
        case "0" => false
        case "1" => true
        case value => throw new IllegalArgumentException(s"BoundsCheck must be 0 or 1, got $value")
      }
      val soc = FazySoC(cfg, width, boundsCheck, timerBits, compressed)
      soc.setDefinitionName("MuraxJtag")
      soc
    }
  }
}
