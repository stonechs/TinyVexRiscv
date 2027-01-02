# Atto V7.1.18

**中文** · [English](README.en.md) · [验证报告](EXPERIMENT.md) · [架构决策](docs/decisions.md) · [GitHub Release V7.1.18](https://github.com/stonechs/TinyVexRiscv/releases/tag/atto-v7.1.18)

Atto 是面向小型 FPGA 的 **RV32I + Zmmul** 处理器。每条普通指令依次占用执行级（EX）和访存写回级（MEM）各一拍，前一条退出 MEM 时，下一条才能进入 EX。整数加减、乘法和移位共用**一个物理 DSP 块**。指令 RAM 保持当前指令，Decode 直接向 EX 和 MEM 提供组合译码结果。DSP 仅在 EX 推进时更新，CPU 使用 **13 个逻辑 FF**。

**可选 RV32C** 默认关闭。中断关闭时追加 `-Compressed`，默认使用 b300（`-RvcOptimize 1`），整机 416 CLS，27.060 MHz。追加 `-RvcOptimize 0` 使用原可读版，整机 430 CLS，26.827 MHz，未通过 27 MHz 时序。b300 保留 C.NOP，C.EBREAK 等无关编码可能跳转或写回。详见[验证记录](EXPERIMENT.md)。

![Atto V7.1.18 默认版。CPU 使用 312 LUT、13 FF、11 ALU 和 2 个 DSP 宏。整机 327 CLS，Fmax 33.250 MHz。仿真短测为 1.992977 CoreMark/MHz、0.785839 DMIPS/MHz。](docs/atto_reports/atto_v7.1.18_resources.svg)

按 Tang Nano 4K 的 27 MHz 板载时钟折算，RTL 仿真短测为 **53.81 CoreMark、21.22 DMIPS**。本版尚未上板验证。

**[下载 RV32I 和 RV32C 双工程（ZIP）](https://github.com/stonechs/TinyVexRiscv/releases/download/atto-v7.1.18/AttoV7.1.18.zip)** · [默认 RV32I 位流](https://github.com/stonechs/TinyVexRiscv/releases/download/atto-v7.1.18/AttoV7.1.18.fs) · [RV32C b300 位流](https://github.com/stonechs/TinyVexRiscv/releases/download/atto-v7.1.18/AttoV7.1.18_RVC.fs) · [SHA-256 校验](https://github.com/stonechs/TinyVexRiscv/releases/download/atto-v7.1.18/SHA256SUMS.txt)

## 选择适合的分支

四个分支都包含译码（ID）、执行（EX）和访存写回（MEM）三级。发射间隔指取指就绪且没有额外停顿时，两条独立普通指令先后进入 EX 的间隔。

| 分支 | 优化目标 | 发射间隔 | 设计特点 |
|---|---|---|---|
| **atto** | 减少 FPGA 逻辑 FF 和面积 | 2 拍 | EX 与 MEM 交替，指令 RAM 和 DSP 保留当前指令所需的字段 |
| [fazy](https://github.com/stonechs/TinyVexRiscv/tree/fazy) | FPGA 面积 | 1 拍 | EX 与 MEM 重叠，遇到读后写相关时等待写回 |
| [AsicNano](https://github.com/stonechs/TinyVexRiscv/tree/AsicNano) | ASIC 面积 | 2 拍 | 乘法和移位复用整数加减法器及写回寄存器，无需 DSP |
| [area](https://github.com/stonechs/TinyVexRiscv/tree/area) | 兼顾吞吐率和面积 | 1 拍 | MEM 结果可直接旁路到 EX 的两个源操作数 |

### FPGA 资源与 Fmax

以下均为 Tang Nano 4K 默认配置。AsicNano 的时序约束为 25 MHz，其余三款为 27 MHz。LUT、FF、ALU 和 DSP 按 CPU 统计，CLS 和 Fmax 取整机布线结果。各版本链接指向对应的测量记录。

| 分支与版本 | LUT | FF | ALU | DSP 原语 | 整机 CLS | Fmax (MHz) |
|---|---:|---:|---:|---|---:|---:|
| [atto V7.1.18](EXPERIMENT.md) | 312 | **13** | **11** | 2 × MULTALU36X18 | **327** | **33.250** |
| [fazy V5.0.36](docs/fazy_reports/fazy_v5.0.36.md) | 310 | 55 | **11** | 2 × MULTALU36X18 | 418 | 29.431 |
| [AsicNano V6.0.24](https://github.com/stonechs/TinyVexRiscv/blob/7e0f742588e69849993e27f65523b7f280d7cb9b/docs/asic_reports/asic_v6.0.24.md) | **270** | 55 | 32 | **0** | 353 | 25.028 |
| [area V4.8.62](https://github.com/stonechs/TinyVexRiscv/blob/V4.8.62/docs/v4_reports/official_v4862.md) | 487 | 102 | **11** | 2 × MULTALU36X18 | 549 | 27.007 |

### 每 MHz 跑分与 27 MHz 总分

| 分支与版本 | CoreMark/MHz | DMIPS/MHz | CoreMark @ 27 MHz | DMIPS @ 27 MHz |
|---|---:|---:|---:|---:|
| atto V7.1.18 | 1.992977 | 0.785839 | 53.81 | 21.22 |
| fazy V5.0.36 | 2.898064 | 1.190296 | 78.25 | 32.14 |
| AsicNano V6.0.24 | 1.090980 | 0.770927 | 29.46† | 20.82† |
| area V4.8.62 | **3.844483** | **1.489342** | **103.80** | **40.21** |

† AsicNano V6.0.24 在 **25 MHz** 约束下通过时序，按该频率折算为 **27.27 CoreMark、19.27 DMIPS**。板级 PLL 仍为 27 MHz，该频率尚未通过时序验证。表中两项 27 MHz 折算值仅供同频比较。

与 Fazy V5.0.36 相比，Atto 的 CPU 少用 **40 个 FF（72.7%）**，多用 29 个 LUT，整机少用 **76 个 CLS**。由于独立指令也要等上一条退出 MEM，同频 CoreMark 和 Dhrystone 吞吐率分别降低 31.2% 和 34.0%。

## FPGA 资源

目标器件为 `GW1NSR-LV4CQN48PC6/I5`，使用 Gowin Education 1.9.11.03。CPU 的 LUT、FF 和 ALU 取综合报告的 `system_cpu` 子树。整机资源取布线报告，所有 MUX 均按布线网表实例计数。每个 LUT1 至 LUT4 计为 1 个 LUT，专用 MUX 单列。

| 资源 | CPU | 整机 |
|---|---:|---:|
| LUT | 312 | 499 |
| MUX2_LUT5 / MUX2_LUT6 | 72 / 8 | 114 / 24 |
| MUX | 80 | 138 |
| ALU | 11 | 45 |
| LUT+MUX+ALU | 403 | 682 |
| FF | 13 | 142 |
| BSRAM | 2 | 8 |
| DSP 宏 | 2 | 2 |
| CLS | 208（估算） | 327 |

两个 `MULTALU36X18` 宏分别占用 `DSP_R19[3]` 的 A、B 两半。LUT+MUX+ALU 是三类原语的数量之和，整机 CLS 统计布局布线后整个 SoC 占用的逻辑单元，包含 CPU 和外围逻辑。 CPU CLS 按布局位置估算，包括 128 个独占位置和 80 个共享位置。

| 整机 | Fmax (MHz) | 27 MHz 建立余量 (ns) | 保持余量 (ns) |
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

V7.1.15 的可选中断版保留下降沿取指、DSP 零预装和两拍执行。CPU 和 GPIO 共用两级同步器。默认版的资源、时序和跑分与 V7.1.14 一致。

默认指令 RAM 在下降沿读取，取指使能直接驱动 `iBus.rsp.valid`，CPU 在下一上升沿采样。接入可变延迟存储器时，须用真实响应驱动 `rsp.valid`，在请求未完成时拉低 `cmd.ready` 防止重复接受，并保持指令数据到寄存器堆写回下降沿。

[时序约束](script/release_fazy/atto_serial.sdc)保留写回和译码的半拍检查，仅对串行流水下具有 1.5 拍预算的路径设置七对建立和保持约束。默认构建自动检查报告。更改流水互锁、RAM 边沿或 DSP 连接后需要重新核对约束。

### 两拍执行与写回

| 阶段 | 当前指令 | 下一条指令 |
|---|---|---|
| EX | 使用组合译码结果和寄存器堆读数执行运算，EX 推进时更新 DSP | 等待取指，指令 RAM 保持当前指令 |
| MEM | 下降沿用当前指令字段写回寄存器堆 | 同一下降沿按新 PC 取指，译码后在前一条退出 MEM 时进入 EX |

例如，`ADD x3, x1, x2` 后接 `SUB x4, x3, x5`，减法进入 EX 时已能读到写回的 `x3`。因此无需比较 EX 与 MEM 的源、目的寄存器，也无需数据旁路。总线尚未接收命令或加载响应未到时，当前阶段会延长。

## 跑分与验证

以下为 Verilator 短测结果。总分分别按板载时钟和单次布线得到的 Fmax 折算。

| 测试 | 周期 | 退休指令 | 每 MHz | 27 MHz | 33.250 MHz |
|---|---:|---:|---:|---:|---:|
| CoreMark（1 次） | 501,762 | 250,881 | 1.992977 | 53.81 | 66.27 |
| Dhrystone（100 次，DMIPS） | 72,426 | 36,213 | 0.785839 | 21.22 | 26.13 |

两项短测的周期数和退休指令数均与 V7.1.15 一致。CoreMark 短测未达到正式计分要求的 10 秒。

默认版通过 24 组定向仿真，包含 224 项操作码和指令字段保持检查。JTAG 同步应答、状态读取、地址边界均通过。发布工程包解压重建后，布线网表和位流与正式构建仅创建时间不同。

## 默认配置

| 项目 | 配置 |
|---|---|
| 指令集 | RV32I + Zmmul（`MUL`、`MULH`、`MULHSU`、`MULHU`），除法和取余由软件实现 |
| 存储器 | 8 KiB 指令 RAM、4 KiB 数据 RAM。默认关闭越界检查，越界地址可能映射到已有存储位置 |
| 外设 | GPIO、32 位定时器、JTAG USER1 加载与 USER2 状态读取 |
| 中断 | 默认关闭。启用时使用 23 脚，高电平有效 |
| 构建参数 | `SocDsp=0`, `DspOutputReg=1`, `ExplicitMux2=1`, `TimerBits=32`, `BoundsCheck=0`, `InterruptEnable=0` |

## 构建与测试

### 使用打包工程

下载 [AttoV7.1.18.zip](https://github.com/stonechs/TinyVexRiscv/releases/download/atto-v7.1.18/AttoV7.1.18.zip)，用同一版本的 [SHA256SUMS.txt](https://github.com/stonechs/TinyVexRiscv/releases/download/atto-v7.1.18/SHA256SUMS.txt) 校验。解压后进入下列任一目录，用 Gowin Education 1.9.11.03 运行 `gw_sh.exe build_gowin.tcl`。两套工程均自带固件和 JTAG 脚本，无需 Scala 或 sbt。两版均支持 Zmmul，关闭中断。

| 目录 | Gowin 工程 | 整机 CLS | Fmax |
|---|---|---:|---:|
| `RV32I/`（默认） | `AttoV7.1.18.gprj` | 327 | 33.250 MHz |
| `RV32C/`（b300） | `AttoV7.1.18_RVC.gprj` | 416 | 27.060 MHz |

两套工程各自使用本目录的 `MuraxJtag.v` 综合。RV32C 目录另附 `MuraxJtag_original.v`，保留 Scala/SpinalHDL 生成的化简前 RTL。两份文件包含同名模块，请勿同时加入工程。参见[联合译码分析与真值表](docs/atto_rvc_dc/window_relation.md)。

### 从源码构建

使用标签 `atto-v7.1.18` 的源码，按[环境记录](docs/environment.md)配置 Java 17、sbt 1.6.0、SpinalHDL 1.13.0、Gowin Education 1.9.11.03 和 OSS CAD Suite。在工作树根目录运行 PowerShell。`-Version` 选择构建配置和输出目录，源码版本由 Git 决定。

```powershell
./script/release_fazy/build.ps1 -Version 7.1.18 -Gowin (Get-Command gw_sh.exe).Source
$d = 'build/v7118_socdsp0_soc'
python -B script/release_fazy/test_dsp.py --version 7.1.18
python -B tests/jtag/test_sync_ack.py $d
python -B script/release_fazy/benchmark.py $d
```

硬件标签保留原单工程打包脚本。复现新版 ZIP 时，请使用 `atto` 分支的 V7.1.18 打包脚本，完成上述 RV32I 构建后再执行以下命令。`JAVA_HOME` 和 `SBT_HOME` 分别指向 JDK 和 sbt 安装目录。

```powershell
./script/release_fazy/build.ps1 -Version 7.1.18 -Compressed -RvcOptimize 1
./script/release_v4844/generate.ps1 -Java "$env:JAVA_HOME/bin/java.exe" -Launcher "$env:SBT_HOME/bin/sbt-launch.jar" -Compressed -RvcOptimize 0 -OutputDirectory build/v7118_socdsp0_rv32c_readable_soc
python -B script/release_fazy/package_atto.py --version 7.1.18
```

默认输出目录为 `build/v7118_socdsp0_soc/`，跑分写入其中的 `bench/results.json`，发布附件生成在 `dist/V7.1.18/release/`。构建脚本会拒绝覆盖已有的 `impl/` 目录，复建请使用新的工作树。

可选中断版在构建命令中追加 `-InterruptEnable 1`，定向测试追加 `--interrupt-enable 1`，输出目录为 `build/v7118_socdsp0_irq_soc/`。默认交付包仍关闭中断。使用前请在 `0x20` 安排中断入口并以 `MRET` 返回，默认固件没有中断处理程序。请求应保持到软件确认，并在返回前撤销。短脉冲可能丢失，电平持续为高会再次进入。

### Yosys FPGA 综合

在本分支源码根目录运行以下命令。沿用现有 Scala 环境，另需 Python 3 和 OSS CAD Suite。若 Yosys 不在 `PATH` 中，可将 `OSS_CAD_SUITE` 指向套件根目录。

```powershell
./script/release_fazy/build.ps1 -Version 7.1.18 -OssCad
```

输出为 `build/v7118_socdsp0_soc_oss/` 下的 `synth.json`、`gate.v` 和 `yosys.log`。该入口只做综合。需要布局布线和位流时，去掉 `-OssCad` 使用 Gowin。感谢 [@tansiret](https://github.com/tansiret) 在 [PR #1](https://github.com/stonechs/TinyVexRiscv/pull/1) 中提出开源 FPGA 构建方案。详见[仿真命令与验证结果](docs/oss_fpga.md)。

## 源码与历史

[CPU 与 SoC 的 Scala 源码](src/fazy/scala) · [乘移与 DSP 逻辑](src/fazy/scala/ExMulShift.scala) · [板级 RTL 与约束](src/board/tangnano4k/rtl) · [JTAG 加载器](src/board/tangnano4k/rtl/jtag_user1_word_loader_sync_ip.v) · [构建与测试脚本](script/release_fazy)

[版本记录](docs/project_status.md) · [文档索引](docs/README.md) · [V7.1.0 重叠流水设计](https://github.com/stonechs/TinyVexRiscv/blob/0cbd81f611ff80659992cc2ce4d40ba10e2d140c/README.md) · [Fazy V5.0.36 基线](docs/fazy_reports/fazy_v5.0.36.md)

## 上游版本与鸣谢

Atto 使用仓库内的 [VexRiscv 源码快照](src/upstream/vexriscv/UPSTREAM.md)，对应上游 [SpinalHDL/VexRiscv 提交 `baf7dc82`](https://github.com/SpinalHDL/VexRiscv/tree/baf7dc82f855eddaf5b0a20a6802c526f127e38a)。SoC 基于该版本的 [Murax 参考设计](https://github.com/SpinalHDL/VexRiscv/blob/baf7dc82f855eddaf5b0a20a6802c526f127e38a/src/main/scala/vexriscv/demo/Murax.scala) 改造。感谢 SpinalHDL 和 VexRiscv 的贡献者。

[VexRiscv MIT 许可证](src/upstream/vexriscv/LICENSE)
