# Atto V7.0.2

[中文](README.md) | **English**

Atto is a compact RISC-V CPU for the Tang Nano 4K. V7.0.2 fetches taken BEQ/BNE and unlinked JAL/JALR targets in EX. The default configuration uses **264 CPU LUTs** and **452 LUTs for the complete design**.

[Version history](docs/project_status.md) · [Measurements and verification](EXPERIMENT.md)

## Default configuration

| Resource | CPU | Complete design |
|---|---:|---:|
| LUTs | 264 | 452 |
| ALUs | 32 | 67 |
| Flip-flops | 58 | 188 |
| BSRAMs | 2 | 8 |
| DSPs | 1 | 1 |
| CLS | — | 436 |

CPU figures come from synthesis. The routed design reaches 29.210 MHz at a target clock of 27 MHz.

EX and MEM run in separate cycles. Multiplication and shifts share one MULTALU36X18. All left shifts complete in one EX cycle. The SoC includes separate instruction and data RAM, a JTAG loader, GPIO, a 32-bit timer and optional level-sensitive interrupts with MRET. Bounds checks are disabled by default, so addresses can alias memory. Hold IRQ high until accepted.

Short Verilator runs took 523,099 cycles for CoreMark and 74,228 cycles for 100 Dhrystone iterations. At 27 MHz this corresponds to 51.62 CoreMark and 20.70 DMIPS. V7.0.2 has not been tested on hardware or published remotely.

## Build and test

Run these commands from the `atto` worktree. V7.0.2 keeps the existing `src/fazy` and `script/release_fazy` paths and writes to `build/v702_*`. See the [toolchain notes](docs/environment.md).

```powershell
./script/release_fazy/build.ps1 -Version 7.0.2
python -B script/release_fazy/test_dsp.py --version 7.0.2
python -B tests/fazy/atto_ex_redirect.py build/v702_socdsp0_soc
python -B script/release_fazy/benchmark.py build/v702_socdsp0_soc
python -B script/release_fazy/package_atto.py --version 7.0.2
```

[CPU and SoC sources](src/fazy/scala) · [Board RTL](src/board/tangnano4k/rtl) · [V5 history](docs/fazy_area_summary.md)

The local version tag is `atto-v7.0.2`.
