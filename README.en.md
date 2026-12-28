# Atto V7.0.10

[中文](README.md) | **English**

Atto is a compact RISC-V CPU for the Tang Nano 4K. V7.0.10 simplifies PC selection and shift decoding. Loads select the byte lane directly from the registered DSP result. Compared with V7.0.9, the CPU saves 3 LUTs and the complete design saves 5 LUTs and 5 CLS. Fmax rises by 1.371 MHz.

[Version history](docs/project_status.md) · [Measurements and verification](EXPERIMENT.md)

## Default configuration

| Resource | CPU | Complete design |
|---|---:|---:|
| LUTs | 258 | 464 |
| ALUs | 13 | 48 |
| Flip-flops | 34 | 163 |
| BSRAMs | 2 | 8 |
| DSPs | 1 | 1 |
| CLS | — | 501 |

CPU figures come from synthesis. The routed design reaches 29.972 MHz at a target clock of 27 MHz. Setup and hold margins are 3.006 ns and 0.408 ns, respectively.

EX and MEM run in separate cycles. Multiplication, shifts, addition and subtraction share one MULTALU36X18. BEQ/BNE and unlinked JAL/JALR retain early EX fetch. Ordered branches use the registered comparison result in MEM. The SoC includes separate instruction and data RAM, a JTAG loader, GPIO, a 32-bit timer and optional level-sensitive interrupts with MRET. Bounds checks are disabled by default, so addresses can alias memory. Hold IRQ high until accepted.

Short Verilator runs took 523,099 cycles for CoreMark and 74,228 cycles for 100 Dhrystone iterations. At 27 MHz this corresponds to 51.62 CoreMark and 20.70 DMIPS. V7.0.10 has not been tested on hardware or published remotely.

## Build and test

Run these commands from the `atto` worktree. V7.0.10 keeps the existing `src/fazy` and `script/release_fazy` paths and writes to `build/v7010_*`. See the [toolchain notes](docs/environment.md).

```powershell
./script/release_fazy/build.ps1 -Version 7.0.10
python -B script/release_fazy/test_dsp.py --version 7.0.10
python -B tests/fazy/atto_ex_redirect.py build/v7010_socdsp0_soc
python -B script/release_fazy/benchmark.py build/v7010_socdsp0_soc
python -B script/release_fazy/package_atto.py --version 7.0.10
```

[CPU and SoC sources](src/fazy/scala) · [Board RTL](src/board/tangnano4k/rtl) · [V5 history](docs/fazy_area_summary.md)

Packaging creates the [project archive](dist/V7.0.10/release/AttoV7.0.10.zip) and [bitstream](dist/V7.0.10/release/AttoV7.0.10.fs) locally. The local version tag is `atto-v7.0.10`.
