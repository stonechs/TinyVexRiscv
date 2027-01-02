[中文](README.zh.md) · **English**

# AsicNano V6.1.9

**[Current FPGA builds](docs/project_status.md#clock20) run at 20 MHz.** The Tang Nano 4K PLL derives 20 MHz from the 27 MHz oscillator. RVI, RVC S36 and RVI with interrupts passed timing at 20 MHz. The V6.1.8 charts and downloads below describe the previous release. Its bitstream still uses a nominal 27 MHz system clock.

![AsicNano V6.1.8 RV32I CPU. ASIC estimates are 1,635 GE for Nangate45 and 1,699 GE for SKY130 HD. The CPU uses 303 LUT4s, 49 FFs, 32 ALUs and 0 DSP cores. Short RTL simulations yield 1.427352 CoreMark/MHz and 0.770937 DMIPS/MHz.](docs/asic_reports/asic_v6.1.8_rvi_soc_cpu.svg)

*V6.1.8 defaults to RVI with interrupts disabled. The first two charts show the CPU within the SoC. ASIC gate counts exclude the register file. See the [RVI measurement sources](#v618-rvi) below.*

![AsicNano V6.1.8 RV32C CPU. ASIC estimates are 1,825 GE for Nangate45 and 1,882 GE for SKY130 HD. The CPU uses 400 LUT4s, 50 FFs, 32 ALUs and 0 DSP cores. Short RTL simulations yield 1.427352 CoreMark/MHz and 0.770937 DMIPS/MHz.](docs/asic_reports/asic_v6.1.8_rvc_soc_cpu.svg)

*V6.1.8 with compression enabled and interrupts disabled. The FPGA build uses S36 and the ASIC flow uses C2.*

## V6.1.9 RV32C downloads · IRQ off · 20 MHz

[Download AsicNano V6.1.9 on GitHub](https://github.com/stonechs/TinyVexRiscv/releases/tag/asic-v6.1.9) · [Optimized decoder (.v)](dist/V6.1.9/AsicNano-V6.1.9-RVC-F2-decoder.v) · [Verilog sources](dist/V6.1.9/AsicNano-V6.1.9-RVC-F2-Verilog.zip) · [Gowin project and bitstream](dist/V6.1.9/AsicNano-V6.1.9-RVC-F2-Gowin.zip) · [SHA-256](dist/V6.1.9/SHA256SUMS.txt)

Both ZIPs include the hierarchical RTL before and after don't-care optimization. Compare `RV32C/MuraxJtag_original.v` (Scala output) with `RV32C/MuraxJtag.v` (BDD-STA). Compile one at a time with the supplied register-file image. For the standalone S36 decoder, see `boundary.json` for the 55 output bits. The Gowin project compiles only `F2.v` and `gw_jtag.v`.

## V6.1.9 FPGA timing profiles

**RVC + IRQ passed static timing at 25 MHz.** Detecting `MRET` directly from the two instruction halfwords and adjusting placement raised the reported Fmax from 19.804 to **25.014 MHz**. CPU use fell from 550 to **502 LUTs** and from 362 to **327 CLS**. Setup slack is just **12 ps**.

These optional Gowin profiles use existing V6.1.9 Tang Nano 4K projects with a **20 MHz PLL**. All four passed setup and hold at the listed targets. The board clock stays at 20 MHz. The higher frequencies have not been tested on hardware.

| Profile | LUT | FF | CLS | STA target (MHz) | SoC Fmax (MHz) | Worst slack (ns) |
|---|---:|---:|---:|---:|---:|---:|
| [RVI](docs/asic_reports/asic_v6.1.9_rvi27.md) | 303 / 516 | 49 / 177 | 186 / 328 | 27 | 27.491 | +0.090 |
| [RVI + IRQ](docs/asic_reports/asic_v6.1.9_irq27.md) | 324 / 551 | 64 / 191 | 234 / 371 | 26.3 | 26.907 | +0.010 |
| [RVC S36](docs/asic_reports/asic_v6.1.9_rvc25.md) | 400 / 630 | 50 / 178 | 257 / 401 | 25 | 25.104 | +0.083 |
| [RVC + IRQ](docs/asic_reports/asic_v6.1.9_rvc_irq25.md) | 502 / 748 | 66 / 193 | 327 / 469 | 25 | 25.014 | +0.012 |

Resources are **CPU within the SoC / whole SoC**. All four use 32 / 67 ALUs, 2 / 8 BSRAMs and **0 / 0 DSP cores**. CPU CLS includes shared sites. The [automatic SAT checks](docs/asic_reports/asic_v6.1.9_autosta.md) regenerate timing exceptions for each design.

For RVC + IRQ, run the following on an existing PC13 project with the 20 MHz clock. Choose a new output directory. The command proves the `MRET` change and rebuilds a copy for timing analysis. The original functional test build still fails timing.

```powershell
./script/fpga/build.ps1 -AutoStaSource build/asic_v619_rvc_d_irq_soc `
  -AutoStaOutput build/sta25/asic_v619_rvc_d_irq_soc -AutoStaRvcIrqMHz 25
```

In RTL simulation with IRQ enabled but idle, RVC scored **1.427352 CoreMark/MHz** (`-O3`) and **0.770937 DMIPS/MHz**. A separate interrupt test passed two entries and returns, including a cross-word `MRET`. [Timing, resource counts and tests](docs/asic_reports/asic_v6.1.9_rvc_irq25.md)

### CPU resources and performance

![Seven standalone CPU configurations. AsicNano RVI and RVC use 331 and 424 Gowin LUTs and 1,715 and 2,077 SKY130 HD GE respectively.](docs/asic_reports/asic_v6.1.8_cpu_comparison.svg)

**Standalone CPU synthesis** uses generic bus interfaces. With RV32C enabled, AsicNano V6.1.8 (PC13, IRQ off) uses **424 LUTs, 50 FFs, 32 ALUs and 0 DSPs** on Gowin, adding **93 LUTs and 1 FF** over RVI. On the same interface, S36 cuts the C2 baseline from 528 to 424 LUTs (−19.7%). The 400-LUT figure above counts the CPU inside the SoC, where some bus logic is shared. [Standalone build and equivalence checks](docs/asic_reports/asic_v6.1.8_qcore.md)

Red marks the best values, including ties. The ASIC column uses a common mapping flow with C2 RTL for AsicNano RVC and excludes register files. AsicNano-specific mapping yields **1,654 GE (RVI)** and **1,943 GE (RVC)** on SKY130 HD. AsicNano uses hardware multiplication. The other three cores use software multiplication. All four standalone RVC variants reproduced 1.427352 CoreMark/MHz and 0.770937 DMIPS/MHz in short simulations. [Full comparison and test setup (Chinese)](docs/AsicNano_cpu_comparison.md)

[Intermediate Verilog](dist/V6.1.8/AsicNano-V6.1.8-RVC-F2-Verilog.zip) · [Gowin project and bitstream](dist/V6.1.8/AsicNano-V6.1.8-RVC-F2-Gowin.zip) · [SHA-256](dist/V6.1.8/SHA256SUMS.txt) · [Validation report](docs/asic_reports/asic_v6.1.8.md)

## Gowin RVC build

RV32C remains opt-in. Run `./script/fpga/build.ps1 -CompressedEnable` for the PC13 S36 build with interrupts disabled. The pure decoder uses **141 LUTs**, or **159 LUTs** including phase-dependent logic. The CPU / SoC use **400 / 630 LUTs** and 257 / 401 CLS. Output goes to `build/asic_v619_rvc_f2_soc`. IRQ and uncompressed builds retain their own flows.

The build proves F2-E against D2, then checks S36 at CPU register and memory inputs before and after routing. The proof retains C.NOP and excludes 362 HINTs, 0x0000 and C.EBREAK relative to V6.1.6. The E reference showed internal differences for 63 C.LUI x0 HINTs, 0x0000 and C.EBREAK. DIV remains unsupported. Use `-RvcLegacyD6` or `-RvcLegacyE` only to reproduce earlier designs. The latter selects the older layout flow.

The S36 ASIC flow defaults to `c2-bdd-sta`. Timing-guided BDD ordering resolves compressed decoder don't-cares before Yosys mapping. SAT checks the consumer logic. Only Nangate45 has been validated for this configuration. The figures above use the [V6.1.8 release](docs/asic_reports/asic_v6.1.8.md) baseline, `c2-ge`. See the [flow comparison](docs/asic_nangate45.md).

[FPGA scripts](script/fpga) handle board builds, routing, firmware and benchmarks. Use `-SkipArea` for FPGA only. With generated RTL available, run `./script/asic/evaluate.ps1 -Design build/asic_v619_rvc_f2_soc` for [ASIC evaluation](script/asic) alone. This repository includes [Nangate45 and SKY130 HD](third_party/asic/README.md).

**V6.1.9 RVC passed STA at 20 MHz.** Setup slack was +1.895 ns and hold slack was +0.709 ns. The register-file read address had +5.002 ns of slack against a 25 ns half-cycle. The SAT-checked feedback exceptions and separate next-fetch setup exception remain in place. The original RVC + IRQ test build requires the separate 25 MHz analysis flow above. The earlier [board tests](docs/asic_reports/asic_v6.1.8_board.md) used the V6.1.8 bitstream.

<a id="v618-rvi"></a>

## V6.1.8 default configuration (RVI)

The V6.1.8 and V6.1.4 tags have identical `src/` trees. The RVI chart uses [V6.1.4 Gowin and RTL benchmark results](docs/asic_reports/asic_v6.1.4.md) and [V6.0.41 ASIC estimates](docs/asic_reports/asic_v6.0.41.md). We reran [standalone CPU synthesis](docs/AsicNano_cpu_comparison.md) for both V6.1.8 configurations. Only RV32C received a new full SoC build for this release.

[Download the previous V6.0.34 project, bitstream, benchmark firmware and quick guides](https://github.com/stonechs/TinyVexRiscv/releases/tag/asic-v6.0.34)

[Verification report](docs/asic_reports/asic_v6.0.41.md) · [ISA tests and waivers](#isa-tests-and-waivers) · [V6.0.19 through V6.0.22](docs/asic_reports/asic_v6.0.19_to_v6.0.22.md) · [Initial baseline](docs/asic_baseline.md)

**V6.0.23 Processor and SoC Design Guide** · [English PDF](docs/AsicNano_cpu_design_v6023.en.pdf) · [中文版 PDF](docs/AsicNano_cpu_design_v6023.pdf) · [Design and optimization notes (Chinese)](docs/AsicNano_design_and_optimization.md)

AsicNano is an RV32I + Zmmul CPU optimized for **ASIC area**. Its three-stage pipeline issues one ordinary instruction every two cycles. Multiplication and shifts share the 32-bit integer adder/subtractor and writeback register. **The FPGA implementation uses zero DSP cores.**

The default V6.1.8 RVI configuration uses **186 CPU CLS and 49 FFs**. The V6.0.41 external interrupt build used 64 CPU FFs, down 14 from the V6.0.40 IRQ build.

[V6.1.4 RVI passed STA at 25.62 MHz](docs/asic_reports/asic_v6.1.4.md). The [V6.0.41 IRQ build](docs/asic_reports/asic_v6.0.41.md) passed at 21.75 MHz. Neither passed STA at the 27 MHz board PLL frequency. [V6.0.41 board benchmarks and IRQ loopback](docs/asic_reports/asic_v6.0.41_board.md) passed.

*V6.0.23 pipeline diagram*

![AsicNano V6.0.23 three-stage pipeline showing ID, EX and MEM/WB, the shared adder, result feedback and falling-edge writeback.](docs/asic_reports/asic_v6.0.23_pipeline.en.png)

## Choosing a branch

The comparison uses the GitHub branch versions checked on 2027-01-01. All four branches use three stages (ID, EX and MEM). The issue interval counts cycles between independent instructions entering EX when fetch is ready and there are no stalls. The tables include each default build and the optional AsicNano RV32C build.

| Branch | Best fit | Issue interval | Pipeline behavior |
|---|---|---|---|
| **AsicNano** | Small ASIC core or an FPGA with no spare DSPs | 2 cycles | Alternates EX and MEM to share the integer adder and writeback register |
| [area](https://github.com/stonechs/TinyVexRiscv/tree/area) | High FPGA throughput | 1 cycle | Forwards a ready MEM result to either source operand of the next instruction |
| [fazy](https://github.com/stonechs/TinyVexRiscv/tree/fazy) | Small FPGA core with single-cycle issue | 1 cycle | Overlaps EX and MEM and waits for writeback on read-after-write dependencies |
| [atto](https://github.com/stonechs/TinyVexRiscv/tree/atto) | Minimize FPGA flip-flops | 2 cycles | EX and MEM alternate. Instruction RAM holds the instruction, combinational decode feeds EX and MEM, and the DSP updates when EX advances |

### FPGA resources and Fmax

These are the official Tang Nano 4K SoC builds for each branch. The CPU column counts the core within each SoC. LUT includes Gowin LUT1 through LUT4. Fmax comes from post-route SoC timing analysis.

| Branch and version | CPU LUT/FF/ALU | SoC LUT/FF/ALU | SoC CLS | DSP blocks | SoC Fmax (MHz) |
|---|---:|---:|---:|---:|---:|
| [AsicNano V6.1.8 RVC](docs/asic_reports/asic_v6.1.8.md) | 400/50/32 | 630/178/67 | 401 | **0** | 23.757 |
| [AsicNano V6.1.8 RVI¹](docs/asic_reports/asic_v6.1.4.md) | 303/49/32 | 516/177/67 | 328 | **0** | 26.382 |
| [area V4.8.62](https://github.com/stonechs/TinyVexRiscv/blob/8f5be5c4e003e613003e0f5b18baae31837243d5/docs/v4_reports/official_v4862.md) | 487/102/11 | 693/231/44 | 549 | 1 | 27.007 |
| [fazy V5.0.38](https://github.com/stonechs/TinyVexRiscv/blob/c2040c7f3908b8a25455b1f39c2ae453b6601df0/docs/fazy_reports/fazy_v5.0.38.md) | 360/55/11 | 586/185/45 | 377 | 1 | 29.600 |
| [atto V7.1.16](https://github.com/stonechs/TinyVexRiscv/blob/8cdf8cb642b398bfdc72f0a95bf6dab65ec0151a/README.md) | 312/13/11 | 499/142/45 | **327** | 1 | **33.320** |

¹ Both branch tables use the V6.1.4 measurements for V6.1.8 RVI.

Area, Fazy and Atto each pack two `MULTALU36X18` primitives into one physical DSP block. **AsicNano uses no DSP cores.** Compared with Atto V7.1.16, the AsicNano RVI CPU uses 9 fewer LUTs and 36 more FFs. Its SoC uses one more CLS.

### Scores per MHz and at 27 MHz

The 27 MHz columns project one CoreMark iteration (Zmmul `-O3`) and 100 Dhrystone iterations from RTL simulation. Area, Fazy and Atto passed STA at 27 MHz. AsicNano V6.1.8 RVI and RVC passed at 25.62 and 23.75 MHz respectively, so their 27 MHz numbers are for comparison only.

| Branch and version | CoreMark/MHz | DMIPS/MHz | CoreMark @ 27 MHz | DMIPS @ 27 MHz |
|---|---:|---:|---:|---:|
| AsicNano V6.1.8 RVC | 1.427352 | 0.770937 | 38.54 | 20.82 |
| AsicNano V6.1.8 RVI¹ | 1.427352 | 0.770937 | 38.54 | 20.82 |
| area V4.8.62 | **3.844483** | **1.489342** | **103.80** | **40.21** |
| fazy V5.0.38 | 2.898064 | 1.190296 | 78.25 | 32.14 |
| atto V7.1.16 | 1.992977 | 0.785839 | 53.81 | 21.22 |

For back-to-back instructions such as `ADD x3, x1, x2` followed by `SUB x4, x3, x5`, area forwards the sum directly to the subtraction. Fazy waits for writeback. In these builds, area uses 127 more LUT4s and 47 more FFs than fazy and delivers 32.7% higher CoreMark/MHz.

### Recent changes by branch

- **Area V4.8.62** revised the carry chain in the shared PC adder. Whole-design Fmax rose from 25.608 to 27.007 MHz, with only 0.010 ns of setup slack at 27 MHz.
- **Fazy V5.0.38** pairs 11 PC ALUs with FFs and simplifies operand selection for multiply and shift. CPU and SoC occupancy each fell by 10 CLS from V5.0.37. SoC Fmax went from 29.981 to 29.600 MHz with unchanged benchmark cycles.
- **Atto V7.1.16** adds [Yosys FPGA synthesis and board-level netlist simulation](https://github.com/stonechs/TinyVexRiscv/blob/8cdf8cb642b398bfdc72f0a95bf6dab65ec0151a/docs/oss_fpga.md). The default Gowin rebuild uses 327 CLS at 33.320 MHz. CoreMark and Dhrystone took 501,762 and 72,426 cycles respectively.

## FPGA resources

### RV32C enabled

Each resource column shows **CPU / SoC** with interrupts disabled. All builds use 2 / 8 BSRAM blocks and **0 / 0 DSP cores**. CPU CLS includes locations shared with peripherals. MUX counts dedicated multiplexers. Fmax comes from Gowin post-route timing analysis of the full SoC. V6.1.9 uses a 20 MHz constraint. V6.1.6 through V6.1.8 use a 23.75 MHz constraint. Earlier rows use 16 MHz.

| Version | CLS | LUT4 | FF | ALU | MUX | LUT4+ALU+MUX | Fmax (MHz) |
|---|---:|---:|---:|---:|---:|---:|---:|
| **[V6.1.9 S36](docs/project_status.md#clock20)** | **257 / 401** | **400 / 630** | **50 / 178** | **32 / 67** | **99 / 123** | **531 / 820** | **21.639** |
| [V6.1.8 S36](docs/asic_reports/asic_v6.1.8.md) | 257 / 401 | 400 / 630 | 50 / 178 | 32 / 67 | 99 / 123 | 531 / 820 | 23.757 |
| [V6.1.7 F2-E](docs/asic_reports/asic_v6.1.7.md) | 263 / 410 | 414 / 644 | 50 / 178 | 32 / 67 | 99 / 123 | 545 / 834 | 23.883 |
| [V6.1.6 F2](docs/asic_reports/asic_v6.1.6.md) | 268 / 414 | 429 / 659 | 50 / 178 | 32 / 67 | 99 / 123 | 560 / 849 | 24.571 |
| [V6.1.5 F2](docs/asic_reports/asic_v6.1.5.md) | 268 / 414 | 429 / 659 | 50 / 178 | 32 / 67 | 99 / 123 | 560 / 849 | 20.136 |
| [V6.1.4 D6](docs/asic_reports/asic_v6.1.4.md) | 275 / 425 | 441 / 671 | 50 / 178 | 32 / 67 | 99 / 123 | 572 / 861 | 18.420 |
| [V6.1.3 D6](docs/asic_reports/asic_v6.1.3.md) | 275 / 425 | 441 / 671 | 50 / 178 | 32 / 67 | 99 / 123 | 572 / 861 | 18.420 |
| [V6.1.2 E](docs/asic_reports/asic_v6.1.2_rvc_e.md) | 276 / 427 | 476 / 715 | 50 / 178 | 32 / 67 | 99 / 123 | 607 / 905 | 17.239 |
| [V6.1.1 D](docs/asic_reports/asic_v6.1.1_rvc_d.md) | 302 / 449 | 476 / 715 | 50 / 178 | 32 / 67 | 99 / 123 | 607 / 905 | 16.495 |
| [V6.1.0](docs/asic_reports/asic_v6.1.0_rvc.md) | 320 / 460 | 507 / 742 | 50 / 178 | 32 / 67 | 99 / 123 | 638 / 932 | 16.509 |

Compared with V6.1.7 F2-E, V6.1.8 S36 saves **14 LUTs** in both the CPU and the SoC. Occupancy fell by **6 CPU CLS and 9 SoC CLS**. SoC Fmax fell from 23.883 to 23.757 MHz. Timing still passes at 23.75 MHz and both benchmark cycle counts are unchanged.

### RV32C disabled (default)

Each CPU uses two BSRAM blocks and **zero DSP cores**. MUX counts dedicated multiplexers in the routed netlist. The sum counts logic primitives. CPU CLS estimates occupied locations, including shared ones. Fmax covers the full design.

| Version | CPU CLS | LUT4 | FF | ALU | MUX | LUT4+ALU+MUX | Fmax (MHz) |
|---|---:|---:|---:|---:|---:|---:|---:|
| **[V6.1.9](docs/project_status.md#clock20)** | **186** | **303** | **49** | **32** | **98** | **433** | **26.084** |
| [V6.1.4 (also used for V6.1.8)](docs/asic_reports/asic_v6.1.4.md) | 186 | 303 | 49 | 32 | 98 | 433 | 26.382 |
| [V6.0.41](docs/asic_reports/asic_v6.0.41.md) | 186 | 303 | 49 | 32 | 98 | 433 | 26.382 |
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

V6.0.23 used 27 MHz constraints. The [V6.0.24 report](docs/asic_reports/asic_v6.0.24.md) includes the V6.0.23 CLS and MUX audit. V6.0.24 through V6.0.38 used [25 MHz phased constraints](script/fpga/iram_yrx_25.sdc). The default builds from V6.0.39 through V6.0.41 use [netlist-derived constraints](script/fpga/state6_timing.py) at 25.62 MHz.

The CPU occupies 168 exclusive CLS locations and shares 18 with peripherals. Whole-design usage remains at 328 CLS. The [placement script](script/fpga/compact_state6.py) uses a reference placement to fix 749 logic instances and checks the netlist, locations and timing constraints.

## ASIC gate equivalents

Each cell gives **CPU / SoC** in whole gate equivalents (GE). V6.1.x enables RV32C and V6.0.x disables it. Interrupts are off throughout. The main table excludes the 32 × 32-bit register file (RF) and its synchronous read ports. Both tables exclude six SP memory macros, JTAG and the PLL.

| Version | [Nangate45](docs/asic_nangate45.md) | [SKY130 HD](docs/asic_sky130.md) |
|---|---:|---:|
| **[V6.1.8](docs/asic_reports/asic_v6.1.8.md)** | **1,825 / 3,443** | **1,882 / 3,519** |
| [V6.1.7](docs/asic_reports/asic_v6.1.7.md) | 1,825 / 3,443 | 1,882 / 3,519 |
| [V6.1.6](docs/asic_reports/asic_v6.1.6.md) | 1,825 / 3,443 | 1,882 / 3,519 |
| [V6.1.5](docs/asic_reports/asic_v6.1.5.md) | 1,825 / 3,443 | 1,882 / 3,519 |
| [V6.1.4](docs/asic_reports/asic_v6.1.4.md) | 2,074 / 3,732 | 2,098 / 3,691 |
| [V6.1.3](docs/asic_reports/asic_v6.1.3.md) | 1,988 / 3,662 | 2,077 / 3,723 |
| [V6.1.2](docs/asic_reports/asic_v6.1.2_rvc_e.md) | 2,007 / 3,682 | 2,065 / 3,712 |
| [V6.1.1](docs/asic_reports/asic_v6.1.1_rvc_d.md) | 2,007 / 3,682 | 2,065 / 3,712 |
| [V6.1.0](docs/asic_reports/asic_v6.1.0_rvc.md) | 2,004 / 3,678 | 2,107 / 3,753 |
| [V6.0.41](docs/asic_reports/asic_v6.0.41.md) / [V6.0.40](docs/asic_reports/asic_v6.0.40.md) (RV32C off) | 1,635 / 3,236 | 1,699 / 3,267 |

With the RF excluded, the Nangate45 CPU fell from 2,004 GE in V6.1.0 to **1,825 GE** in V6.1.8 (down 8.93%). The SoC fell from 3,678 to **3,443 GE**. The V6.1.8 CPU uses 190 GE more than V6.0.41 with RV32C disabled.

The synthesis flow also affects these comparisons. V6.1.3 uses the original C2 RTL results at release. V6.1.4 used the D6 netlist. V6.1.5 switched to hierarchical C2 RTL, library full adders and SAT optimization. See the [mapping comparison](docs/asic_reports/asic_v6.1.5.md). V6.1.6 and V6.1.7 reuse the V6.1.5 measurements because the C2 RTL is byte-for-byte identical. V6.1.8 uses the same C2 RTL and was mapped again.

<details>
<summary>Including the register file mapped to standard cells (CPU / SoC, GE)</summary>

| Version | [Nangate45](docs/asic_nangate45.md) | [SKY130 HD](docs/asic_sky130.md) |
|---|---:|---:|
| **[V6.1.8](docs/asic_reports/asic_v6.1.8.md)** | **15,209 / 16,827** | **15,824 / 17,460** |
| [V6.1.7](docs/asic_reports/asic_v6.1.7.md) | 15,209 / 16,827 | 15,824 / 17,460 |
| [V6.1.6](docs/asic_reports/asic_v6.1.6.md) | 15,209 / 16,827 | 15,824 / 17,460 |
| [V6.1.5](docs/asic_reports/asic_v6.1.5.md) | 15,209 / 16,827 | 15,824 / 17,460 |
| [V6.1.4](docs/asic_reports/asic_v6.1.4.md) | 15,453 / 17,111 | 16,095 / 17,688 |
| [V6.1.3](docs/asic_reports/asic_v6.1.3.md) | 15,449 / 17,123 | 16,086 / 17,732 |
| [V6.1.2](docs/asic_reports/asic_v6.1.2_rvc_e.md) | 15,455 / 17,130 | 16,059 / 17,705 |
| [V6.1.1](docs/asic_reports/asic_v6.1.1_rvc_d.md) | 15,455 / 17,130 | 16,059 / 17,705 |
| [V6.1.0](docs/asic_reports/asic_v6.1.0_rvc.md) | 15,454 / 17,129 | 16,114 / 17,761 |
| [V6.0.41](docs/asic_reports/asic_v6.0.41.md) / [V6.0.40](docs/asic_reports/asic_v6.0.40.md) (RV32C off) | 15,300 / 16,902 | 15,563 / 17,134 |

</details>

After Yosys and ABC mapping, one GE corresponds to `NAND2_X1` in Nangate45 and `sky130_fd_sc_hd__nand2_1` in SKY130 HD. GE ratios across libraries do not predict die area ratios.

### V6.1.8 experimental CPU layout and timing (Nangate45)

**Research experiment only.** Both CPU layouts passed the 100 MHz post-route timing check at the typical corner. This experiment covers the RV32C CPU (13-bit PC, interrupts off). It excludes the SoC and the instruction and data SRAM arrays. [Nangate45](https://github.com/The-OpenROAD-Project/OpenROAD-flow-scripts/blob/81d3e8f335dfeac866a6e60726a3b3be13dd0e12/flow/platforms/nangate45/README.md) is a non-manufacturable research library. LVS and multi-corner signoff were outside the scope of this experiment.

| RF ports only · 66 × 66 µm | RF in standard cells · 172 × 172 µm |
|:---:|:---:|
| [![CPU metal routing with RF ports only](docs/asic_reports/asic_v6.1.8_ng45_route_rf_ports_preview.png)](docs/asic_reports/asic_v6.1.8_ng45_route_rf_ports.png) | [![CPU metal routing with the RF mapped to standard cells](docs/asic_reports/asic_v6.1.8_ng45_route_rf_cells_preview.png)](docs/asic_reports/asic_v6.1.8_ng45_route_rf_cells.png) |

These metal routing views come from the two GDS layouts. The previews have equal widths and different physical scales. Click either image to open the 2,000 × 2,000 original.

| CPU metric | RF ports only | RF mapped to standard cells |
|---|---:|---:|
| Mapped logic before drive repair (GE) | 1,825 | 15,209 |
| [After drive repair, before placement](docs/asic_reports/asic_v6.1.8_ng45.md) (GE) | 1,854 | 15,524 |
| **Post-route logic (GE)** | **2,009** | **16,150** |
| Layout dimensions (µm) | 66 × 66 | 172 × 172 |
| Setup frequency before placement → after routing (MHz) | 108.920 → **107.861** | 108.053 → **106.718** |
| Setup / hold slack at 100 MHz (ns) | +0.364 / +0.032 | +0.315 / +0.024 |
| OpenROAD routing violations / KLayout GDS DRC violations | 0 / 0 | 0 / 0 |

OpenROAD used a **25 MHz** constraint for placement and routing. OpenSTA then checked the same layouts at **100 MHz** and swept the clock period to find the setup limit. The analysis used OpenRCX parasitics, propagated clocks, TT at 1.10 V and 25 °C, and a 0.50 ns SRAM array delay plus output driver delay. Post-route GE includes clock and timing buffers and excludes filler and endcap cells. The second layout includes 1,024 RF storage flip-flops and their read/write logic.

## Benchmarks

Both configurations have identical RTL simulation cycle counts. Totals are projections at the verified STA target and the Gowin SoC Fmax. A single CoreMark iteration is too short for an official score.

| Version | Benchmark | Cycles | Retired | Per MHz | At STA target | At Fmax |
|---|---|---:|---:|---:|---:|---:|
| V6.1.8 RVC | CoreMark Zmmul `-O3` | 700,598 | 250,881 | 1.427352 | 33.900 | 33.910 |
| V6.1.8 RVC | Dhrystone × 100 (DMIPS) | 73,826 | 36,213 | 0.770937 | 18.310 | 18.315 |
| V6.1.8 RVI¹ | CoreMark Zmmul `-O3` | 700,598 | 250,881 | 1.427352 | 36.569 | 37.656 |
| V6.1.8 RVI¹ | Dhrystone × 100 (DMIPS) | 73,826 | 36,213 | 0.770937 | 19.751 | 20.339 |

[V6.1.8 RVC](docs/asic_reports/asic_v6.1.8.md) passed STA at 23.75 MHz with a reported Fmax of 23.757 MHz. On the [Tang Nano 4K](docs/asic_reports/asic_v6.1.8_board.md), CoreMark and Dhrystone each matched the RTL cycle counts in all five runs. ¹ RVI uses the [V6.1.4 measurements](docs/asic_reports/asic_v6.1.4.md) of 25.62 and 26.382 MHz. [V6.0.41 board tests](docs/asic_reports/asic_v6.0.41_board.md) matched the RTL cycle counts. Neither build passed STA at the nominal 27 MHz board clock.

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

### V6.1.8 compressed build

The [routed S36 SoC](docs/asic_reports/asic_v6.1.8.md) replayed **237 firmware images with 235 passes and 2 waivers**. Its results CSV matched V6.1.7 byte for byte. Cross-word fetch, PC+2 / PC+4, multiply and shift tests passed in RTL and on the routed netlist. S36 equivalence checks also passed. The [board replay](docs/asic_reports/asic_v6.1.8_board_isa.csv) matched the netlist status and test ID for all 237 images, including the two existing waivers.

The earlier [V6.1.5 C2 and F2 comparison](docs/asic_reports/asic_v6.1.5_isa.md) covered 3,127 Zca cases at each halfword position. All 27 bounded C2 instruction checks passed in that version. [Per-image results](docs/asic_reports/asic_v6.1.5_isa.csv) · [Formal results](docs/asic_reports/asic_v6.1.5_formal.csv)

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

`-InterruptEnable` is a build-time switch. Omit it to disable IRQs. With the default 13-bit PC, `./script/fpga/build.ps1 -InterruptEnable -SkipArea` writes `build/asic_v619_irq_soc` using the six-bit pipeline state, a single EPC and a synchronizer shared with GPIO. Add `-IrqStage base` for the legacy comparison.

The active-high `irq_pin` requires firmware with an entry at `0x20` and a handler that returns with `MRET`. The default blink image has no handler. There is no software enable bit or event latch. Hold the input high until the CPU responds and deassert it before return.

## Build and test

These commands build the default uncompressed configuration from the V6.1.9 source tree. Output directories follow `VERSION`. Follow the [environment setup](docs/environment.md). The example uses `-SkipArea` to separate FPGA verification from ASIC evaluation. Without it, a successful Gowin build runs the Nangate45 evaluation automatically. Run SKY130 HD separately.

```powershell
./script/fpga/build.ps1 -SkipArea
./script/fpga/firmware.ps1 -CoreMarkO3
$design = 'build/asic_v619_soc'
$env:MAKEFLAGS='VM_PARALLEL_BUILDS=0'
python -B script/fpga/benchmark.py $design --coremark-o3
./script/fpga/test_shift.ps1 -Design $design
./script/fpga/test_pc_width.ps1 -PcWidth 13 -Design $design
python -B tests/asic/feedback_guard.py
python -B script/fpga/state6_timing.py check $design --mhz 20
python -B tests/asic/state6_timing_test.py $design
python -B script/asic/nangate45.py $design
python -B script/asic/nangate45.py $design --tech sky130
```

The default build first generates a 25 MHz reference placement in `build/asic_v619_soc_guide` and then derives the 20 MHz constraints and writes the compact design to `build/asic_v619_soc`. Use fresh output directories. To build only the reference layout, pass `-Ff50 state6`. Script parameters can override the local Java 17, sbt, and Gowin paths. See the [low-disk-space instructions](docs/known_failures.md) if Verilator runs out of space when compiling precompiled headers.

Benchmark results go to `bench/o3_results.json`. The default PC13 build with IRQs disabled uses `state6` and 49 CPU FFs. The `-Compact25` and `-Reuse25` switches retain the V6.0.36 configuration with 50 FFs. Use tag `asic-v6.0.35` to reproduce the APB design. See the [reproduction steps](docs/asic_reports/asic_v6.0.41.md#验证与复现).

## Experimental Yosys FPGA output

Thanks to [@tansiret](https://github.com/tansiret) for the OSS CAD Suite workflow and dedicated TAP wiring in [PR #1](https://github.com/stonechs/TinyVexRiscv/pull/1). AsicNano adapts that work to PC13 with interrupts disabled. Both paths sample PLL lock on the system clock. Gowin remains the default.

```powershell
./script/fpga/build.ps1 -OssCad
./script/fpga/build.ps1 -OssCad -CompressedEnable
```

These commands generate `synth.json` and `gate.v` under `build/asic_v619_oss_synth/fpga` and `build/asic_v619_oss_rvc_synth/fpga` respectively. Set `OSS_CAD_SUITE` to your suite directory if needed. The RVC flow uses hierarchical C2 RTL. It does not require Gowin or a mapped RVC netlist.

With `-OssRoute`, nextpnr checks 20 MHz before packing and withholds the bitstream on failure. The [V6.1.4 tests](docs/asic_reports/asic_v6.1.4.md) reported 18.687 MHz for the default build and 10.500 MHz for RVC, with hold violations in both. The V6.1.8 bitstream and timing results above use Gowin.

## Source code

[AsicNano V6.1.9 hardware sources](src) · [CPU and SoC Scala sources](src/fazy/scala) · [Tang Nano 4K RTL and constraints](src/board/tangnano4k/rtl) · [JTAG loader](src/board/tangnano4k/rtl/jtag_user1_word_loader_sync_ip.v) · [FPGA](script/fpga) · [ASIC](script/asic) · [Liberty](third_party/asic)

AsicNano started from [Fazy commit `9cd70778`](https://github.com/stonechs/TinyVexRiscv/tree/9cd70778f41a51c5c6152403b3ac0a008d731ea3), shortly after [Fazy V5.0.29](https://github.com/stonechs/TinyVexRiscv/releases/tag/fazy-v5.0.29). The [V6.0.0 baseline](docs/asic_baseline.md) compares the two designs.

## Upstream and acknowledgments

The build uses a [local snapshot](src/upstream/vexriscv) of [SpinalHDL/VexRiscv at `baf7dc82`](https://github.com/SpinalHDL/VexRiscv/tree/baf7dc82f855eddaf5b0a20a6802c526f127e38a). The AsicNano SoC adapts the [Murax reference design](https://github.com/SpinalHDL/VexRiscv/blob/baf7dc82f855eddaf5b0a20a6802c526f127e38a/src/main/scala/vexriscv/demo/Murax.scala) from that revision.

We thank the SpinalHDL and VexRiscv contributors for the hardware description language, CPU framework and Murax example.

[VexRiscv MIT license](src/upstream/vexriscv/LICENSE)
