# AsicNano V6.0.34

[Download the V6.0.34 project, bitstream, benchmark firmware and quick guides](https://github.com/stonechs/TinyVexRiscv/releases/tag/asic-v6.0.34)

[中文](README.zh.md) · **English** · [Verification report](docs/asic_reports/asic_v6.0.34.md) · [V6.0.19 through V6.0.22](docs/asic_reports/asic_v6.0.19_to_v6.0.22.md) · [Initial baseline](docs/asic_baseline.md)

**V6.0.23 Processor and SoC Design Guide** · [English PDF](docs/AsicNano_cpu_design_v6023.en.pdf) · [中文版 PDF](docs/AsicNano_cpu_design_v6023.pdf) · [Design and optimization notes (Chinese)](docs/AsicNano_design_and_optimization.md)

AsicNano is an RV32I + Zmmul CPU optimized for **ASIC area**. Its three-stage pipeline issues one ordinary instruction every two cycles. Multiplication and shifts share the 32-bit integer adder/subtractor and writeback register. **The FPGA implementation uses zero DSP cores.**

![AsicNano V6.0.34 CPU. ASIC estimates are 1,688 GE for Nangate45, 1,576 GE for SAED32 and 1,750 GE for SKY130 HD. The CPU uses 294 LUT4s, 52 FFs, 32 ALUs and 0 DSP cores. Short RTL simulations yield 1.427350 CoreMark/MHz and 0.770927 DMIPS/MHz.](docs/asic_reports/asic_v6.0.34_resources.svg)

All six shift instructions take at most **17 EX cycles**. Repositioning 15 LUTs and nine FFs reduced CPU occupancy from 188 CLS in V6.0.33 to **181 CLS**, including shared locations. Gate counts exclude the register file.

**[Phased timing passed at 25 MHz](docs/asic_reports/asic_v6.0.34.md)** with 0.466 ns of worst setup slack. The board PLL still runs at 27 MHz. Rerouting at that frequency produced six setup violations. The [Tang Nano 4K board test](docs/asic_reports/asic_v6.0.34.md#实板验证) passed at the nominal 27 MHz PLL setting. The bitstream remains experimental.

*V6.0.23 pipeline diagram*

![AsicNano V6.0.23 three-stage pipeline showing ID, EX and MEM/WB, the shared adder, result feedback and falling-edge writeback.](docs/asic_reports/asic_v6.0.23_pipeline.en.png)

## Choosing a branch

All four cores use three stages for decode (ID), execution (EX), and memory access with writeback (MEM). The issue interval measures the cycles between independent ordinary instructions entering EX when fetch is ready and there are no stalls. The tables compare this version with the default builds of the other branches as of 2026-12-29.

| Branch | Best fit | Issue interval | Pipeline behavior |
|---|---|---|---|
| **AsicNano** | Small ASIC core or an FPGA with no spare DSPs | 2 cycles | Alternates EX and MEM to share the integer adder and writeback register |
| [area](https://github.com/stonechs/TinyVexRiscv/tree/area) | High FPGA throughput | 1 cycle | Forwards a ready MEM result to either source operand of the next instruction |
| [fazy](https://github.com/stonechs/TinyVexRiscv/tree/fazy) | Small FPGA core with single-cycle issue | 1 cycle | Overlaps EX and MEM and waits for writeback on read-after-write dependencies |
| [atto](https://github.com/stonechs/TinyVexRiscv/tree/atto) | Minimize FPGA flip-flops | 2 cycles | Alternates EX and MEM. Instruction RAM holds the instruction and DSP registers hold the decoded fields |

### FPGA resources and Fmax

The resource columns cover the CPU on Tang Nano 4K. **LUT4** counts each Gowin LUT1 through LUT4 instance as one unit. Fmax comes from whole-design post-route timing analysis. AsicNano uses phased constraints at 25 MHz. The other branches use 27 MHz constraints.

| Branch and version | LUT4 | FF | ALU | DSP primitives | Fmax (MHz) |
|---|---:|---:|---:|---|---:|
| [AsicNano V6.0.34](docs/asic_reports/asic_v6.0.34.md) | **294** | 52 | 32 | **0** | 27.635 |
| [area V4.8.62](https://github.com/stonechs/TinyVexRiscv/blob/a9f053bfec1358d1090ccff6c5ce7ef3291714a5/docs/v4_reports/official_v4862.md) | 487 | 102 | **11** | 2 × MULTALU36X18 | 27.007 |
| [fazy V5.0.36](https://github.com/stonechs/TinyVexRiscv/blob/e92c2c2ff7bcdacc9d0dd148abf2097d9d44143c/docs/fazy_reports/fazy_v5.0.36.md) | 310 | 55 | **11** | 2 × MULTALU36X18 | 29.431 |
| [atto V7.1.7](https://github.com/stonechs/TinyVexRiscv/blob/7c49fd9cc8b656450e9dee4b9544a1513b080e63/EXPERIMENT.md) | 339 | **15** | **11** | 2 × MULTALU36X18 | **33.452** |

Area, Fazy and Atto each use two `MULTALU36X18` primitives in one physical DSP block. **AsicNano uses no DSP cores** and saves 45 LUT4s compared with Atto V7.1.7, at the cost of 37 more FFs.

### Scores per MHz and at 27 MHz

The scores come from RTL simulations of one CoreMark iteration (Zmmul `-O3`) and 100 Dhrystone iterations. The 27 MHz columns project all four cores to the same frequency. AsicNano passed timing at 25 MHz only and the other three passed at 27 MHz. On the Tang Nano 4K, AsicNano matched both simulated cycle counts in all five runs of each benchmark.

| Branch and version | CoreMark/MHz | DMIPS/MHz | CoreMark @ 27 MHz | DMIPS @ 27 MHz |
|---|---:|---:|---:|---:|
| AsicNano V6.0.34 | 1.427350 | 0.770927 | 38.54 | 20.82 |
| area V4.8.62 | **3.844483** | **1.489342** | **103.80** | **40.21** |
| fazy V5.0.36 | 2.898064 | 1.190296 | 78.25 | 32.14 |
| atto V7.1.7 | 1.992973 | 0.785828 | 53.81 | 21.22 |

For back-to-back instructions such as `ADD x3, x1, x2` followed by `SUB x4, x3, x5`, area forwards the sum directly to the subtraction. Fazy waits for writeback. In these builds, area uses 177 more LUT4s and 47 more FFs than fazy and delivers 32.7% higher CoreMark/MHz.

### Recent changes by branch

- **Area V4.8.62** revised the carry chain in the shared PC adder. Whole-design Fmax rose from 25.608 to 27.007 MHz, with only 0.010 ns of setup slack at 27 MHz.
- **Fazy V5.0.36** keeps the default IRQ-disabled RTL unchanged from V5.0.35. The IRQ build now also shares one physical DSP block across integer addition, subtraction, multiplication and shifts. Compared with the V5.0.35 IRQ build, CPU usage fell from 43 to 11 ALUs and from 80 to 69 FFs, while LUT4s rose from 316 to 333. Whole-design Fmax for the IRQ build is 29.365 MHz.
- **Atto V7.1.7** reuses the PC base and reorders the DSP preload fields. Compared with V7.1.6, the CPU uses one fewer LUT4 and two fewer dedicated multiplexers, with the same 15 logic FFs. Fmax rose from 30.568 to 33.452 MHz. Benchmark cycle counts stayed the same.

## FPGA resources

Each CPU uses two BSRAM blocks and **zero DSP cores**. MUX counts dedicated multiplexers in the routed netlist. The sum counts logic primitives. CPU CLS estimates occupied locations, including shared ones. Fmax covers the full design.

| Version | CPU CLS | LUT4 | FF | ALU | MUX | LUT4+ALU+MUX | Fmax (MHz) |
|---|---:|---:|---:|---:|---:|---:|---:|
| [V6.0.23](docs/asic_reports/asic_v6.0.23.md) | 264 | 252 | 66 | 32 | 239 | 523 | 27.300 |
| [V6.0.24](docs/asic_reports/asic_v6.0.24.md) | 211 | 270 | 55 | 32 | 137 | 439 | 25.028 |
| [V6.0.25](docs/asic_reports/asic_v6.0.25.md) | 211 | 270 | 55 | 32 | 137 | 439 | 25.028 |
| [V6.0.26](docs/asic_reports/asic_v6.0.26.md) | 199 | 275 | 55 | 32 | 106 | 413 | 25.286 |
| [V6.0.27](docs/asic_reports/asic_v6.0.27.md) | 197 | 276 | 55 | 32 | 106 | 414 | 25.987 |
| [V6.0.28](docs/asic_reports/asic_v6.0.28.md) | 195 | 277 | 52 | 32 | 106 | 415 | 25.028 |
| [V6.0.29](docs/asic_reports/asic_v6.0.29.md) | 189 | 281 | 52 | 32 | 98 | 411 | 25.451 |
| [V6.0.30](docs/asic_reports/asic_v6.0.30.md) | 188 | 281 | 52 | 32 | 98 | 411 | 25.458 |
| [V6.0.31](docs/asic_reports/asic_v6.0.31.md) | 201 | 292 | 52 | 32 | 98 | 422 | 19.391 |
| [V6.0.32](docs/asic_reports/asic_v6.0.32.md) | 196 | 294 | 52 | 32 | 98 | 424 | 27.440 |
| [V6.0.33](docs/asic_reports/asic_v6.0.33.md) | 188 | 294 | 52 | 32 | 98 | 424 | 26.354 |
| **[V6.0.34](docs/asic_reports/asic_v6.0.34.md)** | **181** | **294** | **52** | **32** | **98** | **424** | **27.635** |

V6.0.23 used 27 MHz constraints. The [V6.0.24 report](docs/asic_reports/asic_v6.0.24.md) includes the V6.0.23 CLS and MUX audit. V6.0.24 onward uses [25 MHz phased constraints](script/asic/iram_yrx_25.sdc).

V6.0.34 occupies 165 exclusive and 16 shared CPU locations. The [build script](script/asic/reuse25.py) generates a 27 MHz placement guide, fixes logic positions and reroutes at 25 MHz. RTL and timing constraints match V6.0.33. The extra false-path exception used for diagnosis is excluded.

## Benchmarks

| Benchmark | Cycles | Instructions retired | Per MHz | 25 MHz | Fmax (27.635 MHz) |
|---|---:|---:|---:|---:|---:|
| CoreMark (Zmmul `-O3`) | 700,599 | 250,881 | 1.427350 | 35.68 | 39.44 |
| Dhrystone (100 iterations, DMIPS) | 73,827 | 36,213 | 0.770927 | 19.27 | 21.30 |

One CoreMark iteration is too short for an official score. The totals at 25 MHz and Fmax are projections from simulation. Only 25 MHz passed static timing analysis. The board tests used the nominal 27 MHz PLL setting without an independent frequency measurement.

## ASIC gate equivalents

| Cell library | Register file (RF) | V6.0.33 CPU | V6.0.34 CPU |
|---|---|---:|---:|
| [Nangate45](docs/asic_nangate45.md) | Excluded | 1,688 | **1,688** |
| Nangate45 | Standard cells | 15,277 | **15,277** |
| [SAED32 RVT SS](docs/asic_saed32.md) | Excluded | 1,576 | **1,576** |
| SAED32 RVT SS | Standard cells | 12,057 | **12,057** |
| [SkyWater SKY130 HD](docs/asic_sky130.md) | Excluded | 1,750 | **1,750** |
| SkyWater SKY130 HD | Standard cells | 15,630 | **15,630** |

Yosys and ABC mapping results are rounded to whole gate equivalents (GE). The respective references for one GE are `NAND2_X1`, `NAND2X0_RVT` and `sky130_fd_sc_hd__nand2_1`. GE ratios across libraries do not predict die area ratios. The first row for each library excludes the 32 × 32-bit register file and its synchronous read ports. The second maps them to standard cells.

## Earlier ASIC timing estimate (`e55e3af8`)

For this earlier falling-edge fetch design, OpenSTA estimates **151.47 MHz for the CPU alone** and **123.42 MHz for the full SoC** from synchronous setup timing.

These are pre-layout estimates using Nangate45 (TT, 1.10 V, 25 °C), a standard-cell register file and an assumed 0.50 ns SRAM read delay. High-fanout nets exceed library limits, and the SoC has nine reset removal violations. Neither frequency has been verified on silicon or through timing signoff.

## Default configuration

- RV32I + Zmmul supports MUL, MULH, MULHSU, and MULHU. Division and remainder instructions are unsupported.
- Without external stalls, an N-bit shift takes 1 + min(N, 32 − N) EX cycles. MUL takes 8, 16, or 32 EX cycles depending on the unsigned value of rs1. High-half multiplies take 33 EX cycles. Each instruction then spends one cycle in MEM.
- Direct redirects use the shared adder in the PC slot. JALR uses the original rs1 value and its immediate.
- The Tang Nano 4K configuration disables IRQs and uses a 13-bit PC, 8 KiB of instruction RAM, 4 KiB of data RAM, a 32-bit timer, and JTAG loading and status readback.

The CPU preserves only the two address bits of the result register while waiting for a load. Byte and halfword loads share a selector, and serial multiply and shift operations reuse the writeback logic for feedback. For standalone integration, register `iBus.cmd.valid && iBus.cmd.ready` on the falling edge and return it on `iBus.rsp.valid`. See the [experiment results](docs/asic_reports/asic6028-cls.md).

## Build and test

Follow the [environment setup](docs/environment.md). Use `-SkipArea` to build and verify the FPGA design first, then map the same RTL to all three libraries. Omitting this flag runs Nangate45 mapping automatically after a successful Gowin build.

```powershell
./script/asic/build.ps1 -Compact25 -SkipArea
./script/asic/firmware.ps1 -CoreMarkO3
Copy-Item build/asic_v6034_soc/firmware_o3 build/asic_v6034_compact25_soc -Recurse -Force
$env:MAKEFLAGS='VM_PARALLEL_BUILDS=0'
python -B script/asic/benchmark.py build/asic_v6034_compact25_soc --coremark-o3
./script/asic/test_shift.ps1 -Design build/asic_v6034_compact25_soc
./script/asic/test_pc_width.ps1 -PcWidth 13 -Design build/asic_v6034_compact25_soc
python -B tests/asic/feedback_guard.py
python -B tests/asic/lane_feedback_guard.py build/asic_v6034_compact25_soc
python -B script/asic/nangate45.py build/asic_v6034_compact25_soc
python -B script/asic/nangate45.py build/asic_v6034_compact25_soc --tech saed32
python -B script/asic/nangate45.py build/asic_v6034_compact25_soc --tech sky130
```

The build writes to `build/asic_v6034_compact25_soc` and stops if the place-and-route directory already exists. Script parameters can override the local Java 17, sbt, and Gowin paths. See the [low-disk-space instructions](docs/known_failures.md) if Verilator runs out of space when compiling precompiled headers.

Benchmark results go to `bench/o3_results.json`. Omit `-Compact25` for the default board constraints. See the [reproduction steps](docs/asic_reports/asic_v6.0.34.md#复现).

## Source code

[AsicNano V6.0.34 hardware sources](src) · [CPU and SoC Scala sources](src/fazy/scala) · [Tang Nano 4K RTL and constraints](src/board/tangnano4k/rtl) · [JTAG loader](src/board/tangnano4k/rtl/jtag_user1_word_loader_sync_ip.v) · [Build and test scripts](script/asic)

AsicNano started from [Fazy commit `9cd70778`](https://github.com/stonechs/TinyVexRiscv/tree/9cd70778f41a51c5c6152403b3ac0a008d731ea3), shortly after [Fazy V5.0.29](https://github.com/stonechs/TinyVexRiscv/releases/tag/fazy-v5.0.29). The [V6.0.0 baseline](docs/asic_baseline.md) compares the two designs.

## Upstream and acknowledgments

The build uses a [local snapshot](src/upstream/vexriscv) of [SpinalHDL/VexRiscv at `baf7dc82`](https://github.com/SpinalHDL/VexRiscv/tree/baf7dc82f855eddaf5b0a20a6802c526f127e38a). The AsicNano SoC adapts the [Murax reference design](https://github.com/SpinalHDL/VexRiscv/blob/baf7dc82f855eddaf5b0a20a6802c526f127e38a/src/main/scala/vexriscv/demo/Murax.scala) from that revision.

We thank the SpinalHDL and VexRiscv contributors for the hardware description language, CPU framework and Murax example.

[VexRiscv MIT license](src/upstream/vexriscv/LICENSE)
