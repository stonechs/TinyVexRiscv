# Murax Tang Nano 4K · Area

[中文](README.md) | **English**

**A RISC-V SoC balancing FPGA area and performance on Gowin Tang Nano 4K.**

The Area configuration builds on Murax and retains CSR support, a return address stack and two forwarding paths. V4.8.57 combines store and JTAG write selection and improves load data selection while retaining these features.

[Download V4.8.57](https://github.com/stonechs/VexRiscv/releases/tag/V4.8.57) · [Deliverables](dist/V4.8.57/README.md) · [Version report](docs/official_v4857.md) · [Regression record](docs/regression_v4857.json)

## FPGA resources

$$
\color{red}{\Huge\mathbf{493}}\;\text{CPU LUT}
\qquad
\color{red}{\Huge\mathbf{699}}\;\text{SoC LUT}
$$

$$
\color{red}{\Huge\mathbf{27.086}}\;\text{MHz Fmax}
$$

| Resource | CPU | Full SoC |
|---|---:|---:|
| LUT | 493 | 699 |
| FF | 102 | 231 |
| ALU | 42 | 77 |
| CLS | — | 545 |
| DSP | — | 2 |
| BSRAM | — | 8 |

CPU figures come from synthesis and full SoC figures from place and route. The target device is GW1NSR-LV4CQN48PC6/I5, with placement and routing options both set to 2. The board clock is 27 MHz. MUX2_LUT5 and MUX2_LUT6 are counted separately.

## Performance and board validation

| Metric | V4.8.57 |
|---|---:|
| CoreMark/MHz | 3.8445 |
| CoreMark at 27 MHz | 103.80 |
| Dhrystone DMIPS/MHz | 1.4893 |
| DMIPS at 27 MHz | 40.21 |

Tang Nano 4K testing passed FPGA SRAM verification and JTAG firmware write/readback. CoreMark took 260,113 cycles and 100 Dhrystone iterations took 38,215 cycles. The 27 MHz scores are calculated from the measured cycle counts.

## Features

- CSR support, return address stack and two forwarding paths
- Hardware multiplication and shifts
- Separate instruction and data RAM with JTAG loading
- GPIO and a 32-bit timer
- V4.8.57 retains the existing pipeline stages and firmware interface

## Download and build

Download the complete project from the [V4.8.57 release](https://github.com/stonechs/VexRiscv/releases/tag/V4.8.57) or use the [dist/V4.8.57 deliverables](dist/V4.8.57/README.md). The directory includes the Gowin project, bitstream, initialization files, firmware and JTAG tools.

Run from the repository root

```powershell
./build.ps1 -V4857
python -B script/release_v4857/test.py
```

See the [environment record](docs/environment.md) for build and test tools.

## Source and history

- [CPU and SoC Scala sources](src/area/scala)
- [Board RTL](src/board/tangnano4k)
- [Historical resource and performance comparisons](docs/area_performance.md)
- [Earlier release notes in Chinese](README-history.md)
