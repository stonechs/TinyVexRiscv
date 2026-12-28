# Murax Tang Nano 4K · Area

[中文](README.md) | **English**

**A RISC-V SoC balancing FPGA area and performance on Gowin Tang Nano 4K.**

V4.8.59 uses two parallel Gowin MULTALU36X18 macros. Their internal registers hold the EX/MEM result. A new multiply can start every cycle, with forwarding to both source operands. The integer adder, CSR support and return address stack are unchanged.

[Deliverables](dist/V4.8.59/README.md) · [Version report](docs/v4_reports/official_v4859.md) · [V4.8.58](docs/v4_reports/official_v4858.md)

## FPGA resources

$$
\color{red}{\Huge\mathbf{489}}\;\text{CPU LUT}
\qquad
\color{red}{\Huge\mathbf{695}}\;\text{SoC LUT}
$$

$$
\color{red}{\Huge\mathbf{27.649}}\;\text{MHz Fmax}
$$

| Resource | CPU | Full SoC |
|---|---:|---:|
| LUT | 489 | 695 |
| FF | 102 | 231 |
| ALU | 42 | 77 |
| CLS | — | 551 |
| DSP | — | 2 |
| BSRAM | — | 8 |

CPU figures come from synthesis and full SoC figures from place and route. The target device is GW1NSR-LV4CQN48PC6/I5, with placement and routing options both set to 2. The board clock is 27 MHz. MUX2_LUT5 and MUX2_LUT6 are counted separately.

## Performance and board validation

| Metric | V4.8.59 |
|---|---:|
| CoreMark/MHz | 3.8445 |
| CoreMark at 27 MHz | 103.80 |
| Dhrystone DMIPS/MHz | 1.4893 |
| DMIPS at 27 MHz | 40.21 |

RTL simulation took 260,113 cycles for CoreMark and 38,215 cycles for 100 Dhrystone iterations. The 27 MHz scores use these cycle counts. V4.8.59 has not been tested on hardware. The earlier V4.8.57 passed SRAM verification and JTAG write/readback on the board.

## Features

- CSR support, return address stack and two forwarding paths
- Hardware multiplication and shifts
- Separate instruction and data RAM with JTAG loading
- GPIO and a 32-bit timer
- V4.8.59 retains the existing pipeline stages and firmware interface

## Download and build

The [dist/V4.8.59 directory](dist/V4.8.59/README.md) includes the Gowin project, bitstream, initialization files, firmware and JTAG tools.

Run from the repository root

```powershell
./build.ps1 -V4859
python -B script/release_v4859/test.py
```

See the [environment record](docs/environment.md) for build and test tools.

### Explicit MUX2_LUT5 and MUX2_LUT6

The default build instantiates both Gowin primitives in the CPU and SoC and writes to `build/v4859_soc`. Use the following command to replace both with ordinary SpinalHDL `Mux` expressions and write to `build/v4859_inferred`.

```powershell
./build.ps1 -V4859 -DisableExplicitMuxLut
```

Append `-GenerateOnly` for RTL only. The eighth argument to `GenerateArea`, `useExplicitMuxLut`, defaults to `true`. Synthesis may still infer dedicated multiplexers. The comparison below covers V4.8.58. The inferred V4.8.59 build has not been measured. [Comparison](docs/v4_reports/official_v4858.md#专用选择器开关对照)

## Source and history

- V4.8.58 Processor and SoC Design Guide · [English](docs/v4_reports/cpu_design_v4858.en.md) · [English PDF](docs/cpu_design_v4858.en.pdf) · [中文](docs/v4_reports/cpu_design_v4858.md) · [中文 PDF](docs/cpu_design_v4858.pdf)
- [CPU and SoC Scala sources](src/area/scala)
- [Board RTL](src/board/tangnano4k)
- [Historical resource and performance comparisons](docs/benchmark_reports/area_performance.md)
