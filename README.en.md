# Atto V7.0.6

[中文](README.md) | **English**

Atto is a compact RISC-V CPU for the Tang Nano 4K. V7.0.6 shares the bitwise logic outputs with the DSP input selectors and keeps 15 instruction bits in the DSP. Compared with V7.0.5, the CPU uses 25 fewer LUTs. The complete design saves 28 LUTs and two CLS.

[Version history](docs/project_status.md) · [Measurements and verification](EXPERIMENT.md)

## Default configuration

| Resource | CPU | Complete design |
|---|---:|---:|
| LUTs | 299 | 505 |
| ALUs | 13 | 48 |
| Flip-flops | 34 | 164 |
| BSRAMs | 2 | 8 |
| DSPs | 1 | 1 |
| CLS | — | 450 |

CPU figures come from synthesis. The routed design reaches 28.039 MHz at a target clock of 27 MHz. Setup and hold margins are 0.686 ns and 0.408 ns, respectively.

EX and MEM run in separate cycles. Multiplication, shifts, addition and subtraction share one MULTALU36X18. BEQ/BNE and unlinked JAL/JALR retain early EX fetch. Ordered branches use the registered comparison result in MEM. The SoC includes separate instruction and data RAM, a JTAG loader, GPIO, a 32-bit timer and optional level-sensitive interrupts with MRET. Bounds checks are disabled by default, so addresses can alias memory. Hold IRQ high until accepted.

Short Verilator runs took 523,099 cycles for CoreMark and 74,228 cycles for 100 Dhrystone iterations. At 27 MHz this corresponds to 51.62 CoreMark and 20.70 DMIPS. V7.0.6 has not been tested on hardware or published remotely.

## Build and test

Run these commands from the `atto` worktree. V7.0.6 keeps the existing `src/fazy` and `script/release_fazy` paths and writes to `build/v706_*`. See the [toolchain notes](docs/environment.md).

```powershell
./script/release_fazy/build.ps1 -Version 7.0.6
python -B script/release_fazy/test_dsp.py --version 7.0.6
python -B tests/fazy/atto_ex_redirect.py build/v706_socdsp0_soc
python -B script/release_fazy/benchmark.py build/v706_socdsp0_soc
python -B script/release_fazy/package_atto.py --version 7.0.6
```

[CPU and SoC sources](src/fazy/scala) · [Board RTL](src/board/tangnano4k/rtl) · [V5 history](docs/fazy_area_summary.md)

Packaging creates the [project archive](dist/V7.0.6/release/AttoV7.0.6.zip) and [bitstream](dist/V7.0.6/release/AttoV7.0.6.fs) locally. The local version tag is `atto-v7.0.6`.
