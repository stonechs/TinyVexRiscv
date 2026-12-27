# Fazy

[中文](README.md) | **English**

**An ultra-compact RISC-V CPU for FPGAs.**

Fazy brings hardware multiplication and shifts to a small, single-clock RISC-V core. The V5.0.30 default configuration uses 272 CPU LUT4 equivalents on Gowin Tang Nano 4K.

[![Release](https://img.shields.io/github/v/release/stonechs/VexRiscv?include_prereleases&label=Fazy)](https://github.com/stonechs/VexRiscv/releases/tag/fazy-v5.0.29)
[Download Fazy V5.0.29](https://github.com/stonechs/VexRiscv/releases/tag/fazy-v5.0.29) · [V5.0.30 integration and verification](docs/fazy_v5.0.30.md)

## FPGA resource highlights

$$
\color{red}{\Huge\mathbf{272}}\;\text{CPU LUT4 equiv.}
\qquad
\color{red}{\Huge\mathbf{474}}\;\text{SoC LUT4 equiv.}
$$

$$
\color{red}{\Huge\mathbf{29.615}}\;\text{MHz Fmax}
$$

Measured after Gowin synthesis and place and route on GW1NSR-LV4CQN48PC6/I5. The default board clock is 27 MHz. Fmax comes from a single static timing run. Gowin LUT totals include LUT1 through LUT4 cells, each counted as one LUT. Dedicated MUX2_LUT5 and MUX2_LUT6 primitives are reported separately in the netlist.

| Resource | CPU | Full SoC |
|---|---:|---:|
| LUT4 equivalents | 272 | 474 |
| FF | 59 | 189 |
| ALU | 32 | 67 |
| CLS | — | 414 |
| DSP | — | 1 |
| BSRAM | — | 8 |

## Benchmark highlights

$$
\color{red}{\Huge\mathbf{1.820847}}\;\text{CoreMark/MHz}
\qquad
\color{red}{\Huge\mathbf{0.734124}}\;\text{DMIPS/MHz}
\qquad
\color{red}{\Huge\mathbf{49.16}}\;\text{CoreMark at 27 MHz}
\qquad
\color{red}{\Huge\mathbf{19.82}}\;\text{DMIPS at 27 MHz}
$$

## Performance

| Metric | V5.0.30 |
|---|---:|
| CoreMark/MHz | 1.820847 |
| CoreMark at 27 MHz | 49.16 |
| Dhrystone DMIPS/MHz | 0.734124 |
| Dhrystone at 27 MHz | 19.82 DMIPS |

The V5.0.30 RTL simulation took 549,195 cycles for the CoreMark short run and 77,528 cycles for 100 Dhrystone iterations. Scores at 27 MHz are projections. EX and MEM run in separate cycles. A single DSP macro handles multiplication and shifts, with all left shifts completing in one EX cycle.

## Board validation

V5.0.30 has not been tested on hardware. The released V5.0.29 default build passed FPGA SRAM verification and JTAG firmware write/readback on Tang Nano 4K. Its board results were 345,058 CoreMark cycles and 47,816 cycles for 100 Dhrystone iterations.

## Features

- Hardware multiplication and shifts using FPGA DSP resources
- Single-clock operation with synchronous register file and load handling
- Separate instruction and data RAM, with JTAG loading
- GPIO and a 32-bit timer
- Optional level-sensitive interrupt and MRET support
- Default and IRQ Gowin projects included in the release

The default configuration disables bounds checking. Out-of-range addresses can alias memory. IRQ inputs must remain asserted until accepted. Both V5.0.30 configurations meet the 27 MHz timing constraint.

## Get the release

The current source is V5.0.30. Download the previous default or IRQ ZIP from [Fazy V5.0.29](https://github.com/stonechs/VexRiscv/releases/tag/fazy-v5.0.29). Each archive includes the Gowin project, bitstream, RTL, firmware and host tools. Verify the archives using the release SHA256SUMS.txt.

## Build from source

Use Java 17, the pinned SBT and SpinalHDL toolchain, and Gowin EDA 1.9.11.03 Education. The build script uses the pinned VexRiscv upstream revision and writes outputs under build/.

```powershell
./script/release_fazy/build.ps1 -Version 5.0.30
./script/release_fazy/build.ps1 -Version 5.0.30 -InterruptEnable 1
python -B script/release_fazy/test_dsp.py --version 5.0.30
python -B script/release_fazy/benchmark.py build/v5030_socdsp0_soc
```

The default build uses SocDsp=0, DspOutputReg=1, TimerBits=32 and BoundsCheck=0. See [the version report](docs/fazy_v5.0.30.md) for configuration options and comparisons.

## Source and history

- [CPU and SoC Scala sources](src/fazy/scala)
- [Board RTL](src/board/tangnano4k/rtl)
- [V5 development summary](docs/fazy_area_summary.md)
- [Historical README and V4 documentation](https://github.com/stonechs/VexRiscv/blob/1446d896/README-legacy.md)

Fazy V5 releases are published from the `fazy` branch using `fazy-v5.0.x` tags.
