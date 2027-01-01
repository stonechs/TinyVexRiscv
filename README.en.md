# Area V4.8.62 · Tang Nano 4K

[中文](README.md) · **English** · [Verification report](docs/v4_reports/official_v4862.md) · [Version comparisons](docs/benchmark_reports/area_performance.md) · [GitHub Release](https://github.com/stonechs/TinyVexRiscv/releases/tag/V4.8.62)

**CPU and SoC Design Guide (V4.8.58)** · [English PDF](docs/cpu_design_v4858.en.pdf) · [中文版 PDF](docs/cpu_design_v4858.pdf)

Area is an RV32I + Zmmul processor that balances **FPGA throughput and area**. Its three-stage pipeline can issue one ordinary instruction per cycle. Two forwarding paths let the next instruction use a result as soon as it is ready. Multiplication, shifts, integer addition and subtraction, magnitude comparisons and data address calculations share **one physical DSP block**.

![Area V4.8.62 uses 487 LUTs, 102 FFs and 11 ALUs in the CPU. The SoC uses 693 LUTs, 231 FFs and 44 ALUs. Post-route Fmax is 27.007 MHz. RTL simulations yield 3.844483 CoreMark/MHz and 1.489342 DMIPS/MHz.](docs/v4_reports/area_v4862_resources.svg)

At the Tang Nano 4K board clock of 27 MHz, RTL cycle counts project **103.80 CoreMark and 40.21 DMIPS**. This version has not been tested on hardware.

**[Download the full project (ZIP)](https://github.com/stonechs/TinyVexRiscv/releases/download/V4.8.62/MuraxV4.8.62.zip)** · [FPGA bitstream](https://github.com/stonechs/TinyVexRiscv/releases/download/V4.8.62/MuraxV4.8.62.fs) · [SHA-256](https://github.com/stonechs/TinyVexRiscv/releases/download/V4.8.62/SHA256SUMS.txt) · [Setup instructions](dist/V4.8.62/README.md)

## Choosing a branch

All four designs use three stages for decode (ID), execution (EX), and memory access with writeback (MEM). The issue interval measures how often independent ordinary instructions can enter EX when fetch is ready and there are no extra stalls.

| Branch | Design goal | Issue interval | Data dependencies and resource sharing |
|---|---|---|---|
| **area** | Balance throughput and area | 1 cycle | Forwards ready MEM results to RS1 or RS2 in EX and stalls if the data is pending |
| [fazy](https://github.com/stonechs/TinyVexRiscv/tree/fazy) | Minimize FPGA area | 1 cycle | Overlaps EX and MEM and waits for register writeback on read-after-write dependencies |
| [atto](https://github.com/stonechs/TinyVexRiscv/tree/atto) | Reduce FF and DSP usage | 2 cycles | Alternates EX and MEM and shares one DSP macro across addition, subtraction, multiplication and shifts |
| [AsicNano](https://github.com/stonechs/TinyVexRiscv/tree/AsicNano) | Minimize ASIC area | 2 cycles | Alternates EX and MEM and reuses the integer adder/subtractor and writeback register for multiplication and shifts |

### FPGA resources and Fmax

Each row links to the measurements for the default Tang Nano 4K configuration. Resource counts cover **CPU synthesis**. Fmax comes from **post-route static timing analysis of the full SoC**.

| Branch and version | LUT | FF | ALU | DSP primitives | Fmax (MHz) |
|---|---:|---:|---:|---|---:|
| [area V4.8.62](docs/v4_reports/official_v4862.md) | 487 | 102 | **11** | 2 × MULTALU36X18 | 27.007 |
| [fazy V5.0.36](https://github.com/stonechs/TinyVexRiscv/blob/e92c2c2ff7bcdacc9d0dd148abf2097d9d44143c/docs/fazy_reports/fazy_v5.0.36.md) | 310 | 55 | **11** | 2 × MULTALU36X18 | 29.431 |
| [atto V7.0.11](https://github.com/stonechs/TinyVexRiscv/blob/311516d0d2063804a4ecdc734e2d6d2b54938f46/README.md) | 253 | **34** | 13 | 1 × MULTALU36X18 | **30.131** |
| [AsicNano V6.0.23](https://github.com/stonechs/TinyVexRiscv/blob/4e3ac7b89293cdcd63f1ac29a8b61793a62ad7fd/docs/asic_reports/asic_v6.0.23.md) | **252** | 66 | 32 | **0** | 27.300 |

### Scores per MHz and at 27 MHz

Scores use RTL cycle counts for one CoreMark iteration and 100 Dhrystone iterations per build.

| Branch and version | CoreMark/MHz | DMIPS/MHz | CoreMark @ 27 MHz | DMIPS @ 27 MHz |
|---|---:|---:|---:|---:|
| area V4.8.62 | **3.844483** | **1.489342** | **103.80** | **40.21** |
| fazy V5.0.36 | 2.898064 | 1.190296 | 78.25 | 32.14 |
| atto V7.0.11 | 1.911684 | 0.766762 | 51.62 | 20.70 |
| AsicNano V6.0.23 | 1.028133 | 0.697242 | 27.76 | 18.83 |

Both area and fazy can issue one independent instruction per cycle. Consider `ADD x3, x1, x2` followed immediately by `SUB x4, x3, x5`. Area can forward the sum directly to the first operand of the subtraction. Compared with the fazy build above, the Area CPU uses 177 more LUTs and 47 more FFs and achieves 32.7% higher CoreMark/MHz in RTL simulation.

## Area resources and timing

| Version | CPU LUT / FF / ALU | SoC LUT / FF / ALU | SoC CLS | Fmax (MHz) |
|---|---:|---:|---:|---:|
| V4.8.61 | 487 / 102 / 10 | 693 / 231 / 43 | 540 | 25.608 |
| **V4.8.62** | **487 / 102 / 11** | **693 / 231 / 44** | **549** | **27.007** |

V4.8.62 adds one ALU cell to the shared PC adder’s carry chain and takes bit 11 of the logic operand directly from forwarded RS1. Compared with [V4.8.61](docs/v4_reports/official_v4861.md), SoC LUT and FF counts are unchanged, CLS usage rises by nine and Fmax increases by 5.46%.

- The GW1NSR-LV4CQN48PC6/I5 build uses Gowin Education 1.9.11.03 with placement and routing options both set to 2. Setup and hold pass at 27 MHz, with **only 0.010 ns of setup slack** and 0.708 ns of hold slack. Recheck timing after routing.
- The CPU count includes two BSRAM blocks for the synchronous register file. The SoC uses eight in total, with the other six providing 8 KiB of instruction RAM and 4 KiB of data RAM. The two `MULTALU36X18` macros occupy halves A and B of `DSP_R19[3]`.

## Benchmarks and verification

| Benchmark | Cycles | Instructions retired | Per MHz | 27 MHz | Fmax (27.007 MHz) |
|---|---:|---:|---:|---:|---:|
| CoreMark (Zmmul `-O3`, 1 iteration) | 260,113 | 250,881 | 3.844483 | **103.80** | 103.83 |
| Dhrystone (100 iterations, DMIPS) | 38,215 | 36,213 | 1.489342 | **40.21** | 40.22 |

Cycle counts match V4.8.61. The last two columns project scores from RTL cycle counts. The [regression record](docs/v4_reports/compact_pc_27_regression.json) covers 37 cases across 23 stages. The release matches the experimental build’s RTL and bitstream payload. System simulation, PC adder, fetch and RS1 equivalence checks, and directed DSP tests were rerun on the release build.

## CPU and SoC design

- [Fetch and control flow](src/area/scala/AreaFetch.scala) use static branch prediction and a one-entry return address stack. EX checks the actual target.
- [Forwarding logic](src/area/scala/AreaDatapath.scala) compares each source register with the MEM destination. An instruction that depends on a pending load waits for the response.
- [The DSP unit](src/area/scala/ExMulShift.scala) uses internal DSP registers to hold data between stages. [The SoC](src/area/scala/AreaSoC.scala) includes separate instruction and data RAM, a JTAG loader, GPIO and a 32-bit timer. The CPU supports CSRs and trap returns.

## Download and build

Extract the full ZIP and keep the directory structure intact. Open `MuraxV4.8.62.gprj` in Gowin or run `gw_sh.exe build_gowin.tcl` in the extracted `MuraxV4.8.62` directory to reproduce the placement and routing settings.

For a board test, follow the [JTAG instructions](dist/V4.8.62/README.md). The programming script writes the bitstream to volatile FPGA SRAM. The ZIP includes both firmware images, also available separately as [Dhrystone (100 iterations)](https://github.com/stonechs/TinyVexRiscv/releases/download/V4.8.62/dhrystone_100.bin) and [CoreMark](https://github.com/stonechs/TinyVexRiscv/releases/download/V4.8.62/coremark.bin).

### Build from Scala sources

Run from the repository root

```powershell
./build.ps1 -V4862
python -B script/release_v4862/test.py
```

See the [environment record](docs/environment.md) for build and test tools.

### Explicit MUX2_LUT5 and MUX2_LUT6

The default build instantiates both Gowin primitives in the CPU and SoC and writes to `build/v4862_soc`. Use the following command to replace both with ordinary SpinalHDL `Mux` expressions and write to `build/v4862_inferred`.

```powershell
./build.ps1 -V4862 -DisableExplicitMuxLut
```

Append `-GenerateOnly` for RTL only. The eighth argument to `GenerateArea`, `useExplicitMuxLut`, defaults to `true`. Synthesis may still infer dedicated multiplexers. The inferred V4.8.62 build has not been measured. See the [V4.8.58 comparison](docs/v4_reports/official_v4858.md#专用选择器开关对照)

### Yosys FPGA synthesis

Run the following command from this branch with the usual Scala toolchain, Python 3 and OSS CAD Suite. Set `OSS_CAD_SUITE` to the suite directory if Yosys is outside `PATH`.

```powershell
./build.ps1 -V4862 -OssCad
```

The build writes `synth.json`, `gate.v` and `yosys.log` to `build/v4862_soc_oss/`. It stops after synthesis. Omit `-OssCad` for Gowin place and route and bitstream generation. Thanks to [@tansiret](https://github.com/tansiret) for proposing the open-source FPGA flow in [PR #1](https://github.com/stonechs/TinyVexRiscv/pull/1). See the [simulation commands and results](docs/oss_fpga.md).

## Source and credits

[V4.8.62 source](https://github.com/stonechs/TinyVexRiscv/tree/V4.8.62) · [CPU and SoC](src/area/scala) · [Board RTL and constraints](src/board/tangnano4k/rtl) · [JTAG loader](src/board/tangnano4k/rtl/jtag_user1_word_loader_sync_ip.v) · [Build and test scripts](script/release_v4862)

The V4.8.58 design guide is available in [English](docs/v4_reports/cpu_design_v4858.en.md) and [Chinese](docs/v4_reports/cpu_design_v4858.md). See the [DSP sharing report](docs/v4_reports/official_v4860.md) for subsequent changes to the arithmetic datapath.

Area builds on the Murax reference design from [SpinalHDL/VexRiscv at baf7dc82](https://github.com/SpinalHDL/VexRiscv/tree/baf7dc82f855eddaf5b0a20a6802c526f127e38a). Thanks to the SpinalHDL and VexRiscv contributors for the processor framework and SoC example.

[Upstream snapshot](src/upstream/vexriscv/UPSTREAM.md) · [VexRiscv MIT license](src/upstream/vexriscv/LICENSE) · [GoWinJtagLoader license](src/board/tangnano4k/rtl/GoWinJtagLoader-LICENSE.txt)
