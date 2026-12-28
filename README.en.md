# Atto V7.0.0

[中文](README.md) | **English**

Atto is a compact RISC-V CPU for the Tang Nano 4K. V7.0.0 builds on [Fazy V5.0.30](docs/fazy_v5.0.30.md) and incorporates the [multiply, shift and JTAG mux changes](docs/experiments/fazy-v5030-mux.md). The default configuration uses **254 CPU LUTs** and **450 LUTs for the complete design**.

[Version report](docs/atto_v7.0.0.md) · [Resource counts, timing and bitstream hashes](docs/atto_reports/v700.json)

## Default configuration

| Resource | CPU | Complete design |
|---|---:|---:|
| LUTs | 254 | 450 |
| ALUs | 32 | 67 |
| Flip-flops | 59 | 189 |
| BSRAMs | 2 | 8 |
| DSPs | 1 | 1 |
| CLS | — | 433 |

CPU figures come from synthesis. The routed design also uses 180 MUX2_LUT5 and 24 MUX2_LUT6 cells. Global Fmax is 28.084 MHz at a target clock of 27 MHz.

EX and MEM run in separate cycles. Multiplication and shifts share one MULTALU36X18. All left shifts complete in one EX cycle. The SoC includes separate instruction and data RAM, a JTAG loader, GPIO, a 32-bit timer and optional level-sensitive interrupts with MRET. Bounds checks are disabled by default, so addresses can alias memory. Hold IRQ high until accepted.

Short Verilator runs took 549,195 cycles for CoreMark and 77,528 cycles for 100 Dhrystone iterations. At 27 MHz this corresponds to 49.16 CoreMark and 19.82 DMIPS. V7.0.0 has not been tested on hardware or published remotely.

## Build and test

Run these commands from the `atto` worktree. V7.0.0 keeps the existing `src/fazy` and `script/release_fazy` paths and writes to `build/v700_*`. See the [toolchain notes](docs/environment.md).

```powershell
./script/release_fazy/build.ps1 -Version 7.0.0
./script/release_fazy/build.ps1 -Version 7.0.0 -InterruptEnable 1
python -B script/release_fazy/test_dsp.py --version 7.0.0
python -B script/release_fazy/test_dsp.py --version 7.0.0 --interrupt-enable 1
python -B script/release_fazy/benchmark.py build/v700_socdsp0_soc
```

[CPU and SoC sources](src/fazy/scala) · [Board RTL](src/board/tangnano4k/rtl) · [V5 history](docs/fazy_area_summary.md)

The local version tag is `atto-v7.0.0`.
