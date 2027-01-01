# AsicNano V6.1.8

![AsicNano V6.0.41 CPU. ASIC estimates are 1,635 GE for Nangate45, 1,504 GE for SAED32 and 1,699 GE for SKY130 HD. The CPU uses 303 LUT4s, 49 FFs, 32 ALUs and 0 DSP cores. Short RTL simulations yield 1.427352 CoreMark/MHz and 0.770937 DMIPS/MHz.](docs/asic_reports/asic_v6.0.41_resources.svg)

*V6.0.41 default CPU with compression and interrupts disabled. Gate counts exclude the register file.*

![AsicNano V6.1.8 RV32C CPU. ASIC estimates are 1,825 GE for Nangate45, 1,644 GE for SAED32 and 1,882 GE for SKY130 HD. The CPU uses 400 LUT4s, 50 FFs, 32 ALUs and 0 DSP cores. Short RTL simulations yield 1.427352 CoreMark/MHz and 0.770937 DMIPS/MHz.](docs/asic_reports/asic_v6.1.8_rvc_resources.svg)

*V6.1.8 CPU with RV32C enabled and interrupts disabled. Gowin implements S36 for FPGA. ASIC mapping uses Yosys and ABC on C2 and excludes the register file from gate counts.*

### Standalone CPU comparison

![Seven configurations of AsicNano, VexRiscv Micro, SERV and QERV. AsicNano RVI has the lowest SKY130 HD logic count at 1,715 GE and the fewest FFs at 49. Both AsicNano configurations lead at 1.427352 CoreMark/MHz.](docs/asic_reports/asic_v6.1.8_cpu_comparison.svg)

Red marks the best result for each metric, including ties. These standalone builds use the same synthesis flow and exclude the register file from GE. The banners above show the optimized SoC builds, so the CPU counts differ. Scores come from short RTL simulations. [Full results and test setup (Chinese)](docs/AsicNano_cpu_comparison.md)

[Intermediate Verilog](dist/V6.1.8/AsicNano-V6.1.8-RVC-F2-Verilog.zip) · [Gowin project and bitstream](dist/V6.1.8/AsicNano-V6.1.8-RVC-F2-Gowin.zip) · [SHA-256](dist/V6.1.8/SHA256SUMS.txt) · [Validation report](docs/asic_reports/asic_v6.1.8.md)

## Gowin RVC build

RV32C remains opt-in. Run `./script/asic/build.ps1 -CompressedEnable` for the PC13 S36 build with interrupts disabled. The pure decoder uses **141 LUTs**, or **159 LUTs** including phase-dependent logic. The CPU / SoC use **400 / 630 LUTs** and 257 / 401 CLS. Output goes to `build/asic_v618_rvc_f2_soc`. IRQ and uncompressed builds retain their own flows.

The build proves F2-E against D2, then checks S36 at CPU register and memory inputs before and after routing. The proof retains C.NOP and excludes 362 HINTs, 0x0000 and C.EBREAK relative to V6.1.6. The E reference showed internal differences for 63 C.LUI x0 HINTs, 0x0000 and C.EBREAK. DIV remains unsupported. Use `-RvcLegacyD6` or `-RvcLegacyE` only to reproduce earlier designs. The latter selects the older layout flow.

**ASIC area** uses the hierarchical C2 RTL with library full adders and SAT-based mapping. The SAED32 result is **1644 GE for the CPU and 3113 GE for the SoC** with the register file accounted for separately. See the [three-library comparison](docs/asic_reports/asic_v6.1.5.md).

```powershell
python -B script/asic/nangate45.py build/asic_v618_rvc_f2_soc --tech saed32
```

Routine builds use the default SAED32 profile for area and pre-layout timing estimates. Use `-EPost` on request or `-Release` for a release to run both profiles. Results go to `saed32/` and `saed32/E_post/`. See [comparison and assumptions](docs/asic_reports/asic_v6.1.8_timing.md) for the limits of the fixed-slew model.

**The RV32C build passes static timing at 23.75 MHz.** The build generates SAT-checked setup exceptions and retains a separate exception for the next fetch. Gowin reports 23.757 MHz. RF address slack is just +0.002 ns. Only 23.75 MHz has been verified for this release. The board PLL remains at 27 MHz. See the [timing report](docs/asic_reports/asic_v6.1.8.md).

## V6.0.41 reference configuration

[Download the previous V6.0.34 project, bitstream, benchmark firmware and quick guides](https://github.com/stonechs/TinyVexRiscv/releases/tag/asic-v6.0.34)

[中文](README.zh.md) · **English** · [Verification report](docs/asic_reports/asic_v6.0.41.md) · [ISA tests and waivers](#isa-tests-and-waivers) · [V6.0.19 through V6.0.22](docs/asic_reports/asic_v6.0.19_to_v6.0.22.md) · [Initial baseline](docs/asic_baseline.md)

**V6.0.23 Processor and SoC Design Guide** · [English PDF](docs/AsicNano_cpu_design_v6023.en.pdf) · [中文版 PDF](docs/AsicNano_cpu_design_v6023.pdf) · [Design and optimization notes (Chinese)](docs/AsicNano_design_and_optimization.md)

AsicNano is an RV32I + Zmmul CPU optimized for **ASIC area**. Its three-stage pipeline issues one ordinary instruction every two cycles. Multiplication and shifts share the 32-bit integer adder/subtractor and writeback register. **The FPGA implementation uses zero DSP cores.**

V6.0.41 keeps interrupts off by default at **186 CPU CLS and 49 FFs**. Enabling the external interrupt uses 64 CPU FFs, down 14 from the V6.0.40 IRQ build.

**[The default build passes STA at 25.62 MHz](docs/asic_reports/asic_v6.0.41.md)**. The IRQ build passes at 21.75 MHz. The board PLL remains at 27 MHz. Neither configuration has passed 27 MHz timing. [Board benchmarks and an internal IRQ loopback test passed](docs/asic_reports/asic_v6.0.41_board.md).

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

The resource columns cover the CPU on Tang Nano 4K. **LUT4** counts each Gowin LUT1 through LUT4 instance as one unit. Fmax comes from whole-design post-route timing analysis. AsicNano uses phased constraints at 25.62 MHz. The other branches use 27 MHz constraints.

| Branch and version | LUT4 | FF | ALU | DSP primitives | Fmax (MHz) |
|---|---:|---:|---:|---|---:|
| [AsicNano V6.0.41](docs/asic_reports/asic_v6.0.41.md) | **303** | 49 | 32 | **0** | 26.382 |
| [area V4.8.62](https://github.com/stonechs/TinyVexRiscv/blob/a9f053bfec1358d1090ccff6c5ce7ef3291714a5/docs/v4_reports/official_v4862.md) | 487 | 102 | **11** | 2 × MULTALU36X18 | 27.007 |
| [fazy V5.0.36](https://github.com/stonechs/TinyVexRiscv/blob/e92c2c2ff7bcdacc9d0dd148abf2097d9d44143c/docs/fazy_reports/fazy_v5.0.36.md) | 310 | 55 | **11** | 2 × MULTALU36X18 | 29.431 |
| [atto V7.1.7](https://github.com/stonechs/TinyVexRiscv/blob/7c49fd9cc8b656450e9dee4b9544a1513b080e63/EXPERIMENT.md) | 339 | **15** | **11** | 2 × MULTALU36X18 | **33.452** |

Area, Fazy and Atto each use two `MULTALU36X18` primitives in one physical DSP block. **AsicNano uses no DSP cores** and saves 36 LUT4s compared with Atto V7.1.7, at the cost of 34 more FFs.

### Scores per MHz and at 27 MHz

The scores come from RTL simulations of one CoreMark iteration (Zmmul `-O3`) and 100 Dhrystone iterations. The 27 MHz columns project all four cores to the same frequency. AsicNano passed timing at 25.62 MHz and the other three passed at 27 MHz.

| Branch and version | CoreMark/MHz | DMIPS/MHz | CoreMark @ 27 MHz | DMIPS @ 27 MHz |
|---|---:|---:|---:|---:|
| AsicNano V6.0.41 | 1.427352 | 0.770937 | 38.54 | 20.82 |
| area V4.8.62 | **3.844483** | **1.489342** | **103.80** | **40.21** |
| fazy V5.0.36 | 2.898064 | 1.190296 | 78.25 | 32.14 |
| atto V7.1.7 | 1.992973 | 0.785828 | 53.81 | 21.22 |

For back-to-back instructions such as `ADD x3, x1, x2` followed by `SUB x4, x3, x5`, area forwards the sum directly to the subtraction. Fazy waits for writeback. In these builds, area uses 177 more LUT4s and 47 more FFs than fazy and delivers 32.7% higher CoreMark/MHz.

### Recent changes by branch

- **Area V4.8.62** revised the carry chain in the shared PC adder. Whole-design Fmax rose from 25.608 to 27.007 MHz, with only 0.010 ns of setup slack at 27 MHz.
- **Fazy V5.0.36** keeps the default IRQ-disabled RTL unchanged from V5.0.35. The IRQ build now also shares one physical DSP block across integer addition, subtraction, multiplication and shifts. Compared with the V5.0.35 IRQ build, CPU usage fell from 43 to 11 ALUs and from 80 to 69 FFs, while LUT4s rose from 316 to 333. Whole-design Fmax for the IRQ build is 29.365 MHz.
- **Atto V7.1.7** reuses the PC base and reorders the DSP preload fields. Compared with V7.1.6, the CPU uses one fewer LUT4 and two fewer dedicated multiplexers, with the same 15 logic FFs. Fmax rose from 30.568 to 33.452 MHz. Benchmark cycle counts stayed the same.

## FPGA resources

### RV32C enabled

Each resource column shows **CPU / SoC** with interrupts disabled. All nine builds use 2 / 8 BSRAM blocks and **0 / 0 DSP cores**. CPU CLS includes locations shared with peripherals. MUX counts dedicated multiplexers. Fmax comes from Gowin post-route timing analysis of the full SoC. V6.1.6 through V6.1.8 use a 23.75 MHz constraint. Earlier rows use 16 MHz.

| Version | CLS | LUT4 | FF | ALU | MUX | LUT4+ALU+MUX | Fmax (MHz) |
|---|---:|---:|---:|---:|---:|---:|---:|
| **[V6.1.8 S36](docs/asic_reports/asic_v6.1.8.md)** | **257 / 401** | **400 / 630** | **50 / 178** | **32 / 67** | **99 / 123** | **531 / 820** | **23.757** |
| [V6.1.7 F2-E](docs/asic_reports/asic_v6.1.7.md) | 263 / 410 | 414 / 644 | 50 / 178 | 32 / 67 | 99 / 123 | 545 / 834 | 23.883 |
| [V6.1.6 F2](docs/asic_reports/asic_v6.1.6.md) | 268 / 414 | 429 / 659 | 50 / 178 | 32 / 67 | 99 / 123 | 560 / 849 | 24.571 |
| [V6.1.5 F2](docs/asic_reports/asic_v6.1.5.md) | 268 / 414 | 429 / 659 | 50 / 178 | 32 / 67 | 99 / 123 | 560 / 849 | 20.136 |
| [V6.1.4 D6](docs/asic_reports/asic_v6.1.4.md) | 275 / 425 | 441 / 671 | 50 / 178 | 32 / 67 | 99 / 123 | 572 / 861 | 18.420 |
| [V6.1.3 D6](docs/asic_reports/asic_v6.1.3.md) | 275 / 425 | 441 / 671 | 50 / 178 | 32 / 67 | 99 / 123 | 572 / 861 | 18.420 |
| [V6.1.2 E](docs/asic_reports/asic_v6.1.2_rvc_e.md) | 276 / 427 | 476 / 715 | 50 / 178 | 32 / 67 | 99 / 123 | 607 / 905 | 17.239 |
| [V6.1.1 D](docs/asic_reports/asic_v6.1.1_rvc_d.md) | 302 / 449 | 476 / 715 | 50 / 178 | 32 / 67 | 99 / 123 | 607 / 905 | 16.495 |
| [V6.1.0](docs/asic_reports/asic_v6.1.0_rvc.md) | 320 / 460 | 507 / 742 | 50 / 178 | 32 / 67 | 99 / 123 | 638 / 932 | 16.509 |

V6.1.5 F2 saves 12 LUT4s in both the CPU and the SoC compared with V6.1.4 D6. CPU and SoC occupancy fell by 7 and 11 CLS, respectively. SoC Fmax rose from 18.420 to **20.136 MHz**, below the board PLL frequency of 27 MHz.

### RV32C disabled (default)

Each CPU uses two BSRAM blocks and **zero DSP cores**. MUX counts dedicated multiplexers in the routed netlist. The sum counts logic primitives. CPU CLS estimates occupied locations, including shared ones. Fmax covers the full design.

| Version | CPU CLS | LUT4 | FF | ALU | MUX | LUT4+ALU+MUX | Fmax (MHz) |
|---|---:|---:|---:|---:|---:|---:|---:|
| **[V6.0.41](docs/asic_reports/asic_v6.0.41.md)** | **186** | **303** | **49** | **32** | **98** | **433** | **26.382** |
| [V6.0.40](docs/asic_reports/asic_v6.0.40.md) | 186 | 303 | 49 | 32 | 98 | 433 | 26.382 |
| [V6.0.39](docs/asic_reports/asic_v6.0.39.md) | 186 | 303 | 49 | 32 | 98 | 433 | 26.038 |
| [V6.0.38](docs/asic_reports/asic_v6.0.38.md) | 186 | 303 | 49 | 32 | 98 | 433 | 25.917 |
| [V6.0.37](docs/asic_reports/asic_v6.0.37.md) | 204 | 303 | 49 | 32 | 98 | 433 | 25.747 |
| [V6.0.36](docs/asic_reports/asic_v6.0.36.md) | 204 | 308 | 50 | 32 | 98 | 438 | 25.507 |
| [V6.0.35](docs/asic_reports/asic_v6.0.35.md) | 200 | 298 | 50 | 32 | 98 | 428 | 25.012 |
| [V6.0.34](docs/asic_reports/asic_v6.0.34.md) | 181 | 294 | 52 | 32 | 98 | 424 | 27.635 |
| [V6.0.33](docs/asic_reports/asic_v6.0.33.md) | 188 | 294 | 52 | 32 | 98 | 424 | 26.354 |
| [V6.0.32](docs/asic_reports/asic_v6.0.32.md) | 196 | 294 | 52 | 32 | 98 | 424 | 27.440 |
| [V6.0.31](docs/asic_reports/asic_v6.0.31.md) | 201 | 292 | 52 | 32 | 98 | 422 | 19.391 |
| [V6.0.30](docs/asic_reports/asic_v6.0.30.md) | 188 | 281 | 52 | 32 | 98 | 411 | 25.458 |
| [V6.0.29](docs/asic_reports/asic_v6.0.29.md) | 189 | 281 | 52 | 32 | 98 | 411 | 25.451 |
| [V6.0.28](docs/asic_reports/asic_v6.0.28.md) | 195 | 277 | 52 | 32 | 106 | 415 | 25.028 |
| [V6.0.27](docs/asic_reports/asic_v6.0.27.md) | 197 | 276 | 55 | 32 | 106 | 414 | 25.987 |
| [V6.0.26](docs/asic_reports/asic_v6.0.26.md) | 199 | 275 | 55 | 32 | 106 | 413 | 25.286 |
| [V6.0.25](docs/asic_reports/asic_v6.0.25.md) | 211 | 270 | 55 | 32 | 137 | 439 | 25.028 |
| [V6.0.24](docs/asic_reports/asic_v6.0.24.md) | 211 | 270 | 55 | 32 | 137 | 439 | 25.028 |
| [V6.0.23](docs/asic_reports/asic_v6.0.23.md) | 264 | 252 | 66 | 32 | 239 | 523 | 27.300 |

V6.0.23 used 27 MHz constraints. The [V6.0.24 report](docs/asic_reports/asic_v6.0.24.md) includes the V6.0.23 CLS and MUX audit. V6.0.24 through V6.0.38 used [25 MHz phased constraints](script/asic/iram_yrx_25.sdc). The default builds from V6.0.39 through V6.0.41 use [netlist-derived constraints](script/asic/state6_timing.py) at 25.62 MHz.

The CPU occupies 168 exclusive CLS locations and shares 18 with peripherals. Whole-design usage remains at 328 CLS. The [placement script](script/asic/compact_state6.py) uses a reference placement to fix 749 logic instances and checks the netlist, locations and timing constraints.

## ASIC gate equivalents

Each cell gives **CPU / SoC** in whole gate equivalents (GE). V6.1.x enables RV32C and V6.0.x disables it. Interrupts are off throughout. The main table excludes the 32 × 32-bit register file (RF) and its synchronous read ports. Both tables exclude six SP memory macros, JTAG and the PLL.

| Version | [SAED32 RVT SS](docs/asic_saed32.md) | [Nangate45](docs/asic_nangate45.md) | [SKY130 HD](docs/asic_sky130.md) |
|---|---:|---:|---:|
| **[V6.1.8](docs/asic_reports/asic_v6.1.8.md)** | **1,644 / 3,113** | **1,825 / 3,443** | **1,882 / 3,519** |
| [V6.1.7](docs/asic_reports/asic_v6.1.7.md) | 1,644 / 3,113 | 1,825 / 3,443 | 1,882 / 3,519 |
| [V6.1.6](docs/asic_reports/asic_v6.1.6.md) | 1,644 / 3,113 | 1,825 / 3,443 | 1,882 / 3,519 |
| [V6.1.5](docs/asic_reports/asic_v6.1.5.md) | 1,644 / 3,113 | 1,825 / 3,443 | 1,882 / 3,519 |
| [V6.1.4](docs/asic_reports/asic_v6.1.4.md) | 1,943 / 3,509 | 2,074 / 3,732 | 2,098 / 3,691 |
| [V6.1.3](docs/asic_reports/asic_v6.1.3.md) | 1,868 / 3,399 | 1,988 / 3,662 | 2,077 / 3,723 |
| [V6.1.2](docs/asic_reports/asic_v6.1.2_rvc_e.md) | 1,854 / 3,384 | 2,007 / 3,682 | 2,065 / 3,712 |
| [V6.1.1](docs/asic_reports/asic_v6.1.1_rvc_d.md) | 1,854 / 3,384 | 2,007 / 3,682 | 2,065 / 3,712 |
| [V6.1.0](docs/asic_reports/asic_v6.1.0_rvc.md) | 1,878 / 3,408 | 2,004 / 3,678 | 2,107 / 3,753 |
| [V6.0.41](docs/asic_reports/asic_v6.0.41.md) / [V6.0.40](docs/asic_reports/asic_v6.0.40.md) (RV32C off) | 1,504 / 2,945 | 1,635 / 3,236 | 1,699 / 3,267 |

From V6.1.0 to V6.1.8, the SAED32 CPU fell from 1,878 to **1,644 GE** (down 12.46%) and the SoC from 3,408 to **3,113 GE**. The V6.1.8 CPU uses 140 GE more than V6.0.41 with RV32C disabled.

The synthesis flow also affects these comparisons. V6.1.3 uses the original C2 RTL results at release. V6.1.4 used the D6 netlist. V6.1.5 switched to hierarchical C2 RTL, library full adders and SAT optimization. See the [three-library comparison](docs/asic_reports/asic_v6.1.5.md). V6.1.6 and V6.1.7 reuse the V6.1.5 measurements because the C2 RTL is byte-for-byte identical. V6.1.8 uses the same C2 RTL and was mapped again for all three libraries.

<details>
<summary>Including the register file mapped to standard cells (CPU / SoC, GE)</summary>

| Version | [SAED32 RVT SS](docs/asic_saed32.md) | [Nangate45](docs/asic_nangate45.md) | [SKY130 HD](docs/asic_sky130.md) |
|---|---:|---:|---:|
| **[V6.1.8](docs/asic_reports/asic_v6.1.8.md)** | **11,430 / 12,900** | **15,209 / 16,827** | **15,824 / 17,460** |
| [V6.1.7](docs/asic_reports/asic_v6.1.7.md) | 11,430 / 12,900 | 15,209 / 16,827 | 15,824 / 17,460 |
| [V6.1.6](docs/asic_reports/asic_v6.1.6.md) | 11,430 / 12,900 | 15,209 / 16,827 | 15,824 / 17,460 |
| [V6.1.5](docs/asic_reports/asic_v6.1.5.md) | 11,430 / 12,900 | 15,209 / 16,827 | 15,824 / 17,460 |
| [V6.1.4](docs/asic_reports/asic_v6.1.4.md) | 11,869 / 13,434 | 15,453 / 17,111 | 16,095 / 17,688 |
| [V6.1.3](docs/asic_reports/asic_v6.1.3.md) | 11,654 / 13,185 | 15,449 / 17,123 | 16,086 / 17,732 |
| [V6.1.2](docs/asic_reports/asic_v6.1.2_rvc_e.md) | 11,756 / 13,287 | 15,455 / 17,130 | 16,059 / 17,705 |
| [V6.1.1](docs/asic_reports/asic_v6.1.1_rvc_d.md) | 11,756 / 13,287 | 15,455 / 17,130 | 16,059 / 17,705 |
| [V6.1.0](docs/asic_reports/asic_v6.1.0_rvc.md) | 11,814 / 13,344 | 15,454 / 17,129 | 16,114 / 17,761 |
| [V6.0.41](docs/asic_reports/asic_v6.0.41.md) / [V6.0.40](docs/asic_reports/asic_v6.0.40.md) (RV32C off) | 11,229 / 12,676 | 15,300 / 16,902 | 15,563 / 17,134 |

</details>

After Yosys and ABC mapping, one GE corresponds to `NAND2X0_RVT` in SAED32, `NAND2_X1` in Nangate45 and `sky130_fd_sc_hd__nand2_1` in SKY130 HD. GE ratios across libraries do not predict die area ratios.

## Benchmarks

| Benchmark | Cycles | Instructions retired | Per MHz | 25.62 MHz | Fmax (26.382 MHz) |
|---|---:|---:|---:|---:|---:|
| CoreMark (Zmmul `-O3`) | 700,598 | 250,881 | 1.427352 | 36.57 | 37.66 |
| Dhrystone (100 iterations, DMIPS) | 73,826 | 36,213 | 0.770937 | 19.75 | 20.34 |

One CoreMark iteration is too short for an official score. Both totals are projections from RTL simulation. Timing passed at 25.62 MHz. Gowin reports an Fmax of 26.382 MHz.

## Earlier ASIC timing estimate (`e55e3af8`)

For this earlier falling-edge fetch design, OpenSTA estimates **151.47 MHz for the CPU alone** and **123.42 MHz for the full SoC** from synchronous setup timing.

These are pre-layout estimates using Nangate45 (TT, 1.10 V, 25 °C), a standard-cell register file and an assumed 0.50 ns SRAM read delay. High-fanout nets exceed library limits, and the SoC has nine reset removal violations. Neither frequency has been verified on silicon or through timing signoff.

## Default configuration

- RV32I + Zmmul supports MUL, MULH, MULHSU, and MULHU. Division and remainder instructions are unsupported.
- Without external stalls, an N-bit shift takes 1 + min(N, 32 − N) EX cycles. MUL takes 8, 16, or 32 EX cycles depending on the unsigned value of rs1. High-half multiplies take 33 EX cycles. Each instruction then spends one cycle in MEM.
- Direct redirects use the shared adder in the PC slot. JALR uses the original rs1 value and its immediate.
- The Tang Nano 4K configuration disables IRQs and uses a 13-bit PC, 8 KiB of instruction RAM, 4 KiB of data RAM, a 32-bit timer, and JTAG loading and status readback.

The default board build requires MEM to complete in one cycle. Load data must be valid before falling-edge writeback. The instruction port must accept a redirect on that same edge because the CPU does not retry it. For standalone integration, register `iBus.cmd.valid && iBus.cmd.ready` on the falling edge and return it on `iBus.rsp.valid`. Use `-Ff50 acb` for delayed loads or redirect retries.

## ISA tests and waivers

### V6.1.5 compressed build

C2 RTL and the routed F2 SoC matched on **237 firmware images** including status, test ID and cycle count. Both passed 235 images and reproduced the two existing PC13 failures listed below. The new Zca checks ran 3,127 cases at each halfword position. All 27 bounded C2 instruction checks passed. This was a simulation and formal regression. [Coverage and limits](docs/asic_reports/asic_v6.1.5_isa.md) · [Per-image results](docs/asic_reports/asic_v6.1.5_isa.csv) · [Formal results](docs/asic_reports/asic_v6.1.5_formal.csv)

### V6.0.41 uncompressed build

The default V6.0.41 build (PC13, IRQs off) ran 111 firmware images in full-SoC RTL simulation and on the Tang Nano 4K. Image hashes, status words and test IDs matched for all 111 images. The project recorded **109 passes and 2 waivers** on each target. The 15 CPU formal checks are counted separately.

| Test suite | Scope | Result |
|---|---|---|
| riscv-tests | 43 RV32UI cases and the four Zmmul instructions | 45 passed and 2 waived on each target, including 4/4 multiplies passed |
| riscv-arch-test | 8,396 ACT4 vectors extracted from 25 instructions and checked against a local reference model | 48/48 images passed on each target |
| riscv-dv | PyGen opcode selection with 16 seeds, 23 instructions and 4,096 operations | 16/16 images passed on each target |
| riscv-formal | CPU writeback from EX to MEM checked with upstream instruction models and Yosys SAT | 15/15 instructions passed |

**Both waivers retain the original failures.** They apply only to this PC13 configuration.

- `rv32ui-ma_data` requires misaligned memory accesses. Firmware must align halfwords to 2 bytes and words to 4 bytes. Misaligned accesses can silently read or write incorrect data without raising an exception.
- `rv32ui-fence_i` executes code just written to data RAM. This build has separate instruction and data RAM, cannot execute from data RAM and does not claim Zifencei support. The ordinary `fence` test passed.

This run did not cover the full ACT4/Sail, UVM or whole-core RVFI flows and does not establish RISC-V certification. [Report and reproduction steps (Chinese)](docs/asic_reports/asic_v6.0.41_isa.md) · [Raw firmware results](docs/asic_reports/asic_v6.0.41_isa.csv) · [Formal results](docs/asic_reports/asic_v6.0.41_formal.csv)

## Optional external interrupt

`-InterruptEnable` is a build-time switch. Omit it to disable IRQs. With the default 13-bit PC, `./script/asic/build.ps1 -InterruptEnable -SkipArea` writes `build/asic_v6041_irq_soc` using the six-bit pipeline state, a single EPC and a synchronizer shared with GPIO. Add `-IrqStage base` for the legacy comparison.

The active-high `irq_pin` requires firmware with an entry at `0x20` and a handler that returns with `MRET`. The default blink image has no handler. There is no software enable bit or event latch. Hold the input high until the CPU responds and deassert it before return.

## Build and test

Follow the [environment setup](docs/environment.md). Use `-SkipArea` to build and verify the FPGA design first, then map the same RTL to all three libraries. Omitting this flag runs Nangate45 mapping automatically after a successful Gowin build.

```powershell
./script/asic/build.ps1 -SkipArea
./script/asic/firmware.ps1 -CoreMarkO3
$env:MAKEFLAGS='VM_PARALLEL_BUILDS=0'
python -B script/asic/benchmark.py build/asic_v6041_soc --coremark-o3
./script/asic/test_shift.ps1 -Design build/asic_v6041_soc
./script/asic/test_pc_width.ps1 -PcWidth 13 -Design build/asic_v6041_soc
python -B tests/asic/feedback_guard.py
python -B script/asic/state6_timing.py check build/asic_v6041_soc --mhz 25.62
python -B tests/asic/state6_timing_test.py build/asic_v6041_soc
python -B script/asic/nangate45.py build/asic_v6041_soc
python -B script/asic/nangate45.py build/asic_v6041_soc --tech saed32
python -B script/asic/nangate45.py build/asic_v6041_soc --tech sky130
```

The default build first generates a 25 MHz reference placement in `build/asic_v6041_soc_guide` and then derives the 25.62 MHz constraints and writes the compact design to `build/asic_v6041_soc`. Use fresh output directories. To build only the reference layout, pass `-Ff50 state6`. Script parameters can override the local Java 17, sbt, and Gowin paths. See the [low-disk-space instructions](docs/known_failures.md) if Verilator runs out of space when compiling precompiled headers.

Benchmark results go to `bench/o3_results.json`. The default PC13 build with IRQs disabled uses `state6` and 49 CPU FFs. The `-Compact25` and `-Reuse25` switches retain the V6.0.36 configuration with 50 FFs. Use tag `asic-v6.0.35` to reproduce the APB design. See the [reproduction steps](docs/asic_reports/asic_v6.0.41.md#验证与复现).

## Experimental Yosys FPGA output

Thanks to [@tansiret](https://github.com/tansiret) for the OSS CAD Suite workflow and dedicated TAP wiring in [PR #1](https://github.com/stonechs/TinyVexRiscv/pull/1). AsicNano adapts that work to PC13 with interrupts disabled. Both paths sample PLL lock on the system clock. Gowin remains the default.

```powershell
./script/asic/build.ps1 -OssCad
./script/asic/build.ps1 -OssCad -CompressedEnable
```

These commands generate `synth.json` and `gate.v` under `build/asic_v618_oss_synth/fpga` and `build/asic_v618_oss_rvc_synth/fpga` respectively. Set `OSS_CAD_SUITE` to your suite directory if needed. The RVC flow uses hierarchical C2 RTL. It does not require Gowin or a mapped RVC netlist.

Adding `-OssRoute` runs nextpnr and checks 27 MHz before packing. **Both configurations currently fail timing.** The command returns an error and withholds the bitstream. The downloads above use Gowin. See the [verification report](docs/asic_reports/asic_v6.1.4.md) for test coverage and limitations.

## Source code

[AsicNano V6.0.41 hardware sources](src) · [CPU and SoC Scala sources](src/fazy/scala) · [Tang Nano 4K RTL and constraints](src/board/tangnano4k/rtl) · [JTAG loader](src/board/tangnano4k/rtl/jtag_user1_word_loader_sync_ip.v) · [Build and test scripts](script/asic)

AsicNano started from [Fazy commit `9cd70778`](https://github.com/stonechs/TinyVexRiscv/tree/9cd70778f41a51c5c6152403b3ac0a008d731ea3), shortly after [Fazy V5.0.29](https://github.com/stonechs/TinyVexRiscv/releases/tag/fazy-v5.0.29). The [V6.0.0 baseline](docs/asic_baseline.md) compares the two designs.

## Upstream and acknowledgments

The build uses a [local snapshot](src/upstream/vexriscv) of [SpinalHDL/VexRiscv at `baf7dc82`](https://github.com/SpinalHDL/VexRiscv/tree/baf7dc82f855eddaf5b0a20a6802c526f127e38a). The AsicNano SoC adapts the [Murax reference design](https://github.com/SpinalHDL/VexRiscv/blob/baf7dc82f855eddaf5b0a20a6802c526f127e38a/src/main/scala/vexriscv/demo/Murax.scala) from that revision.

We thank the SpinalHDL and VexRiscv contributors for the hardware description language, CPU framework and Murax example.

[VexRiscv MIT license](src/upstream/vexriscv/LICENSE)
