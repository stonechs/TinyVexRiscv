package vexriscv.demo

import spinal.core._
import vexriscv._
import vexriscv.plugin._

object GenerateFazy {
  def main(args: Array[String]): Unit = {
    val width = args(0).toInt
    val debugAlignment = args(1).toBoolean
    val dspOutputReg = args.lift(2).getOrElse("1") match {
      case "1" => true
      case "0" => false
      case value => throw new IllegalArgumentException(s"DspOutputReg must be 0 or 1, got $value")
    }
    val interruptEnable = args.lift(5).getOrElse("0") match {
      case "1" => true
      case "0" => false
      case value => throw new IllegalArgumentException(s"InterruptEnable must be 0 or 1, got $value")
    }
    val explicitMux2 = args.lift(7).getOrElse("1") match {
      case "1" => true
      case "0" => false
      case value => throw new IllegalArgumentException(s"ExplicitMux2 must be 0 or 1, got $value")
    }
    val compressed = args.lift(8).contains("1")
    // Independent of RV32C enable. Zero keeps the readable FazyRvc expansion.
    val rvcOptimize = args.lift(9).getOrElse("1") match {
      case "1" => true
      case "0" => false
      case value => throw new IllegalArgumentException(s"RvcOptimize must be 0 or 1, got $value")
    }
    SpinalConfig(noRandBoot = true, headerWithRepoHash = false, targetDirectory = sys.env("VEX_OUT")).generateVerilog {
      val cfg = MuraxConfig.default.copy(coreFrequency = 27 MHz, gpioWidth = 1,
        pipelineDBus = false, onChipRamHexFile = sys.env("VEX_BOOT_HEX"))
      val plugins = cfg.cpuPlugins
      val bus = new FazyDBus
      plugins --= plugins.collect { case p: CsrPlugin => p }.toList
      val branch = new FazyBranch(debugAlignment, width)
      val src = new FazySrc(width)
      val shift = new FazyShift
      val mul = new FazyMul(shift, dspOutputReg)
      for (i <- plugins.indices) plugins(i) = plugins(i) match {
        case _: DBusSimplePlugin => bus
        case _: IBusSimplePlugin => new FazyFetch(width, branch, interruptEnable)
        case _: BranchPlugin => branch
        // Initialize both synchronous RF copies in the FPGA image. x0
        // stays zero across warm resets because writes to rd=0 are blocked
        // by the held instruction decode in FazyPipeline.
        case _: RegFilePlugin => new FazyRegFile
        case _: HazardSimplePlugin => new FazyHazard
        case _: IntAluPlugin => new FazyAlu(shift, mul)
        case _: SrcPlugin => src
        case _: LightShifterPlugin => shift
        case other => other
      }
      plugins += mul
      plugins += new FazyPipeline(bus, src, shift, mul)
      val boundsCheck = args.lift(4).getOrElse("0") match {
        case "0" => false
        case "1" => true
        case value => throw new IllegalArgumentException(s"BoundsCheck must be 0 or 1, got $value")
      }
      val timerBits = args.lift(6).getOrElse("32").toInt
      val shared = dspOutputReg && width == 13 && !debugAlignment
      require(!compressed || (shared && !interruptEnable))
      val soc = Cells.explicitMux2(explicitMux2) {
        Cells.sharedAdd(shared) {
          Cells.heldIram(shared) {
            Cells.compressed(compressed) {
              FazySoC(cfg, width, args.lift(3).getOrElse("0").toInt, boundsCheck, timerBits)
            }
          }
        }
      }
      soc.setDefinitionName("MuraxJtag")
      soc
    }
    if (compressed && rvcOptimize) {
      FazyRvcB300.install(java.nio.file.Paths.get(sys.env("VEX_OUT"), "MuraxJtag.v"))
    }
  }
}
