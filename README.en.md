# Atto V7.1.3

[中文](README.md) | **English** | [Version history](docs/project_status.md) | [Measurements](EXPERIMENT.md)

V7.1.3 shares the borrow from the low two shift bits across the right-shift factor decoder and reduces the DSP preload from 29 to 24 bits. It retains the two-cycle execution schedule and falling-edge fetch from V7.1.2. The earlier overlapping pipeline is available at `atto-v7.1.0`.

## Default design

- Tang Nano 4K, RV32I + Zmmul. Integer division and remainder run in software.
- Each ordinary instruction occupies EX and MEM for one cycle each. The next instruction enters EX when MEM retires. Bus stalls extend the active stage.
- On the falling edge of MEM, the register file writes back using the current instruction RAM output as the RAM reads the next PC. The two halves of one physical DSP block implement arithmetic, multiplication and shifts. The upper half also holds 24 bits for EX. Its high-bit multiplexers also select the five low immediate bits and the five-bit second read address during preload.
- 8 KiB instruction RAM, 4 KiB data RAM, GPIO, a 32-bit timer and JTAG loading and status readout. Interrupts and bounds checks are disabled by default. Out-of-range addresses may alias valid memory.

## Resources and performance

| Resource | CPU | SoC |
|---|---:|---:|
| LUT | 298 | 495 |
| MUX5 / MUX6 | 117 / 27 | 159 / 43 |
| MUX | 144 | 202 |
| ALU | 11 | 45 |
| LUT+MUX+ALU | 453 | 742 |
| FF | 15 | 146 |
| BSRAM | 2 | 8 |
| DSP macros | 2 | 2 |
| CLS | — | 377 |

CPU LUT, FF and ALU counts come from the `system_cpu` synthesis hierarchy. SoC counts and all MUX counts come from place and route. Setup and hold slack at 27 MHz are 4.833 ns and 0.708 ns. Fmax is **31.051 MHz**. Compared with V7.1.2, the CPU uses eight fewer LUTs and five fewer MUX5 cells. The SoC uses one fewer CLS.

Verilator short runs took 501,763 cycles for CoreMark and 72,427 cycles for 100 Dhrystone iterations. At 27 MHz these correspond to **53.81 CoreMark and 21.22 DMIPS**, matching V7.1.2 at the same clock rate. Hardware testing is pending.

## Build and test

Use the source at `atto-v7.1.3` and run the following from the worktree root after setting up the [toolchain](docs/environment.md). The version argument selects the build profile and output directory. V7.1 uses Fazy's `-ExplicitMux2` switch, which defaults to 1. The earlier `-WideMuxMode` switch applies to V7.0.13.

```powershell
./script/release_fazy/build.ps1 -Version 7.1.3 -Gowin (Get-Command gw_sh.exe).Source
$d = 'build/v713_socdsp0_soc'
python -B script/release_fazy/test_dsp.py --version 7.1.3
python -B tests/jtag/test_sync_ack.py $d
python -B script/release_fazy/benchmark.py $d
python -B script/release_fazy/package_atto.py --version 7.1.3
```

The default build goes to `build/v713_socdsp0_soc/`. Packaging generates a local [project archive](dist/V7.1.3/release/AttoV7.1.3.zip), [bitstream](dist/V7.1.3/release/AttoV7.1.3.fs) and [checksum manifest](dist/V7.1.3/release/SHA256SUMS.txt). Use a fresh directory for rebuilds. Earlier releases remain in their own version directories.

[CPU and SoC sources](src/fazy/scala) · [Board RTL](src/board/tangnano4k/rtl) · [Documentation](docs/README.md)
