# Atto V7.1.0

[中文](README.md) | **English** | [Version history](docs/project_status.md) | [Measurements](EXPERIMENT.md)

## Falling-edge fetch experiment · 2026-12-28

On `exp/atto-v710-iram`, instruction RAM retains the current word through the falling writeback edge in MEM. The DSP supplies the encoded instruction in EX. The default CPU uses 15 FFs. The SoC uses 382 CLS and reaches 31.139 MHz. See [measurements and reproduction](EXPERIMENT.md). Earlier results follow.

## Serial EX and MEM experiment · 2026-12-28

On `exp/atto-v710-serial`, ordinary instructions spend one cycle each in EX and MEM. The next instruction enters EX when the previous instruction leaves MEM. The default CPU uses 29 FFs. The SoC uses 407 CLS and reaches 28.922 MHz. See the [experiment log](EXPERIMENT.md) for reproduction steps. The sections below describe the released baseline.

## Released V7.1.0 baseline

Atto V7.1 starts from Fazy V5.0.36. In V7.1.0 the `src/` and `tests/` trees match commit `f7bc1bba` on `fazy`. The previous design is available at `atto-v7.0.13`.

## Default design

- RV32I + Zmmul on Tang Nano 4K, with integer multiplication and software division and remainder.
- Three pipeline stages (ID, EX, MEM). Independent ordinary instructions can enter EX every cycle when fetch is ready. A read after write stalls until register file writeback.
- Two `MULTALU36X18` macros occupy halves A and B of one physical DSP block and implement addition, subtraction, multiplication and shifts.
- 8 KiB instruction RAM, 4 KiB data RAM, GPIO, a 32-bit timer and JTAG loading and status readout. Interrupts and bounds checks are disabled by default. Out-of-range accesses can alias valid memory.

See the [Fazy V5.0.36 design guide](docs/Fazy_cpu_design_v5036.en.pdf) and [baseline report](docs/fazy_reports/fazy_v5.0.36.md).

## Resources and performance

| Resource | CPU | SoC |
|---|---:|---:|
| LUT | 310 | 503 |
| FF | 55 | 185 |
| ALU | 11 | 45 |
| BSRAM | 2 | 8 |
| DSP macros | 2 | 2 |
| CLS | — | 418 |

CPU counts come from the `system_cpu` synthesis hierarchy. SoC counts come from the routed design. Setup and hold slack at 27 MHz are 3.060 ns and 0.411 ns. Fmax is **29.431 MHz**. Compared with the V7.0.13 default build, the SoC uses 114 fewer CLS, 49 more LUTs, 22 more FFs and 3 fewer ALUs.

Verilator short runs took 345,058 cycles for CoreMark and 47,816 cycles for 100 Dhrystone iterations. At 27 MHz these translate to **78.25 CoreMark and 32.14 DMIPS**. Hardware testing is pending.

## Build and test

Use the source at `atto-v7.1.0` and run the following from the worktree root after setting up the [toolchain](docs/environment.md). The version argument selects the build profile and output directory. V7.1 uses Fazy's `-ExplicitMux2` switch, which defaults to 1. The earlier `-WideMuxMode` switch applies to V7.0.13.

```powershell
./script/release_fazy/build.ps1 -Version 7.1.0 -Gowin (Get-Command gw_sh.exe).Source
$d = 'build/v710_socdsp0_soc'
python -B script/release_fazy/test_dsp.py --version 7.1.0
python -B tests/jtag/test_sync_ack.py $d
python -B script/release_fazy/benchmark.py $d
python -B script/release_fazy/package_atto.py --version 7.1.0
```

The default build goes to `build/v710_socdsp0_soc/`. Packaging generates a local [project archive](dist/V7.1.0/release/AttoV7.1.0.zip), [bitstream](dist/V7.1.0/release/AttoV7.1.0.fs) and [checksum manifest](dist/V7.1.0/release/SHA256SUMS.txt). Use a fresh directory for rebuilds. Earlier releases remain in their own version directories.

[CPU and SoC sources](src/fazy/scala) · [Board RTL](src/board/tangnano4k/rtl) · [Documentation](docs/README.md)
