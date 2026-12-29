# AsicNano V6.0.29

[中文](README.zh.md) · **English** · [Verification report](docs/asic_reports/asic_v6.0.29.md) · [V6.0.19 through V6.0.22](docs/asic_reports/asic_v6.0.19_to_v6.0.22.md) · [Initial baseline](docs/asic_baseline.md)

**V6.0.23 Processor and SoC Design Guide** · [English PDF](docs/AsicNano_cpu_design_v6023.en.pdf) · [中文版 PDF](docs/AsicNano_cpu_design_v6023.pdf) · [Design and optimization notes (Chinese)](docs/AsicNano_design_and_optimization.md)

AsicNano is an RV32I + Zmmul CPU optimized for **ASIC area**. Its three-stage pipeline issues one ordinary instruction every two cycles. Multiplication and shifts share the 32-bit integer adder/subtractor and writeback register. **The FPGA implementation uses zero DSP cores.**

![AsicNano V6.0.29 CPU. ASIC estimates are 1,667 GE for Nangate45 and 1,557 GE for SAED32. The FPGA implementation uses 281 LUTs, 52 FFs, 32 ALUs and 0 DSP cores. Short RTL simulations yield 1.090980 CoreMark/MHz and 0.770927 DMIPS/MHz.](docs/asic_reports/asic_v6.0.29_resources.svg)

*V6.0.23 pipeline diagram*

![AsicNano V6.0.23 three-stage pipeline showing ID, EX and MEM/WB, the shared adder, result feedback and falling-edge writeback.](docs/asic_reports/asic_v6.0.23_pipeline.en.png)

The gate counts above exclude the register file. The [ASIC comparison](#asic-gate-equivalents) also shows the cost of mapping it to standard cells.

Short RTL simulations project **27.27 CoreMark and 19.27 DMIPS** at 25 MHz. The board PLL remains at 27 MHz, where timing closure has not been established.

## Choosing a branch

All four cores use three stages for decode (ID), execution (EX), and memory access with writeback (MEM). The issue interval measures the cycles between independent ordinary instructions entering EX when fetch is ready and there are no stalls. The tables compare the default builds on GitHub as of 2026-12-29.

| Branch | Best fit | Issue interval | Pipeline behavior |
|---|---|---|---|
| **AsicNano** | Small ASIC core or an FPGA with no spare DSPs | 2 cycles | Alternates EX and MEM to share the integer adder and writeback register |
| [area](https://github.com/stonechs/TinyVexRiscv/tree/area) | High FPGA throughput | 1 cycle | Forwards a ready MEM result to either source operand of the next instruction |
| [fazy](https://github.com/stonechs/TinyVexRiscv/tree/fazy) | Small FPGA core with single-cycle issue | 1 cycle | Overlaps EX and MEM and waits for writeback on read-after-write dependencies |
| [atto](https://github.com/stonechs/TinyVexRiscv/tree/atto) | Minimize FPGA flip-flops | 2 cycles | Alternates EX and MEM. Instruction RAM holds the instruction and DSP registers hold the decoded fields |

### FPGA resources and Fmax

All rows use the default Tang Nano 4K configuration. Resource counts cover the CPU after synthesis. Gowin counts each LUT1 through LUT4 as one LUT on this **LUT4 architecture**. Fmax comes from post-route static timing analysis of the full design.

| Branch and version | LUT | FF | ALU | DSP primitives | Fmax (MHz) |
|---|---:|---:|---:|---|---:|
| [AsicNano V6.0.29](docs/asic_reports/asic_v6.0.29.md) | **281** | 52 | 32 | **0** | 25.451 |
| [area V4.8.62](https://github.com/stonechs/TinyVexRiscv/blob/a9f053bfec1358d1090ccff6c5ce7ef3291714a5/docs/v4_reports/official_v4862.md) | 487 | 102 | **11** | 2 × MULTALU36X18 | 27.007 |
| [fazy V5.0.36](https://github.com/stonechs/TinyVexRiscv/blob/e92c2c2ff7bcdacc9d0dd148abf2097d9d44143c/docs/fazy_reports/fazy_v5.0.36.md) | 310 | 55 | **11** | 2 × MULTALU36X18 | 29.431 |
| [atto V7.1.6](https://github.com/stonechs/TinyVexRiscv/blob/470edeeb4fd5d06a561d7bdbfafabcb6e1473f02/EXPERIMENT.md) | 340 | **15** | **11** | 2 × MULTALU36X18 | **30.568** |

Area, Fazy and Atto each use two `MULTALU36X18` primitives in one physical DSP block. **AsicNano uses no DSP cores** and saves 59 LUTs compared with Atto V7.1.6, at the cost of 37 more FFs.

### Scores per MHz and at 27 MHz

The scores come from RTL simulations of one CoreMark iteration (Zmmul `-O3`) and 100 Dhrystone iterations. The 27 MHz columns project all four cores to the same frequency. AsicNano passed timing at 25 MHz and the other three passed at 27 MHz. None of these four builds has been tested on the board.

| Branch and version | CoreMark/MHz | DMIPS/MHz | CoreMark @ 27 MHz | DMIPS @ 27 MHz |
|---|---:|---:|---:|---:|
| AsicNano V6.0.29 | 1.090980 | 0.770927 | 29.46 | 20.82 |
| area V4.8.62 | **3.844483** | **1.489342** | **103.80** | **40.21** |
| fazy V5.0.36 | 2.898064 | 1.190296 | 78.25 | 32.14 |
| atto V7.1.6 | 1.992973 | 0.785828 | 53.81 | 21.22 |

For back-to-back instructions such as `ADD x3, x1, x2` followed by `SUB x4, x3, x5`, area forwards the sum directly to the subtraction. Fazy waits for writeback. In these builds, area uses 177 more LUTs and 47 more FFs than fazy and delivers 32.7% higher CoreMark/MHz.

### Recent changes by branch

- **Area V4.8.62** revised the carry chain in the shared PC adder. Whole-design Fmax rose from 25.608 to 27.007 MHz, with only 0.010 ns of setup slack at 27 MHz.
- **Fazy V5.0.36** shares the DSP datapath between the default and IRQ builds. The tables use the default build with IRQs disabled. Enabling IRQs brings the CPU to 333 LUTs, 69 FFs and 11 ALUs, with a whole-design Fmax of 29.365 MHz.
- **Atto V7.1.6** lets synthesis infer the first stage of the low-byte selector for loads. Compared with V7.1.5, the CPU uses 8 fewer dedicated multiplexers and 9 more LUTs, with the same 15 logic FFs. The full design saves 6 CLS. Fmax fell from 33.294 to 30.568 MHz. Both benchmark cycle counts stayed the same.

## FPGA resources

| Version | LUT | FF | ALU | BSRAM | DSP cores | Board Fmax (MHz) |
|---|---:|---:|---:|---:|---:|---:|
| V6.0.23 | 252 | 66 | 32 | 2 | 0 | 27.300 |
| V6.0.25 | 270 | 55 | 32 | 2 | 0 | 25.028 |
| V6.0.26 | 275 | 55 | 32 | 2 | 0 | 25.286 |
| V6.0.27 | 276 | 55 | 32 | 2 | 0 | 25.987 |
| V6.0.28 | 277 | 52 | 32 | 2 | 0 | 25.028 |
| **V6.0.29** | **281** | **52** | **32** | 2 | **0** | **25.451** |

Gowin reports resource counts for `system_cpu` after synthesis and Fmax for the full design after routing on the GW1NSR-LV4CQN48PC6/I5. Compared with [V6.0.28](docs/asic_reports/asic_v6.0.28.md), the CPU uses eight fewer dedicated multiplexers and four more LUTs. Estimated CPU occupancy fell from 195 to **189 CLS**. Both routes passed the 25 MHz phased constraints. Placement 2 and routing 1 gave +0.355 ns setup and +0.709 ns hold slack. Routing 2 reached 25.552 MHz.

## Benchmarks

| Benchmark | Cycles | Instructions retired | Per MHz | 25 MHz | Board Fmax (25.451 MHz) |
|---|---:|---:|---:|---:|---:|
| CoreMark (Zmmul `-O3`) | 916,607 | 250,881 | 1.090980 | **27.27** | 27.77 |
| Dhrystone (100 iterations, DMIPS) | 73,827 | 36,213 | 0.770927 | **19.27** | 19.62 |

One CoreMark iteration is too short for an official score. The 25 MHz and Fmax columns are projections from simulation. This version has not been tested on a board.

## ASIC gate equivalents

| Cell library | Register file (RF) | V6.0.28 CPU | V6.0.29 CPU |
|---|---|---:|---:|
| [Nangate45](docs/asic_nangate45.md) | Excluded | 1,670 | **1,667** |
| Nangate45 | Standard cells | 15,273 | **15,252** |
| [SAED32 RVT SS](docs/asic_saed32.md) | Excluded | 1,632 | **1,557** |
| SAED32 RVT SS | Standard cells | 12,548 | **12,384** |

Yosys and ABC mapping results are rounded to whole gate equivalents (GE). One GE corresponds to NAND2_X1 in Nangate45 and NAND2X0_RVT in SAED32. The first row for each library excludes the 32 × 32-bit register file and its synchronous read ports. The second maps them to standard cells.

## Estimated ASIC frequency

For the falling-edge instruction fetch design (`e55e3af8`), OpenSTA estimates **151.47 MHz for the CPU alone** and **123.42 MHz for the full SoC** from synchronous setup timing.

These are pre-layout estimates using Nangate45 (TT, 1.10 V, 25 °C), a standard-cell register file and an assumed 0.50 ns SRAM read delay. High-fanout nets exceed library limits, and the SoC has nine reset removal violations. Neither frequency has been verified on silicon or through timing signoff.

## Default configuration

- RV32I + Zmmul supports MUL, MULH, MULHSU, and MULHU. Division and remainder instructions are unsupported.
- Without external stalls, an N-bit shift takes N+1 EX cycles. MUL takes 8, 16, or 32 EX cycles depending on the unsigned value of rs1. High-half multiplies take 33 EX cycles. Each instruction then spends one cycle in MEM.
- Direct redirects use the shared adder in the PC slot. JALR uses the original rs1 value and its immediate.
- The Tang Nano 4K configuration disables IRQs and uses a 13-bit PC, 8 KiB of instruction RAM, 4 KiB of data RAM, a 32-bit timer, and JTAG loading and status readback.

V6.0.29 preserves only the two address bits of the result register while waiting for a load. Byte and halfword loads share a selector, and serial multiply and shift operations reuse the writeback logic for feedback. For standalone integration, register `iBus.cmd.valid && iBus.cmd.ready` on the falling edge and return it on `iBus.rsp.valid`. See the [experiment results](docs/asic_reports/asic6028-cls.md).

## Build and test

Follow the [environment setup](docs/environment.md). Use `-SkipArea` to build and verify the FPGA design first, then map the same RTL to both libraries. Omitting this flag runs Nangate45 mapping automatically after a successful Gowin build.

```powershell
./script/asic/build.ps1 -SkipArea
./script/asic/firmware.ps1 -CoreMarkO3
$env:MAKEFLAGS='VM_PARALLEL_BUILDS=0'
python -B script/asic/benchmark.py build/asic_v6029_soc --coremark-o3
./script/asic/test_shift.ps1
python -B script/asic/nangate45.py build/asic_v6029_soc
python -B script/asic/nangate45.py build/asic_v6029_soc --tech saed32
```

The build writes to `build/asic_v6029_soc` and stops if the place-and-route directory already exists. Script parameters can override the local Java 17, sbt, and Gowin paths. See the [low-disk-space instructions](docs/known_failures.md) if Verilator runs out of space when compiling precompiled headers.

Benchmark results go to `bench/o3_results.json`. The commands above use the board constraints. To reproduce the reported 25 MHz timing and netlist tests, follow the [verification report](docs/asic_reports/asic_v6.0.29.md#复现) in a separate build directory.

## Source code

[AsicNano V6.0.29 hardware sources](src) · [CPU and SoC Scala sources](src/fazy/scala) · [Tang Nano 4K RTL and constraints](src/board/tangnano4k/rtl) · [JTAG loader](src/board/tangnano4k/rtl/jtag_user1_word_loader_sync_ip.v) · [Build and test scripts](script/asic)

AsicNano started from [Fazy commit `9cd70778`](https://github.com/stonechs/TinyVexRiscv/tree/9cd70778f41a51c5c6152403b3ac0a008d731ea3), shortly after [Fazy V5.0.29](https://github.com/stonechs/TinyVexRiscv/releases/tag/fazy-v5.0.29). The [V6.0.0 baseline](docs/asic_baseline.md) compares the two designs.

## Upstream and acknowledgments

The build uses a [local snapshot](src/upstream/vexriscv) of [SpinalHDL/VexRiscv at `baf7dc82`](https://github.com/SpinalHDL/VexRiscv/tree/baf7dc82f855eddaf5b0a20a6802c526f127e38a). The AsicNano SoC adapts the [Murax reference design](https://github.com/SpinalHDL/VexRiscv/blob/baf7dc82f855eddaf5b0a20a6802c526f127e38a/src/main/scala/vexriscv/demo/Murax.scala) from that revision.

We thank the SpinalHDL and VexRiscv contributors for the hardware description language, CPU framework and Murax example.

[VexRiscv MIT license](src/upstream/vexriscv/LICENSE)
