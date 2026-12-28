# AsicNano V6.0.23

[中文](README.md) · **English** · [Verification report](docs/asic_v6.0.23.md) · [V6.0.19 through V6.0.22](docs/asic_v6.0.19_to_v6.0.22.md) · [Initial baseline](docs/asic_baseline.md)

AsicNano is a compact RV32I + Zmmul processor. The default Tang Nano 4K build uses **no DSP blocks**. Short RTL simulations project **27.76 CoreMark and 18.83 DMIPS** at 27 MHz.

![AsicNano V6.0.23 resources. CPU uses 252 LUTs, 66 FFs, 32 ALUs, 1,885 Nangate45 GE and 1,785 SAED32 GE. The SoC uses 480 LUTs, 193 FFs, 67 ALUs, 3,485 Nangate45 GE and 3,262 SAED32 GE.](docs/asic_v6.0.23_resources.svg)

SoC totals include the CPU. The gate equivalents (GE) above exclude the register file. The [full comparison](#asic-gate-equivalents) also shows totals with the register file mapped to standard cells.

## FPGA resources

| Scope | Version | LUT | FF | ALU | BSRAM | DSP | CLS | Fmax (MHz) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| CPU | V6.0.22 | 248 | 66 | 32 | 2 | 0 | — | — |
| CPU | **V6.0.23** | **252** | **66** | **32** | 2 | 0 | — | — |
| SoC | V6.0.22 | 475 | 193 | 67 | 8 | 0 | 411 | 27.676 |
| SoC | **V6.0.23** | **480** | **193** | **67** | 8 | 0 | 406 | **27.300** |

CPU figures come from the synthesized `system_cpu` hierarchy. SoC figures include the CPU and come from Gowin place and route for the GW1NSR-LV4CQN48PC6/I5, with placement option 2 and routing option 1. Compared with [V6.0.22](docs/asic_v6.0.22.md), the CPU uses 4 more LUTs and the SoC uses 5 more LUTs but saves 5 CLS. At 27 MHz, minimum setup and hold slack are 0.407 ns and 0.708 ns.

## Benchmarks

| Benchmark | Cycles | Instructions retired | Per MHz | 27 MHz | Fmax (27.300 MHz) |
|---|---:|---:|---:|---:|---:|
| CoreMark (Zmmul `-O3`) | 972,637 | 250,881 | 1.028133 | **27.76** | 28.07 |
| Dhrystone (100 iterations, DMIPS) | 81,629 | 36,213 | 0.697242 | **18.83** | 19.03 |

Both versions took the same number of cycles in RTL simulation. The single CoreMark iteration was too short for an official score. The 27 MHz and Fmax columns are projections from simulation. This version has not been tested on a board.

## ASIC gate equivalents

| Cell library | Register file (RF) | V6.0.22 CPU | V6.0.23 CPU | V6.0.22 SoC | V6.0.23 SoC |
|---|---|---:|---:|---:|---:|
| [Nangate45](docs/asic_nangate45.md) | Excluded | 1,908 | **1,885** | 3,508 | **3,485** |
| Nangate45 | Standard cells | 15,563 | **15,486** | 17,170 | **17,093** |
| [SAED32 RVT SS](docs/asic_saed32.md) | Excluded | 1,796 | **1,785** | 3,273 | **3,262** |
| SAED32 RVT SS | Standard cells | 11,679 | **12,229** | 13,135 | **13,685** |

Yosys and ABC mapping results are rounded to whole gate equivalents (GE). One GE corresponds to NAND2_X1 in Nangate45 and NAND2X0_RVT in SAED32. The first row for each library excludes the 32 × 32-bit register file and its synchronous read ports. The second maps them to standard cells. All SoC totals exclude instruction and data memory macros, the PLL, and the JTAG hard macro.

## Default configuration

- RV32I + Zmmul supports MUL, MULH, MULHSU, and MULHU. Division and remainder instructions are unsupported.
- Without external stalls, an N-bit shift takes N+1 EX cycles. MUL takes 8, 16, or 32 EX cycles depending on the unsigned value of rs1. High-half multiplies take 33 EX cycles. Each instruction then spends one cycle in MEM.
- Branches, jumps, and AUIPC preserve the PC at issue and require one fetch refill cycle for the next instruction.
- The Tang Nano 4K configuration disables IRQs and uses a 13-bit PC, 8 KiB of instruction RAM, 4 KiB of data RAM, a 32-bit timer, and JTAG loading and status readback.

V6.0.23 restores the [V6.0.21 datapath](docs/asic_v6.0.21.md). Nonzero register shifts again load N−1 after the first cycle, and the multiplier indexes the upper 16 bits of rs1 directly. The [V6.0.22 guide](doc/asic_v6.0.22_mul_shift.en.md) describes the same instruction latencies with different internal counter values.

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

[CPU and SoC sources](src/fazy/scala) · [Board RTL](src/board/tangnano4k/rtl) · [Earlier Fazy V5.0.29 release](https://github.com/stonechs/VexRiscv/releases/tag/fazy-v5.0.29)
