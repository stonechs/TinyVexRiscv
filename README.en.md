# Atto V7.0.13

[中文](README.md) | **English**

Atto is a compact RISC-V CPU for the Tang Nano 4K. V7.0.13 adds `WideMuxMode`. The default mode 2 generates the same RTL as V7.0.12. Mode 1 reduces total occupancy from 532 to 462 CLS, increases LUT use from 454 to 542 and lowers Fmax from 28.242 to 27.324 MHz. The release package uses mode 2. To build mode 1 from source, use the commands below.

[Version history](docs/project_status.md) · [Measurements and verification](EXPERIMENT.md)

## Default configuration

| Resource | CPU | Complete design |
|---|---:|---:|
| LUTs | 246 | 454 |
| ALUs | 13 | 48 |
| Flip-flops | 34 | 163 |
| BSRAMs | 2 | 8 |
| DSPs | 1 | 1 |
| CLS | — | 532 |

CPU figures come from synthesis. The routed design reaches 28.242 MHz at a target clock of 27 MHz. Setup and hold margins are 0.814 ns and 0.408 ns, respectively.

EX and MEM run in separate cycles. Multiplication, shifts, addition and subtraction share one MULTALU36X18. BEQ/BNE and unlinked JAL/JALR retain early EX fetch. Ordered branches use the registered comparison result in MEM. The SoC includes separate instruction and data RAM, a JTAG loader, GPIO, a 32-bit timer and optional level-sensitive interrupts with MRET. Bounds checks are disabled by default, so addresses can alias memory. Hold IRQ high until accepted.

Verilator measured 523,099 cycles for CoreMark and 74,228 cycles for 100 Dhrystone iterations, matching V7.0.12. At 27 MHz these correspond to 51.62 CoreMark and 20.70 DMIPS. V7.0.13 has not been tested on hardware.

## Build and test

Run these commands from the `atto` worktree. V7.0.13 keeps the existing `src/fazy` and `script/release_fazy` paths and writes to `build/v7013_*`. See the [toolchain notes](docs/environment.md).

```powershell
./script/release_fazy/build.ps1 -Version 7.0.13
python -B script/release_fazy/test_dsp.py --version 7.0.13
python -B tests/fazy/atto_ex_redirect.py build/v7013_socdsp0_soc
python -B tests/fazy/atto_mux.py build/v7013_socdsp0_soc
python -B tests/fazy/atto_dsp_window.py build/v7013_socdsp0_soc --routed --feedback-mux
python -B script/release_fazy/benchmark.py build/v7013_socdsp0_soc
python -B script/release_fazy/package_atto.py --version 7.0.13
```

### Mux implementation

`-WideMuxMode` controls CPU and SoC mux mapping at RTL generation time. The board's JTAG loader controls its address muxes separately. Build the modes sequentially because they share an sbt workspace.

| Mode | Mapping | CPU LUT | SoC LUT | SoC CLS | Fmax |
|---|---|---:|---:|---:|---:|
| 0 | Infer muxes from ordinary RTL | 623 | 843 | 526 | 30.971 MHz |
| 1 | Instantiate MUX2_LUT5/6 on selected paths to balance CLS and LUT usage | 337 | 542 | **462** | 27.324 MHz |
| 2 (default) | Instantiate MUX2_LUT5/6 at all `Cells.wide` sites and keep the original packaging paths | 246 | 454 | 532 | 28.242 MHz |

```powershell
./script/release_fazy/build.ps1 -Version 7.0.13 -WideMuxMode 0
python -B script/release_fazy/test_dsp.py --version 7.0.13 --wide-mux-mode 0
python -B tests/fazy/atto_ex_redirect.py build/v7013_socdsp0_mux0_soc
python -B tests/fazy/atto_mux.py build/v7013_socdsp0_mux0_soc
python -B tests/fazy/atto_dsp_window.py build/v7013_socdsp0_mux0_soc --routed

./script/release_fazy/build.ps1 -Version 7.0.13 -WideMuxMode 1
python -B script/release_fazy/test_dsp.py --version 7.0.13 --wide-mux-mode 1
python -B tests/fazy/atto_ex_redirect.py build/v7013_socdsp0_mux1_soc
python -B tests/fazy/atto_mux.py build/v7013_socdsp0_mux1_soc
python -B tests/fazy/atto_dsp_window.py build/v7013_socdsp0_mux1_soc --routed --feedback-mux
python -B script/release_fazy/benchmark.py build/v7013_socdsp0_mux1_soc
```

Use `--feedback-mux` in modes 1 and 2 to verify the direct MUX5 drivers on the DSP feedback pins. [Resource and timing comparison](EXPERIMENT.md)

[CPU and SoC sources](src/fazy/scala) · [Board RTL](src/board/tangnano4k/rtl) · [V5 history](docs/fazy_reports/fazy_area_summary.md)

Packaging creates the [project archive](dist/V7.0.13/release/AttoV7.0.13.zip) and [bitstream](dist/V7.0.13/release/AttoV7.0.13.fs) locally. The local version tag is `atto-v7.0.13`.
