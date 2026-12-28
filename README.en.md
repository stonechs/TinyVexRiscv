# Atto V7.0.11

[中文](README.md) | **English**

Atto is a compact RISC-V CPU for the Tang Nano 4K. V7.0.11 shares the low-byte selectors between DSP feedback and writeback, keeping load sign extension off the low byte. Compared with V7.0.10, the CPU uses 5 fewer LUTs. The complete design uses 2 fewer LUTs and 18 more CLS. Fmax rises by 0.159 MHz.

[Version history](docs/project_status.md) · [Measurements and verification](EXPERIMENT.md)

## Default configuration

| Resource | CPU | Complete design |
|---|---:|---:|
| LUTs | 253 | 462 |
| ALUs | 13 | 48 |
| Flip-flops | 34 | 163 |
| BSRAMs | 2 | 8 |
| DSPs | 1 | 1 |
| CLS | — | 519 |

CPU figures come from synthesis. The routed design reaches 30.131 MHz at a target clock of 27 MHz. Setup and hold margins are 2.283 ns and 0.411 ns, respectively.

EX and MEM run in separate cycles. Multiplication, shifts, addition and subtraction share one MULTALU36X18. BEQ/BNE and unlinked JAL/JALR retain early EX fetch. Ordered branches use the registered comparison result in MEM. The SoC includes separate instruction and data RAM, a JTAG loader, GPIO, a 32-bit timer and optional level-sensitive interrupts with MRET. Bounds checks are disabled by default, so addresses can alias memory. Hold IRQ high until accepted.

On the Tang Nano 4K, V7.0.11 completed the short CoreMark run in 523,099 cycles and 100 Dhrystone iterations in 74,228 cycles. Both counts match Verilator. At 27 MHz these results correspond to 51.62 CoreMark and 20.70 DMIPS. This version has not been published remotely.

## Build and test

Run these commands from the `atto` worktree. V7.0.11 keeps the existing `src/fazy` and `script/release_fazy` paths and writes to `build/v7011_*`. See the [toolchain notes](docs/environment.md).

```powershell
./script/release_fazy/build.ps1 -Version 7.0.11
python -B script/release_fazy/test_dsp.py --version 7.0.11
python -B tests/fazy/atto_ex_redirect.py build/v7011_socdsp0_soc
python -B tests/fazy/atto_dsp_window.py build/v7011_socdsp0_soc --routed --feedback-mux
python -B script/release_fazy/benchmark.py build/v7011_socdsp0_soc
python -B script/release_fazy/package_atto.py --version 7.0.11
```

[CPU and SoC sources](src/fazy/scala) · [Board RTL](src/board/tangnano4k/rtl) · [V5 history](docs/fazy_reports/fazy_area_summary.md)

Packaging creates the [project archive](dist/V7.0.11/release/AttoV7.0.11.zip) and [bitstream](dist/V7.0.11/release/AttoV7.0.11.fs) locally. The local version tag is `atto-v7.0.11`.
