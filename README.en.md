# Murax Tang Nano 4K · Area

[中文](README.md) | **English**

**A RISC-V SoC balancing FPGA area and performance on Gowin Tang Nano 4K.**

V4.8.62 keeps the shared PC adder, adds one ALU cell for carry injection and simplifies the selection of RS1 bit 11. The SoC still uses **693 LUTs and 231 FFs**. Post-route Fmax rose from 25.608 MHz to **27.007 MHz**. Setup and hold checks pass at 27 MHz with only 0.010 ns of setup slack. Hardware validation is pending.

**[Download V4.8.62 for Tang Nano 4K (ZIP)](https://github.com/stonechs/TinyVexRiscv/releases/download/V4.8.62/MuraxV4.8.62.zip)** · [Bitstream](https://github.com/stonechs/TinyVexRiscv/releases/download/V4.8.62/MuraxV4.8.62.fs) · [SHA-256](https://github.com/stonechs/TinyVexRiscv/releases/download/V4.8.62/SHA256SUMS.txt) · [Release notes](https://github.com/stonechs/TinyVexRiscv/releases/tag/V4.8.62)

[Deliverables](dist/V4.8.62/README.md) · [Version report](docs/v4_reports/official_v4862.md) · [V4.8.61](docs/v4_reports/official_v4861.md)

## FPGA resources

$$
\color{red}{\Huge\mathbf{487}}\;\text{CPU LUT}
\qquad
\color{red}{\Huge\mathbf{693}}\;\text{SoC LUT}
$$

$$
\color{red}{\Huge\mathbf{27.007}}\;\text{MHz Fmax}
$$

| Resource | CPU | Full SoC |
|---|---:|---:|
| LUT | 487 | 693 |
| FF | 102 | 231 |
| ALU | 11 | 44 |
| CLS | — | 549 |
| DSP | — | 2 |
| BSRAM | — | 8 |

CPU figures come from synthesis and full SoC figures from place and route. The target device is GW1NSR-LV4CQN48PC6/I5, with placement option 2 and routing option 2. The board clock is 27 MHz. MUX2_LUT5 and MUX2_LUT6 are counted separately.

## Performance and board validation

| Metric | V4.8.62 |
|---|---:|
| CoreMark/MHz | 3.8445 |
| CoreMark at 27 MHz (estimate) | 103.80 |
| CoreMark at Fmax (estimate) | 103.83 |
| Dhrystone DMIPS/MHz | 1.4893 |
| DMIPS at Fmax (estimate) | 40.22 |

RTL simulation took 260,113 cycles for CoreMark and 38,215 cycles for 100 Dhrystone iterations. The estimates use those cycle counts at the indicated frequencies. V4.8.62 has not been tested on hardware. The earlier V4.8.57 passed SRAM verification and JTAG write/readback on the board.

## Features

- CSR support, return address stack and two forwarding paths
- Hardware multiplication and shifts
- Separate instruction and data RAM with JTAG loading
- GPIO and a 32-bit timer
- V4.8.62 retains the existing pipeline stages and firmware interface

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

Append `-GenerateOnly` for RTL only. The eighth argument to `GenerateArea`, `useExplicitMuxLut`, defaults to `true`. Synthesis may still infer dedicated multiplexers. The comparison below covers V4.8.58. The inferred V4.8.62 build has not been measured. [Comparison](docs/v4_reports/official_v4858.md#专用选择器开关对照)

## Source and history

- V4.8.58 Processor and SoC Design Guide · [English](docs/v4_reports/cpu_design_v4858.en.md) · [English PDF](docs/cpu_design_v4858.en.pdf) · [中文](docs/v4_reports/cpu_design_v4858.md) · [中文 PDF](docs/cpu_design_v4858.pdf)
- [CPU and SoC Scala sources](src/area/scala)
- [Board RTL](src/board/tangnano4k)
- [Historical resource and performance comparisons](docs/benchmark_reports/area_performance.md)
