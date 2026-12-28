# Fazy

[中文](README.md) | **English**

**An ultra-compact RISC-V CPU for FPGAs.**

Fazy brings hardware multiplication and shifts to a small, single-clock RISC-V core. The V5.0.33 default configuration uses 280 CPU LUT4 equivalents on Gowin Tang Nano 4K.

[![Release](https://img.shields.io/github/v/release/stonechs/VexRiscv?include_prereleases&label=Fazy)](https://github.com/stonechs/VexRiscv/releases/tag/fazy-v5.0.33)
[Download Fazy V5.0.33](https://github.com/stonechs/VexRiscv/releases/tag/fazy-v5.0.33) · [Version report](docs/fazy_v5.0.33.md) · [Build data](docs/fazy_reports/v5033.json)

## FPGA resource highlights

$$
\color{red}{\Huge\mathbf{280}}\;\text{CPU LUT4 equiv.}
\qquad
\color{red}{\Huge\mathbf{477}}\;\text{SoC LUT4 equiv.}
$$

$$
\color{red}{\Huge\mathbf{30.407}}\;\text{MHz Fmax}
$$

Measured after Gowin synthesis and place and route on GW1NSR-LV4CQN48PC6/I5. The default board clock is 27 MHz. Fmax comes from a single static timing run. Gowin LUT totals include LUT1 through LUT4 cells, each counted as one LUT. Dedicated MUX2_LUT5 and MUX2_LUT6 primitives are reported separately in the netlist.

| Resource | CPU | Full SoC |
|---|---:|---:|
| LUT4 equivalents | 280 | 477 |
| FF | 66 | 196 |
| ALU | 43 | 79 |
| CLS | — | 419 |
| DSP macros | 2 | 2 |
| BSRAM | — | 8 |

## Benchmark highlights

$$
\color{red}{\Huge\mathbf{2.898064}}\;\text{CoreMark/MHz}
\qquad
\color{red}{\Huge\mathbf{1.190296}}\;\text{DMIPS/MHz}
\qquad
\color{red}{\Huge\mathbf{78.25}}\;\text{CoreMark at 27 MHz}
\qquad
\color{red}{\Huge\mathbf{32.14}}\;\text{DMIPS at 27 MHz}
$$

## Performance

| Metric | V5.0.33 |
|---|---:|
| CoreMark/MHz | 2.898064 |
| CoreMark at 27 MHz | 78.25 |
| Dhrystone DMIPS/MHz | 1.190296 |
| Dhrystone at 27 MHz | 32.14 DMIPS |

V5.0.33 shares JTAG loader address selection across instruction and data RAM. The default and IRQ builds place two `MULTALU36X18` macros in one DSP block. They retain EX/MEM overlap, RAW interlocks and high/low word selection. Simulations take 345,058 cycles for CoreMark and 47,816 cycles for 100 Dhrystone iterations, matching V5.0.31.

## Board validation

V5.0.33 has not been tested on hardware. The V5.0.29 default build passed FPGA SRAM verification and JTAG firmware write/readback on Tang Nano 4K. At 27 MHz, 345,058 CoreMark cycles correspond to 78.25 CoreMark and 47,816 cycles for 100 Dhrystone iterations correspond to 32.14 DMIPS. The IRQ build has not been tested on the board.

## Features

- Hardware multiplication and shifts using FPGA DSP resources
- Single-clock operation with synchronous register file and load handling
- Separate instruction and data RAM, with JTAG loading
- GPIO and a 32-bit timer
- Optional level-sensitive interrupt and MRET support
- Default and IRQ Gowin projects included in the release

The default configuration disables bounds checking. Out-of-range addresses can alias memory. IRQ inputs must remain asserted until accepted.

## Get the release

Download the default or IRQ ZIP from [Fazy V5.0.33](https://github.com/stonechs/VexRiscv/releases/tag/fazy-v5.0.33). Each archive includes the Gowin project, bitstream, RTL, firmware and host tools. Verify the archives using the release SHA256SUMS.txt.

## Build from source

Use Java 17, the pinned SBT and SpinalHDL toolchain, and Gowin EDA 1.9.11.03 Education. The build script uses the pinned VexRiscv upstream revision and writes outputs under build/.

```powershell
./script/release_fazy/build.ps1 -Version 5.0.33
./script/release_fazy/build.ps1 -Version 5.0.33 -InterruptEnable 1
python -B script/release_fazy/test_dsp.py --version 5.0.33
python -B script/release_fazy/benchmark.py build/v5033_socdsp0_soc
```

Use `-ExplicitMux2 0` to infer muxes and `--explicit-mux2 0` to test that build. The default build uses ExplicitMux2=1, SocDsp=0, DspOutputReg=1, TimerBits=32 and BoundsCheck=0. See [the version report](docs/fazy_v5.0.33.md) for configuration options and comparisons.

## Source and history

- [CPU and SoC Scala sources](src/fazy/scala)
- [Board RTL](src/board/tangnano4k/rtl)
- [V5 development summary](docs/fazy_area_summary.md)
- [Historical README and V4 documentation](https://github.com/stonechs/VexRiscv/blob/1446d896/README-legacy.md)

Fazy V5 releases are published from the `fazy` branch using `fazy-v5.0.x` tags.
