# Murax Tang Nano 4K

[中文](README.md) | **English**

## Overview

Murax Tang Nano 4K V4.8.57 balances FPGA area and CPU performance. The CPU retains CSR support, a return address stack and two forwarding paths. This release combines store halfword replication with JTAG write selection and rearranges the low four load bits.

| Metric | V4.8.57 |
|---|---:|
| CPU LUT / FF / ALU | 493 / 102 / 42 |
| Full SoC LUT / FF / ALU | 699 / 231 / 77 |
| CLS / BSRAM / DSP | 545 / 8 / 2 |
| Post-route Fmax | 27.086 MHz |
| CoreMark/MHz | 3.8445 |
| Dhrystone DMIPS/MHz | 1.4893 |

Tang Nano 4K board testing confirmed 260,113 CoreMark cycles and 38,215 cycles for 100 Dhrystone iterations. FPGA SRAM verification and JTAG firmware write/readback passed. At 27 MHz these results correspond to 103.80 CoreMark and 40.21 DMIPS. The reported Fmax comes from static timing analysis.

### Build and verification

```powershell
./build.ps1 -V4857
python -B script/release_v4857/test.py
```

See the [release deliverables](dist/V4.8.57/README.md), [version report](docs/official_v4857.md) and [regression record](docs/regression_v4857.json). Earlier versions are documented in the [Chinese README](README.md).
