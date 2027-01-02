# Atto V7.1.18

[中文](README.md) · **English** · [Verification report](EXPERIMENT.md) · [Design decisions](docs/decisions.md) · [GitHub Release V7.1.18](https://github.com/stonechs/TinyVexRiscv/releases/tag/atto-v7.1.18)

Atto is an **RV32I + Zmmul** processor for small FPGAs. It alternates execution (EX) and memory access with writeback (MEM), issuing one ordinary instruction every two cycles. Addition, subtraction, multiplication and shifts share **one physical DSP block**. The CPU uses **13 fabric FFs**. Decode feeds EX and MEM directly from the held instruction RAM output. The DSP captures arithmetic results only when EX advances.

**Optional RV32C** remains off by default. With interrupts disabled, add `-Compressed` to use b300 by default (`-RvcOptimize 1`, 416 SoC CLS, 27.060 MHz). Add `-RvcOptimize 0` for the readable expansion (430 SoC CLS, 26.827 MHz, fails 27 MHz timing). b300 preserves C.NOP. Unconstrained encodings such as C.EBREAK may jump or write a register. See the [validation report](EXPERIMENT.md).

![Atto V7.1.18 default build. The CPU uses 312 LUTs, 13 FFs, 11 ALUs and 2 DSP macros. The SoC uses 327 CLS and reaches 33.250 MHz. Short simulations yield 1.992977 CoreMark/MHz and 0.785839 DMIPS/MHz.](docs/atto_reports/atto_v7.1.18_resources.svg)

At the Tang Nano 4K board clock of 27 MHz, short RTL simulations project **53.81 CoreMark and 21.22 DMIPS**. This version has not been tested on hardware.

**[RV32I + RV32C projects (ZIP)](https://github.com/stonechs/TinyVexRiscv/releases/download/atto-v7.1.18/AttoV7.1.18.zip)** · [Default RV32I bitstream](https://github.com/stonechs/TinyVexRiscv/releases/download/atto-v7.1.18/AttoV7.1.18.fs) · [RV32C b300 bitstream](https://github.com/stonechs/TinyVexRiscv/releases/download/atto-v7.1.18/AttoV7.1.18_RVC.fs) · [SHA-256](https://github.com/stonechs/TinyVexRiscv/releases/download/atto-v7.1.18/SHA256SUMS.txt)

## Choosing a branch

All four designs have decode (ID), execute (EX) and memory/writeback (MEM) stages. The issue interval is the number of cycles between independent ordinary instructions entering EX when fetch is ready and there are no stalls.

| Branch | Priority | Issue interval | Pipeline design |
|---|---|---|---|
| **atto** | Fewer fabric FFs and smaller FPGA area | 2 cycles | EX and MEM alternate. Instruction RAM and DSP registers hold the fields needed by the current instruction. |
| [fazy](https://github.com/stonechs/TinyVexRiscv/tree/fazy) | FPGA area | 1 cycle | EX and MEM overlap. Read-after-write dependencies stall until writeback. |
| [AsicNano](https://github.com/stonechs/TinyVexRiscv/tree/AsicNano) | ASIC area | 2 cycles | Multiplies and shifts reuse the integer adder/subtractor and writeback register without a DSP. |
| [area](https://github.com/stonechs/TinyVexRiscv/tree/area) | Throughput and area | 1 cycle | MEM results can forward to either EX operand. |

### FPGA resources and Fmax

All rows use the default Tang Nano 4K configuration. The timing constraint is 25 MHz for AsicNano and 27 MHz for the other three designs. LUT, FF, ALU and DSP counts cover the CPU. CLS and Fmax come from the routed SoC. Each version links to its measurement report.

| Branch and version | LUT | FF | ALU | DSP primitives | SoC CLS | Fmax (MHz) |
|---|---:|---:|---:|---|---:|---:|
| [atto V7.1.18](EXPERIMENT.md) | 312 | **13** | **11** | 2 × MULTALU36X18 | **327** | **33.250** |
| [fazy V5.0.36](docs/fazy_reports/fazy_v5.0.36.md) | 310 | 55 | **11** | 2 × MULTALU36X18 | 418 | 29.431 |
| [AsicNano V6.0.24](https://github.com/stonechs/TinyVexRiscv/blob/7e0f742588e69849993e27f65523b7f280d7cb9b/docs/asic_reports/asic_v6.0.24.md) | **270** | 55 | 32 | **0** | 353 | 25.028 |
| [area V4.8.62](https://github.com/stonechs/TinyVexRiscv/blob/V4.8.62/docs/v4_reports/official_v4862.md) | 487 | 102 | **11** | 2 × MULTALU36X18 | 549 | 27.007 |

### Scores per MHz and projections at 27 MHz

| Branch and version | CoreMark/MHz | DMIPS/MHz | CoreMark @ 27 MHz | DMIPS @ 27 MHz |
|---|---:|---:|---:|---:|
| atto V7.1.18 | 1.992977 | 0.785839 | 53.81 | 21.22 |
| fazy V5.0.36 | 2.898064 | 1.190296 | 78.25 | 32.14 |
| AsicNano V6.0.24 | 1.090980 | 0.770927 | 29.46† | 20.82† |
| area V4.8.62 | **3.844483** | **1.489342** | **103.80** | **40.21** |

† AsicNano V6.0.24 meets timing at **25 MHz**, which projects to **27.27 CoreMark and 19.27 DMIPS**. The board PLL still runs at 27 MHz. Timing at that frequency remains unverified, so the two 27 MHz projections are for comparison only.

Compared with Fazy V5.0.36, Atto uses **40 fewer CPU FFs (72.7%)** and 29 more CPU LUTs. The SoC saves **76 CLS**. Even independent instructions wait for the preceding instruction to retire. At the same clock rate, CoreMark and Dhrystone throughput fall by 31.2% and 34.0%, respectively.

## FPGA resources

The target is `GW1NSR-LV4CQN48PC6/I5` with Gowin Education 1.9.11.03. CPU LUT, FF and ALU counts come from the `system_cpu` synthesis hierarchy. SoC totals come from the routing report. All MUX counts come from the routed netlist. Each LUT1 through LUT4 counts as one LUT. Dedicated multiplexers are listed separately.

| Resource | CPU | SoC |
|---|---:|---:|
| LUT | 312 | 499 |
| MUX2_LUT5 / MUX2_LUT6 | 72 / 8 | 114 / 24 |
| MUX | 80 | 138 |
| ALU | 11 | 45 |
| LUT+MUX+ALU | 403 | 682 |
| FF | 13 | 142 |
| BSRAM | 2 | 8 |
| DSP macros | 2 | 2 |
| CLS | 208 (estimated) | 327 |

The two `MULTALU36X18` macros occupy halves A and B of `DSP_R19[3]`. LUT+MUX+ALU sums the three primitive counts. The SoC CLS count covers the entire routed design, including the CPU and peripheral logic. The estimated CPU count includes 128 exclusive sites and 80 sites shared with other logic.

| SoC | Fmax (MHz) | Setup slack at 27 MHz (ns) | Hold slack (ns) |
|---|---:|---:|---:|
| V7.1.9 | 32.915 | 6.656 | 0.587 |
| V7.1.10 | 27.575 | 0.387 | 0.710 |
| V7.1.11 | 33.088 | 6.815 | 0.709 |
| V7.1.12 | 30.507 | 4.258 | 0.708 |
| V7.1.13 | 34.166 | 7.768 | 0.594 |
| V7.1.14 | 33.320 | 7.025 | 0.587 |
| V7.1.15 | 33.320 | 7.025 | 0.587 |
| V7.1.16 | 33.320 | 7.025 | 0.587 |
| V7.1.17 | 33.250 | 6.962 | 0.587 |
| **V7.1.18** | **33.250** | **6.962** | **0.587** |

V7.1.15 keeps falling-edge fetch, zero DSP preload and two-cycle execution with external interrupts enabled. The CPU and GPIO share a two-stage synchronizer. Default resource use, timing and benchmark results match V7.1.14.

The default instruction RAM reads on the falling edge. Its enable drives `iBus.rsp.valid` until the CPU samples the instruction on the next rising edge. For variable latency, drive `rsp.valid` from the actual response, deassert `cmd.ready` while a request is outstanding to avoid duplicate reads, and hold the instruction through the register file write edge.

The [timing constraints](script/release_fazy/atto_serial.sdc) retain half-cycle checks for writeback and decode. Seven setup/hold pairs cover paths that span 1.5 cycles in the serial pipeline. The default build checks the timing report automatically. Revisit these exceptions if the pipeline interlock, RAM edges or DSP connections change.

### Two-cycle execution and writeback

| Stage | Current instruction | Next instruction |
|---|---|---|
| EX | Uses combinational decode and register file outputs. The DSP updates only when EX fires. | Fetch waits while instruction RAM holds the current instruction. |
| MEM | Writes to the register file on the falling edge using the current instruction fields. | Fetch starts at the new PC on the same falling edge. After decode, the instruction enters EX as its predecessor retires. |

For example, when `ADD x3, x1, x2` is followed by `SUB x4, x3, x5`, the subtract can read the updated `x3` by the time it enters EX. This removes the need for EX–MEM register dependency checks and data forwarding. A pending bus command or load response extends the active stage.

## Benchmarks and verification

These short Verilator runs use the board clock and the Fmax from one routing run to project scores.

| Test | Cycles | Retired instructions | Per MHz | 27 MHz | 33.250 MHz |
|---|---:|---:|---:|---:|---:|
| CoreMark (1 iteration) | 501,762 | 250,881 | 1.992977 | 53.81 | 66.27 |
| Dhrystone (100 iterations, DMIPS) | 72,426 | 36,213 | 0.785839 | 21.22 | 26.13 |

Both benchmarks match the cycle and retired instruction counts of V7.1.15. The short CoreMark run falls below the 10 seconds required for an official score.

The default build passed 24 directed tests, including 224 checks of the held opcode and instruction fields. JTAG simulations covered synchronous acknowledgement, status reads and address boundaries. Rebuilding the project ZIP reproduced the routed netlist and bitstream with only the creation timestamps changed.

## Default configuration

| Item | Configuration |
|---|---|
| ISA | RV32I + Zmmul (`MUL`, `MULH`, `MULHSU`, `MULHU`). Software handles division and remainder. |
| Memory | 8 KiB instruction RAM and 4 KiB data RAM. Bounds checks are off, so out-of-range addresses may alias existing memory. |
| Peripherals | GPIO, 32-bit timer, JTAG USER1 loading and USER2 status reads |
| Interrupts | Disabled by default. When enabled, pin 23 is active high. |
| Build options | `SocDsp=0`, `DspOutputReg=1`, `ExplicitMux2=1`, `TimerBits=32`, `BoundsCheck=0`, `InterruptEnable=0` |

## Build and test

### Using the packaged project

Download [AttoV7.1.18.zip](https://github.com/stonechs/TinyVexRiscv/releases/download/atto-v7.1.18/AttoV7.1.18.zip) and verify it against [SHA256SUMS.txt](https://github.com/stonechs/TinyVexRiscv/releases/download/atto-v7.1.18/SHA256SUMS.txt). Extract the archive, enter either directory below and run `gw_sh.exe build_gowin.tcl` with Gowin Education 1.9.11.03. Each project includes firmware and JTAG scripts and builds without Scala or sbt. Both support Zmmul and have interrupts disabled.

| Directory | Gowin project | SoC CLS | Fmax |
|---|---|---:|---:|
| `RV32I/` (default) | `AttoV7.1.18.gprj` | 327 | 33.250 MHz |
| `RV32C/` (b300) | `AttoV7.1.18_RVC.gprj` | 416 | 27.060 MHz |

Each project synthesizes its own `MuraxJtag.v`. In RV32C, `MuraxJtag_original.v` preserves the SpinalHDL output before b300 optimization. It defines the same modules and must stay outside the project. See the [joint decode analysis](docs/atto_rvc_dc/window_relation.md).

### Building from source

Use the `atto-v7.1.18` source tag and follow the [environment notes](docs/environment.md) to set up Java 17, sbt 1.6.0, SpinalHDL 1.13.0, Gowin Education 1.9.11.03 and OSS CAD Suite. Run PowerShell from the worktree root. The `-Version` argument selects the build profile and output directory. Git determines the source revision.

```powershell
./script/release_fazy/build.ps1 -Version 7.1.18 -Gowin (Get-Command gw_sh.exe).Source
$d = 'build/v7118_socdsp0_soc'
python -B script/release_fazy/test_dsp.py --version 7.1.18
python -B tests/jtag/test_sync_ack.py $d
python -B script/release_fazy/benchmark.py $d
```

The hardware tag keeps the original single-project packager. To reproduce the updated ZIP, use the V7.1.18 packaging script on the `atto` branch and run these commands after building RV32I. Set `JAVA_HOME` and `SBT_HOME` to the JDK and sbt installation directories.

```powershell
./script/release_fazy/build.ps1 -Version 7.1.18 -Compressed -RvcOptimize 1
./script/release_v4844/generate.ps1 -Java "$env:JAVA_HOME/bin/java.exe" -Launcher "$env:SBT_HOME/bin/sbt-launch.jar" -Compressed -RvcOptimize 0 -OutputDirectory build/v7118_socdsp0_rv32c_readable_soc
python -B script/release_fazy/package_atto.py --version 7.1.18
```

The default build goes to `build/v7118_socdsp0_soc/` and writes scores to `bench/results.json` inside it. Packaging writes release assets to `dist/V7.1.18/release/`. The build script refuses to overwrite an existing `impl/` directory. Use a fresh worktree for a rebuild.

For the optional IRQ build, add `-InterruptEnable 1` to the build command and `--interrupt-enable 1` to the directed tests. Use `build/v7118_socdsp0_irq_soc/` for that build. The packaged default has interrupts disabled. Install a handler at `0x20` that returns with `MRET`. The boot image has no handler. Hold the request until acknowledged and clear it before returning. Short pulses can be missed and a sustained level causes re-entry.

### Yosys FPGA synthesis

Run the following command from this branch with the usual Scala toolchain, Python 3 and OSS CAD Suite. Set `OSS_CAD_SUITE` to the suite directory if Yosys is outside `PATH`.

```powershell
./script/release_fazy/build.ps1 -Version 7.1.18 -OssCad
```

The build writes `synth.json`, `gate.v` and `yosys.log` to `build/v7118_socdsp0_soc_oss/`. It stops after synthesis. Omit `-OssCad` for Gowin place and route and bitstream generation. Thanks to [@tansiret](https://github.com/tansiret) for proposing the open-source FPGA flow in [PR #1](https://github.com/stonechs/TinyVexRiscv/pull/1). See the [simulation commands and results](docs/oss_fpga.md).

## Source and history

[CPU and SoC Scala sources](src/fazy/scala) · [Multiplication, shifts and DSP logic](src/fazy/scala/ExMulShift.scala) · [Board RTL and constraints](src/board/tangnano4k/rtl) · [JTAG loader](src/board/tangnano4k/rtl/jtag_user1_word_loader_sync_ip.v) · [Build and test scripts](script/release_fazy)

[Version history](docs/project_status.md) · [Documentation index](docs/README.md) · [V7.1.0 overlapping pipeline](https://github.com/stonechs/TinyVexRiscv/blob/0cbd81f611ff80659992cc2ce4d40ba10e2d140c/README.en.md) · [Fazy V5.0.36 baseline](docs/fazy_reports/fazy_v5.0.36.md)

## Upstream and acknowledgements

Atto builds against the [vendored VexRiscv snapshot](src/upstream/vexriscv/UPSTREAM.md) at [SpinalHDL/VexRiscv commit `baf7dc82`](https://github.com/SpinalHDL/VexRiscv/tree/baf7dc82f855eddaf5b0a20a6802c526f127e38a). The SoC adapts the [Murax reference design](https://github.com/SpinalHDL/VexRiscv/blob/baf7dc82f855eddaf5b0a20a6802c526f127e38a/src/main/scala/vexriscv/demo/Murax.scala) from that revision. Thanks to the SpinalHDL and VexRiscv contributors.

[VexRiscv MIT license](src/upstream/vexriscv/LICENSE)
