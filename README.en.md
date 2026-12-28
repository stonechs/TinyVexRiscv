# Murax Tang Nano 4K · Area

[中文](README.md) | **English**

**A RISC-V SoC balancing FPGA area and performance on Gowin Tang Nano 4K.**

V4.8.61 selects the upper ten fetch PC bits with MUX2_LUT5 and MUX2_LUT6. It saves 10 LUTs and 3 CLS over V4.8.60 and keeps the same dual-DSP datapath and pipeline. **The 27 MHz build has 45 setup violations and has not been tested on hardware.**

[Deliverables](dist/V4.8.61/README.md) · [Version report](docs/v4_reports/official_v4861.md) · [V4.8.60](docs/v4_reports/official_v4860.md)

## FPGA resources

$$
\color{red}{\Huge\mathbf{487}}\;\text{CPU LUT}
\qquad
\color{red}{\Huge\mathbf{693}}\;\text{SoC LUT}
$$

$$
\color{red}{\Huge\mathbf{25.608}}\;\text{MHz Fmax}
$$

| Resource | CPU | Full SoC |
|---|---:|---:|
| LUT | 487 | 693 |
| FF | 102 | 231 |
| ALU | 10 | 43 |
| CLS | — | 540 |
| DSP | — | 2 |
| BSRAM | — | 8 |

CPU figures come from synthesis and full SoC figures from place and route. The target device is GW1NSR-LV4CQN48PC6/I5, with placement option 2 and routing option 1. The board clock is 27 MHz. MUX2_LUT5 and MUX2_LUT6 are counted separately.

## Performance and board validation

| Metric | V4.8.61 |
|---|---:|
| CoreMark/MHz | 3.8445 |
| CoreMark at Fmax (estimate) | 98.45 |
| Dhrystone DMIPS/MHz | 1.4893 |
| DMIPS at Fmax (estimate) | 38.14 |

RTL simulation took 260,113 cycles for CoreMark and 38,215 cycles for 100 Dhrystone iterations. The estimates use these cycle counts and a post-route Fmax of 25.608 MHz. V4.8.61 has not been tested on hardware. The earlier V4.8.57 passed SRAM verification and JTAG write/readback on the board.

## Features

- CSR support, return address stack and two forwarding paths
- Hardware multiplication and shifts
- Separate instruction and data RAM with JTAG loading
- GPIO and a 32-bit timer
- V4.8.61 retains the existing pipeline stages and firmware interface

## Download and build

The [dist/V4.8.61 directory](dist/V4.8.61/README.md) includes the Gowin project, bitstream, initialization files, firmware and JTAG tools.

Run from the repository root

```powershell
./build.ps1 -V4861
python -B script/release_v4861/test.py
```

See the [environment record](docs/environment.md) for build and test tools.

### Explicit MUX2_LUT5 and MUX2_LUT6

The default build instantiates both Gowin primitives in the CPU and SoC and writes to `build/v4861_soc`. Use the following command to replace both with ordinary SpinalHDL `Mux` expressions and write to `build/v4861_inferred`.

```powershell
./build.ps1 -V4861 -DisableExplicitMuxLut
```

Append `-GenerateOnly` for RTL only. The eighth argument to `GenerateArea`, `useExplicitMuxLut`, defaults to `true`. Synthesis may still infer dedicated multiplexers. The comparison below covers V4.8.58. The inferred V4.8.61 build has not been measured. [Comparison](docs/v4_reports/official_v4858.md#专用选择器开关对照)

## Source and history

- V4.8.58 Processor and SoC Design Guide · [English](docs/v4_reports/cpu_design_v4858.en.md) · [English PDF](docs/cpu_design_v4858.en.pdf) · [中文](docs/v4_reports/cpu_design_v4858.md) · [中文 PDF](docs/cpu_design_v4858.pdf)
- [CPU and SoC Scala sources](src/area/scala)
- [Board RTL](src/board/tangnano4k)
- [Historical resource and performance comparisons](docs/benchmark_reports/area_performance.md)
