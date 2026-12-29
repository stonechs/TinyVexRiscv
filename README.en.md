# Atto V7.1.3

[中文](README.md) · **English** · [Verification report](EXPERIMENT.md) · [Design decisions](docs/decisions.md) · [GitHub Release](https://github.com/stonechs/TinyVexRiscv/releases/tag/atto-v7.1.3)

Atto is an **RV32I + Zmmul** processor for small FPGAs. It alternates execution (EX) and memory access with writeback (MEM), issuing one ordinary instruction every two cycles. Addition, subtraction, multiplication and shifts share **one physical DSP block**. By holding the instruction RAM output and storing decoded fields in DSP registers, the CPU uses just **15 fabric FFs**.

![Atto V7.1.3 default build. The CPU uses 298 LUTs, 15 FFs, 11 ALUs and 2 DSP macros. The SoC uses 377 CLS and reaches 31.051 MHz. Short simulations yield 1.992973 CoreMark/MHz and 0.785828 DMIPS/MHz.](docs/atto_reports/atto_v7.1.3_resources.svg)

At the Tang Nano 4K board clock of 27 MHz, short RTL simulations project **53.81 CoreMark and 21.22 DMIPS**. This version has not been tested on hardware.

**[Download the complete project (ZIP)](https://github.com/stonechs/TinyVexRiscv/releases/download/atto-v7.1.3/AttoV7.1.3.zip)** · [FPGA bitstream](https://github.com/stonechs/TinyVexRiscv/releases/download/atto-v7.1.3/AttoV7.1.3.fs) · [SHA-256 checksums](https://github.com/stonechs/TinyVexRiscv/releases/download/atto-v7.1.3/SHA256SUMS.txt)

## Choosing a branch

All four designs have decode (ID), execute (EX) and memory/writeback (MEM) stages. The issue interval is the number of cycles between independent ordinary instructions entering EX when fetch is ready and there are no stalls.

| Branch | Priority | Issue interval | Pipeline design |
|---|---|---|---|
| **atto** | Fewer fabric FFs and smaller FPGA area | 2 cycles | EX and MEM alternate. Instruction RAM and DSP registers hold the fields needed by the current instruction. |
| [fazy](https://github.com/stonechs/TinyVexRiscv/tree/fazy) | FPGA area | 1 cycle | EX and MEM overlap. Read-after-write dependencies stall until writeback. |
| [AsicNano](https://github.com/stonechs/TinyVexRiscv/tree/AsicNano) | ASIC area | 2 cycles | Multiplies and shifts reuse the integer adder/subtractor and writeback register without a DSP. |
| [area](https://github.com/stonechs/TinyVexRiscv/tree/area) | Throughput and area | 1 cycle | MEM results can forward to either EX operand. |

### FPGA resources and Fmax

All rows use the default Tang Nano 4K configuration. LUT, FF, ALU and DSP counts cover the CPU. CLS and Fmax come from the routed SoC. Each version links to its measurement report.

| Branch and version | LUT | FF | ALU | DSP primitives | CLS | Fmax (MHz) |
|---|---:|---:|---:|---|---:|---:|
| [atto V7.1.3](EXPERIMENT.md) | 298 | **15** | **11** | 2 × MULTALU36X18 | **377** | **31.051** |
| [fazy V5.0.36](docs/fazy_reports/fazy_v5.0.36.md) | 310 | 55 | **11** | 2 × MULTALU36X18 | 418 | 29.431 |
| [AsicNano V6.0.23](https://github.com/stonechs/TinyVexRiscv/blob/4e3ac7b89293cdcd63f1ac29a8b61793a62ad7fd/docs/asic_reports/asic_v6.0.23.md) | **252** | 66 | 32 | **0** | 406 | 27.300 |
| [area V4.8.62](https://github.com/stonechs/TinyVexRiscv/blob/V4.8.62/docs/v4_reports/official_v4862.md) | 487 | 102 | **11** | 2 × MULTALU36X18 | 549 | 27.007 |

### Scores per MHz and projections at 27 MHz

| Branch and version | CoreMark/MHz | DMIPS/MHz | CoreMark @ 27 MHz | DMIPS @ 27 MHz |
|---|---:|---:|---:|---:|
| atto V7.1.3 | 1.992973 | 0.785828 | 53.81 | 21.22 |
| fazy V5.0.36 | 2.898064 | 1.190296 | 78.25 | 32.14 |
| AsicNano V6.0.23 | 1.028133 | 0.697242 | 27.76 | 18.83 |
| area V4.8.62 | **3.844483** | **1.489342** | **103.80** | **40.21** |

Compared with Fazy V5.0.36, Atto uses **40 fewer CPU FFs (72.7%) and 12 fewer CPU LUTs**. The SoC saves **41 CLS**. Even independent instructions wait for the preceding instruction to retire. At the same clock rate, CoreMark and Dhrystone throughput fall by 31.2% and 34.0%, respectively.

## FPGA resources

The target is `GW1NSR-LV4CQN48PC6/I5` with Gowin Education 1.9.11.03. CPU LUT, FF and ALU counts come from the `system_cpu` synthesis hierarchy. SoC totals come from the routing report. All MUX counts come from the routed netlist. Each LUT1 through LUT4 counts as one LUT. Dedicated multiplexers are listed separately.

| Resource | CPU | SoC |
|---|---:|---:|
| LUT | 298 | 495 |
| MUX2_LUT5 / MUX2_LUT6 | 117 / 27 | 159 / 43 |
| MUX | 144 | 202 |
| ALU | 11 | 45 |
| LUT+MUX+ALU | 453 | 742 |
| FF | 15 | 146 |
| BSRAM | 2 | 8 |
| DSP macros | 2 | 2 |
| CLS | — | 377 |

The two `MULTALU36X18` macros occupy halves A and B of `DSP_R19[3]`. LUT+MUX+ALU sums the three primitive counts. CLS measures the area they occupy after packing.

| SoC | Fmax (MHz) | Setup slack at 27 MHz (ns) | Hold slack (ns) |
|---|---:|---:|---:|
| V7.1.2 | 31.251 | 5.038 | 0.708 |
| **V7.1.3** | **31.051** | **4.833** | **0.708** |

V7.1.3 shares the borrow from the two low bits in the right-shift factor decoder and reduces the DSP preload from 29 to 24 bits. Compared with V7.1.2, the CPU saves eight LUTs and five MUX5 cells. The SoC saves one CLS and Fmax drops by 0.200 MHz. Both versions meet the 27 MHz constraint.

### Two-cycle execution and writeback

| Stage | Current instruction | Next instruction |
|---|---|---|
| EX | Executes using 24 bits preloaded into the DSP at decode and the register file outputs. | Fetch waits while instruction RAM holds the current instruction. |
| MEM | Writes to the register file on the falling edge using the current instruction fields. | Fetch starts at the new PC on the same falling edge. After decode, the instruction enters EX as its predecessor retires. |

For example, when `ADD x3, x1, x2` is followed by `SUB x4, x3, x5`, the subtract can read the updated `x3` by the time it enters EX. This removes the need for EX–MEM register dependency checks and data forwarding. A pending bus command or load response extends the active stage.

## Benchmarks and verification

These short Verilator runs use the board clock and the Fmax from one routing run to project scores.

| Test | Cycles | Retired instructions | Per MHz | 27 MHz | 31.051 MHz |
|---|---:|---:|---:|---:|---:|
| CoreMark (1 iteration) | 501,763 | 250,881 | 1.992973 | 53.81 | 61.88 |
| Dhrystone (100 iterations, DMIPS) | 72,427 | 36,213 | 0.785828 | 21.22 | 24.40 |

Both benchmarks match the cycle and retired instruction counts of V7.1.2. The short CoreMark run falls below the 10 seconds required for an official score.

The default build passed 21 directed tests, including 224 checks that the DSP retains its preloaded fields. JTAG simulations covered synchronous acknowledgement, status reads, address boundaries, 32,768 increments and result reads after HOLD. Rebuilding the released ZIP reproduced the routed netlist and bitstream with only the creation timestamps changed.

## Default configuration

| Item | Configuration |
|---|---|
| ISA | RV32I + Zmmul (`MUL`, `MULH`, `MULHSU`, `MULHU`). Software handles division and remainder. |
| Memory | 8 KiB instruction RAM and 4 KiB data RAM. Bounds checks are off, so out-of-range addresses may alias existing memory. |
| Peripherals | GPIO, 32-bit timer, JTAG USER1 loading and USER2 status reads |
| Interrupts | Disabled by default. The board top level exposes no external interrupt input. |
| Build options | `SocDsp=0`, `DspOutputReg=1`, `ExplicitMux2=1`, `TimerBits=32`, `BoundsCheck=0`, `InterruptEnable=0` |

## Build and test

### Using the released project

Download `AttoV7.1.3.zip` from the [V7.1.3 release](https://github.com/stonechs/TinyVexRiscv/releases/tag/atto-v7.1.3) and verify it against `SHA256SUMS.txt`. Extract the archive and run `gw_sh.exe build_gowin.tcl` in the project directory. This build needs neither Scala nor sbt. The included README explains how to load firmware and read the results.

### Building from source

Use the [V7.1.3 source](https://github.com/stonechs/TinyVexRiscv/tree/atto-v7.1.3) and follow the [environment notes](docs/environment.md) to set up Java 17, sbt 1.6.0, SpinalHDL 1.13.0, Gowin Education 1.9.11.03 and OSS CAD Suite. Run PowerShell from the worktree root. The `-Version` argument selects the build profile and output directory. Git determines the source revision.

```powershell
./script/release_fazy/build.ps1 -Version 7.1.3 -Gowin (Get-Command gw_sh.exe).Source
$d = 'build/v713_socdsp0_soc'
python -B script/release_fazy/test_dsp.py --version 7.1.3
python -B tests/jtag/test_sync_ack.py $d
python -B script/release_fazy/benchmark.py $d
python -B script/release_fazy/package_atto.py --version 7.1.3
```

The default build goes to `build/v713_socdsp0_soc/` and writes scores to `bench/results.json` inside it. Packaging writes release assets to `dist/V7.1.3/release/`. The build script refuses to overwrite an existing `impl/` directory. Use a fresh worktree for a rebuild.

## Source and history

[CPU and SoC Scala sources](src/fazy/scala) · [Multiplication, shifts and DSP logic](src/fazy/scala/ExMulShift.scala) · [Board RTL and constraints](src/board/tangnano4k/rtl) · [JTAG loader](src/board/tangnano4k/rtl/jtag_user1_word_loader_sync_ip.v) · [Build and test scripts](script/release_fazy)

[Version history](docs/project_status.md) · [Documentation index](docs/README.md) · [V7.1.0 overlapping pipeline](https://github.com/stonechs/TinyVexRiscv/blob/0cbd81f611ff80659992cc2ce4d40ba10e2d140c/README.en.md) · [Fazy V5.0.36 baseline](docs/fazy_reports/fazy_v5.0.36.md)

## Upstream and acknowledgements

Atto builds against the [vendored VexRiscv snapshot](src/upstream/vexriscv/UPSTREAM.md) at [SpinalHDL/VexRiscv commit `baf7dc82`](https://github.com/SpinalHDL/VexRiscv/tree/baf7dc82f855eddaf5b0a20a6802c526f127e38a). The SoC adapts the [Murax reference design](https://github.com/SpinalHDL/VexRiscv/blob/baf7dc82f855eddaf5b0a20a6802c526f127e38a/src/main/scala/vexriscv/demo/Murax.scala) from that revision. Thanks to the SpinalHDL and VexRiscv contributors.

[VexRiscv MIT license](src/upstream/vexriscv/LICENSE)
