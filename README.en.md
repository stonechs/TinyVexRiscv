# Fazy V5.0.38

[中文](README.md) · **English** · [Verification report](docs/fazy_reports/fazy_v5.0.38.md) · [Build data](docs/fazy_reports/v5038.json) · [IRQ design](docs/fazy_reports/irq_default_datapath.md)

**V5.0.36 CPU and SoC design guide** · [English PDF](docs/Fazy_cpu_design_v5036.en.pdf) · [中文版 PDF](docs/Fazy_cpu_design_v5036.pdf)

Fazy is an **RV32I + Zmmul** processor for small FPGAs. It shares **one physical DSP block** across integer addition, subtraction, multiplication and shifts. Independent instructions can enter EX every cycle. On a read-after-write (RAW) dependency, the pipeline stalls until the result reaches the register file.

![Fazy V5.0.38, default build. CPU resources are 360 LUTs, 55 FFs, 11 ALUs and 2 DSP macros. The SoC uses 377 CLS and reaches 29.600 MHz. Short simulations yield 2.898064 CoreMark/MHz and 1.190296 DMIPS/MHz.](docs/fazy_reports/fazy_v5.0.38_resources.svg)

At the Tang Nano 4K board clock of 27 MHz, the simulated cycle counts project to **78.25 CoreMark and 32.14 DMIPS**.

## Choosing a branch

All four designs use decode (ID), execute (EX) and memory/writeback (MEM) stages. The issue interval measures the cycles between independent instructions entering EX when fetch is ready. Dependencies, redirects, memory waits and multi-cycle operations reduce sustained throughput.

| Branch | Priority | Issue interval | Pipeline design |
|---|---|---|---|
| **fazy** | FPGA area | 1 cycle | Overlapping EX and MEM with RAW interlocks and no forwarding |
| [atto](https://github.com/stonechs/TinyVexRiscv/tree/atto) | FF and DSP count | 2 cycles | Alternating EX and MEM share one DSP macro for arithmetic and shifts |
| [AsicNano](https://github.com/stonechs/TinyVexRiscv/tree/AsicNano) | ASIC area | 2 cycles | Alternating EX and MEM reuse the adder/subtractor and writeback register for multiplies and shifts |
| [area](https://github.com/stonechs/TinyVexRiscv/tree/area) | Throughput and area | 1 cycle | MEM results can forward to either EX operand |

### FPGA resources and Fmax

Each row uses the default Tang Nano 4K configuration. LUT, FF, ALU and DSP counts cover the CPU. Fmax comes from post-route static timing analysis of the full design. Version links lead to the measurement records.

| Branch and version | LUT | FF | ALU | DSP primitives | Fmax (MHz) |
|---|---:|---:|---:|---|---:|
| [fazy V5.0.38](docs/fazy_reports/fazy_v5.0.38.md) | 360 | 55 | **11** | 2 × MULTALU36X18 | 29.600 |
| [atto V7.0.11](https://github.com/stonechs/TinyVexRiscv/blob/311516d0d2063804a4ecdc734e2d6d2b54938f46/README.md) | 253 | **34** | 13 | 1 × MULTALU36X18 | **30.131** |
| [AsicNano V6.0.23](https://github.com/stonechs/TinyVexRiscv/blob/4e3ac7b89293cdcd63f1ac29a8b61793a62ad7fd/docs/asic_reports/asic_v6.0.23.md) | **252** | 66 | 32 | **0** | 27.300 |
| [area V4.8.58](https://github.com/stonechs/TinyVexRiscv/blob/d4126d99753fd359e6672173c34c9a448734fef3/docs/v4_reports/official_v4858.md) | 489 | 102 | 42 | 1 × MULT36X36 | 27.414 |

### Scores per MHz and projections at 27 MHz

| Branch and version | CoreMark/MHz | DMIPS/MHz | CoreMark @ 27 MHz | DMIPS @ 27 MHz |
|---|---:|---:|---:|---:|
| fazy V5.0.38 | 2.898064 | 1.190296 | 78.25 | 32.14 |
| atto V7.0.11 | 1.911684 | 0.766762 | 51.62 | 20.70 |
| AsicNano V6.0.23 | 1.028133 | 0.697242 | 27.76 | 18.83 |
| area V4.8.58 | **3.844483** | **1.489342** | **103.80** | **40.21** |

Scores use cycle counts from short RTL simulations. Compared with area, the fazy CPU saves 129 LUTs, 47 FFs and 31 ALUs at the cost of waiting for writeback on dependent instructions.

## FPGA resources

Fazy V5.0.38 targets the `GW1NSR-LV4CQN48PC6/I5` with Gowin EDA 1.9.11.03 Education. CPU counts come from the `system_cpu` synthesis hierarchy and SoC counts from the post-route report. Each LUT1 through LUT4 counts as one LUT. Dedicated `MUX2_LUT5` and `MUX2_LUT6` cells are counted separately.

| Resource | Default CPU | Default SoC |
|---|---:|---:|
| LUT | 360 | 586 |
| FF | 55 | 185 |
| ALU | 11 | 45 |
| MUX2_LUT5 / MUX2_LUT6 | 87 / 0 | 113 / 0 |
| DSP macros | 2 | 2 |
| BSRAM | 2 | 8 |
| CLS | 231 including shared sites | 377 |

CPU occupancy fell from 241 CLS in [V5.0.37](docs/fazy_reports/fazy_v5.0.37.md) to **231 CLS**, including 197 exclusive sites and 34 shared sites. The CPU total across all LUTs, dedicated multiplexers and ALUs fell from 461 to 457. SoC occupancy fell from 387 to **377 CLS**. CPU counts use placement coordinates. The SoC total comes from the vendor report. See the [placement experiment](docs/fazy_reports/cls3.md).

Both `MULTALU36X18` macros occupy a single physical block, `DSP_R19[3]`. The SoC reaches 29.600 MHz with 3.254 ns setup slack and 0.558 ns hold slack at 27 MHz.

## Benchmarks and verification

Only the default configuration was tested for this revision. Short Verilator runs matched the cycle counts of V5.0.37. Scores are projected at 27 MHz and the Fmax from one routing run.

| Test | Cycles | Retired instructions | RAW stalls | 27 MHz | 29.600 MHz |
|---|---:|---:|---:|---:|---:|
| CoreMark (1 iteration) | 345,058 | 250,881 | 62,563 | 78.25 | 85.78 |
| Dhrystone (100 iterations, DMIPS) | 47,816 | 36,213 | 6,501 | 32.14 | 35.23 |

The default build passed 21 directed simulations and JTAG checks for synchronous acknowledgement, status reads and address increments.

**V5.0.38 has not been tested on hardware.** The [default V5.0.29 build](https://github.com/stonechs/TinyVexRiscv/releases/tag/fazy-v5.0.29) recorded the same benchmark cycle counts on a Tang Nano 4K. The short CoreMark run falls below the 10 seconds required for an official score.

## Default configuration

| Item | Configuration |
|---|---|
| ISA | RV32I + Zmmul (`MUL`, `MULH`, `MULHSU`, `MULHU`), no hardware divide or remainder |
| Memory | 8 KiB instruction RAM and 4 KiB data RAM. Bounds checks are off, so out-of-range addresses can alias memory. |
| Peripherals | GPIO, 32-bit timer, JTAG USER1 loading and USER2 status reads |
| Interrupts | Off by default. Hold the request until accepted. Entry is at `0x20` and `MRET` returns. EX redirects take priority. |
| Build options | `SocDsp=0`, `DspOutputReg=1`, `ExplicitMux2=1`, `TimerBits=32`, `BoundsCheck=0`, `InterruptEnable=0` |

## Build and test

Use the source at tag `fazy-v5.0.38` to reproduce these results. The `-Version` argument names the output directory and leaves the source revision unchanged. Follow the [environment notes](docs/environment.md) to set up Java 17, sbt 1.6.0, SpinalHDL 1.13.0, Gowin EDA 1.9.11.03 Education and OSS CAD Suite. Run PowerShell from the worktree root.

### Default build

```powershell
./script/release_fazy/build.ps1 -Version 5.0.38
python -B script/release_fazy/test_dsp.py --version 5.0.38
python -B script/release_fazy/benchmark.py build/v5038_socdsp0_soc
```

### Optional IRQ build (untested in this revision)

```powershell
./script/release_fazy/build.ps1 -Version 5.0.38 -InterruptEnable 1
python -B script/release_fazy/test_dsp.py --version 5.0.38 --interrupt-enable 1
python -B script/release_fazy/benchmark.py build/v5038_socdsp0_irq_soc
```

Each build has its own output directory and writes scores to `bench/results.json`. The build script refuses to overwrite an existing `impl/` directory. See the [reproduction steps](docs/fazy_reports/fazy_v5.0.38.md#复现) for environment variables and JTAG tests.

The default CPU uses 87 `MUX2_LUT5` cells and no `MUX2_LUT6` cells. Keep the generated CST constraints so that each of the 11 PC flip-flops shares a slot with its corresponding ALU. For inferred multiplexers, pass `-ExplicitMux2 0` to the build script and `--explicit-mux2 0` to the directed tests. This option was not retested for V5.0.38.

For prebuilt projects, download the [V5.0.33 release](https://github.com/stonechs/TinyVexRiscv/releases/tag/fazy-v5.0.33). Both the default and IRQ ZIPs contain a Gowin project, bitstream, RTL, firmware and host tools. Verify them against `SHA256SUMS.txt` on the release page.

### Yosys FPGA synthesis

Run the following command from this branch with the usual Scala toolchain, Python 3 and OSS CAD Suite. Set `OSS_CAD_SUITE` to the suite directory if Yosys is outside `PATH`.

```powershell
./script/release_fazy/build.ps1 -Version 5.0.38 -OssCad
```

The build writes `synth.json`, `gate.v` and `yosys.log` to `build/v5038_socdsp0_soc_oss/`. It stops after synthesis. Omit `-OssCad` for Gowin place and route and bitstream generation. Thanks to [@tansiret](https://github.com/tansiret) for proposing the open-source FPGA flow in [PR #1](https://github.com/stonechs/TinyVexRiscv/pull/1). See the [simulation commands and results](docs/oss_fpga.md).

## Source and history

[CPU and SoC Scala sources](src/fazy/scala) · [Tang Nano 4K RTL and constraints](src/board/tangnano4k/rtl) · [JTAG loader](src/board/tangnano4k/rtl/jtag_user1_word_loader_sync_ip.v) · [Build and test scripts](script/release_fazy)

[V5 development history](docs/fazy_reports/fazy_area_summary.md) · [V4 documentation](README-legacy.md)

## Upstream and acknowledgements

Fazy builds against the [vendored VexRiscv snapshot](src/upstream/vexriscv/UPSTREAM.md) at [SpinalHDL/VexRiscv commit `baf7dc82`](https://github.com/SpinalHDL/VexRiscv/tree/baf7dc82f855eddaf5b0a20a6802c526f127e38a). The SoC adapts the [Murax reference design](https://github.com/SpinalHDL/VexRiscv/blob/baf7dc82f855eddaf5b0a20a6802c526f127e38a/src/main/scala/vexriscv/demo/Murax.scala) from that revision. Thanks to the SpinalHDL and VexRiscv contributors.

[VexRiscv MIT license](src/upstream/vexriscv/LICENSE)
