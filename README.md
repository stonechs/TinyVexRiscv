# AsicNano V6.0.23

[中文](README.zh.md) · **English** · [Verification report](docs/asic_reports/asic_v6.0.23.md) · [V6.0.19 through V6.0.22](docs/asic_reports/asic_v6.0.19_to_v6.0.22.md) · [Initial baseline](docs/asic_baseline.md)

**Processor and SoC Design Guide** · [English PDF](docs/AsicNano_cpu_design_v6023.en.pdf) · [中文版 PDF](docs/AsicNano_cpu_design_v6023.pdf)

AsicNano is an RV32I + Zmmul CPU optimized for **ASIC area**. Its three-stage pipeline issues one ordinary instruction every two cycles. Multiplication and shifts share the 32-bit integer adder/subtractor and writeback register. **The FPGA implementation uses zero DSP cores.**

![AsicNano V6.0.23 CPU. ASIC estimates are 1,885 GE for Nangate45 and 1,785 GE for SAED32. The FPGA implementation uses 252 LUTs, 66 FFs, 32 ALUs and 0 DSP cores. Short RTL simulations yield 1.028133 CoreMark/MHz and 0.697242 DMIPS/MHz.](docs/asic_reports/asic_v6.0.23_resources.svg)

The gate counts above exclude the register file. The [ASIC comparison](#asic-gate-equivalents) also shows the cost of mapping it to standard cells.

Short RTL simulations project **27.76 CoreMark and 18.83 DMIPS** at 27 MHz.

## Choosing a branch

All four designs use three stages for decode (ID), execution (EX), and memory access with writeback (MEM). The issue interval below measures how often independent, single-cycle operations can enter EX when instructions are ready and there are no extra stalls. Multi-cycle operations, data dependencies, redirects, and memory waits can reduce throughput.

| Branch | Design goal | Issue interval | Pipeline behavior |
|---|---|---|---|
| **AsicNano** | Minimize ASIC area | 1 instruction every 2 cycles | Alternates EX and MEM to share the adder/subtractor and writeback register |
| [fazy](https://github.com/stonechs/VexRiscv/tree/fazy) | Minimize FPGA area | 1 instruction per cycle | Overlaps EX and MEM, stalling on read-after-write dependencies |
| [atto](#atto) | Reduce FPGA register and DSP use | 1 instruction every 2 cycles | Alternates EX and MEM and shares one DSP macro across arithmetic and shifts |
| [area](https://github.com/stonechs/VexRiscv/tree/area) | Balance FPGA throughput and area | 1 instruction per cycle | Forwards the MEM result directly to either source operand of the next instruction |

### FPGA resources and Fmax

All rows use the default Tang Nano 4K configuration. Resource counts cover the CPU only. Fmax is the post-route frequency of the full design. The DSP column lists primitive counts and types to distinguish multiplier widths.

| Branch and version | LUT | FF | ALU | DSP primitives | Fmax (MHz) |
|---|---:|---:|---:|---|---:|
| [AsicNano V6.0.23](docs/asic_reports/asic_v6.0.23.md) | **252** | 66 | 32 | **0** | 27.300 |
| [fazy V5.0.33](https://github.com/stonechs/VexRiscv/blob/fazy/docs/fazy_v5.0.33.md) | 280 | 66 | 43 | 2 × MULTALU36X18 | **30.407** |
| [atto V7.0.10](#atto) | 258 | **34** | 13 | 1 × MULTALU36X18 | 29.972 |
| [area V4.8.58](https://github.com/stonechs/VexRiscv/blob/area/docs/official_v4858.md) | 489 | 102 | 42 | 1 × MULT36X36 | 27.414 |

### Scores per MHz and at 27 MHz

| Branch and version | CoreMark/MHz | DMIPS/MHz | CoreMark @ 27 MHz | DMIPS @ 27 MHz |
|---|---:|---:|---:|---:|
| AsicNano V6.0.23 | 1.028133 | 0.697242 | 27.76 | 18.83 |
| fazy V5.0.33 | 2.898064 | 1.190296 | 78.25 | 32.14 |
| atto V7.0.10 | 1.911684 | 0.766762 | 51.62 | 20.70 |
| area V4.8.58 | **3.844483** | **1.489342** | **103.80** | **40.21** |

All four builds ran the same CoreMark Zmmul `-O3` and 100-iteration Dhrystone binaries in short RTL simulations. The [published fazy build](https://github.com/stonechs/VexRiscv/releases/tag/fazy-v5.0.33) packs its two DSP macros into one physical block. The local V5.0.35 build uses 310 LUTs, 55 FFs, and 11 ALUs with the same DSP configuration and scores.

### atto

Atto V7.0.10 targets FPGAs with limited registers or DSP resources. Its CPU uses 34 FFs and one MULTALU36X18. While EX is valid, `serialStall` holds decode until the MEM cycle. CoreMark took 523,099 cycles and 100 Dhrystone iterations took 74,228 cycles. This version is available on the local `atto` branch and has not yet been published to GitHub.

## FPGA resources

| Version | LUT | FF | ALU | BSRAM | DSP cores | Board Fmax (MHz) |
|---|---:|---:|---:|---:|---:|---:|
| V6.0.22 | 248 | 66 | 32 | 2 | 0 | 27.676 |
| **V6.0.23** | **252** | **66** | **32** | 2 | **0** | **27.300** |

Gowin reports resource counts for `system_cpu` after synthesis and Fmax for the full design after routing on the GW1NSR-LV4CQN48PC6/I5. Compared with [V6.0.22](docs/asic_reports/asic_v6.0.22.md), the CPU uses 4 more LUTs. The board design meets the 27 MHz constraint with 0.407 ns of setup slack and 0.708 ns of hold slack.

## Benchmarks

| Benchmark | Cycles | Instructions retired | Per MHz | 27 MHz | Board Fmax (27.300 MHz) |
|---|---:|---:|---:|---:|---:|
| CoreMark (Zmmul `-O3`) | 972,637 | 250,881 | 1.028133 | **27.76** | 28.07 |
| Dhrystone (100 iterations, DMIPS) | 81,629 | 36,213 | 0.697242 | **18.83** | 19.03 |

Both versions took the same number of cycles in RTL simulation. The single CoreMark iteration was too short for an official score. The 27 MHz and Fmax columns are projections from simulation. This version has not been tested on a board.

## ASIC gate equivalents

| Cell library | Register file (RF) | V6.0.22 CPU | V6.0.23 CPU |
|---|---|---:|---:|
| [Nangate45](docs/asic_nangate45.md) | Excluded | 1,908 | **1,885** |
| Nangate45 | Standard cells | 15,563 | **15,486** |
| [SAED32 RVT SS](docs/asic_saed32.md) | Excluded | 1,796 | **1,785** |
| SAED32 RVT SS | Standard cells | 11,679 | **12,229** |

Yosys and ABC mapping results are rounded to whole gate equivalents (GE). One GE corresponds to NAND2_X1 in Nangate45 and NAND2X0_RVT in SAED32. The first row for each library excludes the 32 × 32-bit register file and its synchronous read ports. The second maps them to standard cells.

## Default configuration

- RV32I + Zmmul supports MUL, MULH, MULHSU, and MULHU. Division and remainder instructions are unsupported.
- Without external stalls, an N-bit shift takes N+1 EX cycles. MUL takes 8, 16, or 32 EX cycles depending on the unsigned value of rs1. High-half multiplies take 33 EX cycles. Each instruction then spends one cycle in MEM.
- Branches, jumps, and AUIPC preserve the PC at issue and require one fetch refill cycle for the next instruction.
- The Tang Nano 4K configuration disables IRQs and uses a 13-bit PC, 8 KiB of instruction RAM, 4 KiB of data RAM, a 32-bit timer, and JTAG loading and status readback.

V6.0.23 restores the [V6.0.21 datapath](docs/asic_reports/asic_v6.0.21.md). Nonzero register shifts again load N−1 after the first cycle, and the multiplier indexes the upper 16 bits of rs1 directly. The [V6.0.22 guide](doc/asic_v6.0.22_mul_shift.en.md) describes the same instruction latencies with different internal counter values.

## Build and test

Follow the [environment setup](docs/environment.md). Use `-SkipArea` to build and verify the FPGA design first, then map the same RTL to both libraries. Omitting this flag runs Nangate45 mapping automatically after a successful Gowin build.

```powershell
./script/asic/build.ps1 -SkipArea
./script/asic/firmware.ps1 -CoreMarkO3
$env:MAKEFLAGS='VM_PARALLEL_BUILDS=0'
python -B script/asic/benchmark.py build/asic_v6023_soc --coremark-o3
./script/asic/test_shift.ps1
python -B script/asic/nangate45.py build/asic_v6023_soc
python -B script/asic/nangate45.py build/asic_v6023_soc --tech saed32
```

The build writes to `build/asic_v6023_soc` and stops if the place-and-route directory already exists. Script parameters can override the local Java 17, sbt, and Gowin paths. See the [low-disk-space instructions](docs/known_failures.md) if Verilator runs out of space when compiling precompiled headers.

Benchmark results go to `bench/o3_results.json` inside the build directory. The default build passed synthesis, place and route, bitstream generation, RTL benchmarks, targeted simulations, and post-route functional checks.

## Source code

[AsicNano V6.0.23 source tree](https://github.com/stonechs/TinyVexRiscv/tree/fa263552ae028c04a56aba81cb80d0363b4fcc52) · [CPU and SoC Scala sources](src/fazy/scala) · [Tang Nano 4K RTL and constraints](src/board/tangnano4k/rtl) · [JTAG loader](src/board/tangnano4k/rtl/jtag_user1_word_loader_sync_ip.v) · [Build and test scripts](script/asic)

AsicNano started from [Fazy commit `9cd70778`](https://github.com/stonechs/TinyVexRiscv/tree/9cd70778f41a51c5c6152403b3ac0a008d731ea3), shortly after [Fazy V5.0.29](https://github.com/stonechs/TinyVexRiscv/releases/tag/fazy-v5.0.29). The [V6.0.0 baseline](docs/asic_baseline.md) compares the two designs.

## Upstream and acknowledgments

The build uses a [local snapshot](src/upstream/vexriscv) of [SpinalHDL/VexRiscv at `baf7dc82`](https://github.com/SpinalHDL/VexRiscv/tree/baf7dc82f855eddaf5b0a20a6802c526f127e38a). The AsicNano SoC adapts the [Murax reference design](https://github.com/SpinalHDL/VexRiscv/blob/baf7dc82f855eddaf5b0a20a6802c526f127e38a/src/main/scala/vexriscv/demo/Murax.scala) from that revision.

We thank the SpinalHDL and VexRiscv contributors for the hardware description language, CPU framework and Murax example.

[VexRiscv MIT license](src/upstream/vexriscv/LICENSE)
