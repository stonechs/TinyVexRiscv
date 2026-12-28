# Atto V7.0.4

[中文](README.md) | **English**

Atto is a compact RISC-V CPU for the Tang Nano 4K. V7.0.4 shares the multiplier DSP with 32-bit addition, subtraction and ordered comparisons. A 13-bit carry chain handles instruction fetch and the low bits of data addresses. The CPU uses 19 fewer ALUs and 20 more LUTs than V7.0.3. The complete design uses seven more CLS.

[Version history](docs/project_status.md) · [Measurements and verification](EXPERIMENT.md)

## Default configuration

| Resource | CPU | Complete design |
|---|---:|---:|
| LUTs | 298 | 506 |
| ALUs | 13 | 48 |
| Flip-flops | 49 | 179 |
| BSRAMs | 2 | 8 |
| DSPs | 1 | 1 |
| CLS | — | 443 |

CPU figures come from synthesis. The routed design reaches 29.823 MHz at a target clock of 27 MHz.

EX and MEM run in separate cycles. Multiplication, shifts, addition and subtraction share one MULTALU36X18. BEQ/BNE and unlinked JAL/JALR retain early EX fetch. Ordered branches use the registered comparison result in MEM. The SoC includes separate instruction and data RAM, a JTAG loader, GPIO, a 32-bit timer and optional level-sensitive interrupts with MRET. Bounds checks are disabled by default, so addresses can alias memory. Hold IRQ high until accepted.

Short Verilator runs took 523,099 cycles for CoreMark and 74,228 cycles for 100 Dhrystone iterations. At 27 MHz this corresponds to 51.62 CoreMark and 20.70 DMIPS. V7.0.4 has not been tested on hardware or published remotely.

## Build and test

Run these commands from the `atto` worktree. V7.0.4 keeps the existing `src/fazy` and `script/release_fazy` paths and writes to `build/v704_*`. See the [toolchain notes](docs/environment.md).

```powershell
./script/release_fazy/build.ps1 -Version 7.0.4
python -B script/release_fazy/test_dsp.py --version 7.0.4
python -B tests/fazy/atto_ex_redirect.py build/v704_socdsp0_soc
python -B script/release_fazy/benchmark.py build/v704_socdsp0_soc
python -B script/release_fazy/package_atto.py --version 7.0.4
```

[CPU and SoC sources](src/fazy/scala) · [Board RTL](src/board/tangnano4k/rtl) · [V5 history](docs/fazy_area_summary.md)

Packaging creates the [project archive](dist/V7.0.4/release/AttoV7.0.4.zip) and [bitstream](dist/V7.0.4/release/AttoV7.0.4.fs) locally. The local version tag is `atto-v7.0.4`.
