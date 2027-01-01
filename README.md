# Fazy V5.0.38

**中文** · [English](README.en.md) · [验证报告](docs/fazy_reports/fazy_v5.0.38.md) · [构建数据](docs/fazy_reports/v5038.json) · [IRQ 设计](docs/fazy_reports/irq_default_datapath.md)

**V5.0.36 CPU 与 SoC 设计说明** · [中文版 PDF](docs/Fazy_cpu_design_v5036.pdf) · [English PDF](docs/Fazy_cpu_design_v5036.en.pdf)

Fazy 是面向小型 FPGA 的 **RV32I + Zmmul** 处理器。它把整数加减、乘法和移位放进**一个物理 DSP 块**，让相邻的独立指令每拍都能进入 EX。遇到读后写（RAW）相关时，流水线暂停，等待结果写回寄存器堆。

![Fazy V5.0.38 默认配置。CPU 使用 360 LUT、55 FF、11 ALU、2 个 DSP 宏。整机 377 CLS，Fmax 29.600 MHz。仿真短测为 2.898064 CoreMark/MHz、1.190296 DMIPS/MHz。](docs/fazy_reports/fazy_v5.0.38_resources.svg)

按 Tang Nano 4K 的 27 MHz 板载时钟折算，默认配置为 **78.25 CoreMark、32.14 DMIPS**。

## 选择适合的分支

四个分支均采用译码（ID）、执行（EX）、访存与写回（MEM）三级流水线。发射间隔指取指就绪时，相邻两条独立普通指令进入 EX 的间隔。数据相关、跳转、访存等待和多拍运算会降低实际吞吐率。

| 分支 | 优化目标 | 发射间隔 | 设计特点 |
|---|---|---|---|
| **fazy** | FPGA 面积 | 1 拍 | EX 与 MEM 重叠，RAW 互锁替代数据旁路 |
| [atto](https://github.com/stonechs/TinyVexRiscv/tree/atto) | 减少 FF 和 DSP 用量 | 2 拍 | EX 与 MEM 交替，加减、乘法和移位共用一个 DSP 宏 |
| [AsicNano](https://github.com/stonechs/TinyVexRiscv/tree/AsicNano) | ASIC 面积 | 2 拍 | EX 与 MEM 交替，乘法和移位复用加减法器与写回寄存器 |
| [area](https://github.com/stonechs/TinyVexRiscv/tree/area) | 兼顾吞吐率和面积 | 1 拍 | MEM 结果可直接旁路到 EX 的两个源操作数 |

### FPGA 资源与 Fmax

以下均为 Tang Nano 4K 默认配置。LUT、FF、ALU 和 DSP 按 CPU 统计，Fmax 取整机布局布线后的静态时序分析结果。版本链接指向对应的测量记录。

| 分支与版本 | LUT | FF | ALU | DSP 原语 | Fmax (MHz) |
|---|---:|---:|---:|---|---:|
| [fazy V5.0.38](docs/fazy_reports/fazy_v5.0.38.md) | 360 | 55 | **11** | 2 × MULTALU36X18 | 29.600 |
| [atto V7.0.11](https://github.com/stonechs/TinyVexRiscv/blob/311516d0d2063804a4ecdc734e2d6d2b54938f46/README.md) | 253 | **34** | 13 | 1 × MULTALU36X18 | **30.131** |
| [AsicNano V6.0.23](https://github.com/stonechs/TinyVexRiscv/blob/4e3ac7b89293cdcd63f1ac29a8b61793a62ad7fd/docs/asic_reports/asic_v6.0.23.md) | **252** | 66 | 32 | **0** | 27.300 |
| [area V4.8.58](https://github.com/stonechs/TinyVexRiscv/blob/d4126d99753fd359e6672173c34c9a448734fef3/docs/v4_reports/official_v4858.md) | 489 | 102 | 42 | 1 × MULT36X36 | 27.414 |

### 每 MHz 跑分与 27 MHz 总分

| 分支与版本 | CoreMark/MHz | DMIPS/MHz | CoreMark @ 27 MHz | DMIPS @ 27 MHz |
|---|---:|---:|---:|---:|
| fazy V5.0.38 | 2.898064 | 1.190296 | 78.25 | 32.14 |
| atto V7.0.11 | 1.911684 | 0.766762 | 51.62 | 20.70 |
| AsicNano V6.0.23 | 1.028133 | 0.697242 | 27.76 | 18.83 |
| area V4.8.58 | **3.844483** | **1.489342** | **103.80** | **40.21** |

各分支均按 RTL 仿真短测的周期数折算。与 area 相比，fazy 的 CPU 少用 129 个 LUT、47 个 FF 和 31 个 ALU，代价是相关指令需要等待写回。

## FPGA 资源

Fazy V5.0.38 使用 Gowin EDA 1.9.11.03 Education，目标器件为 `GW1NSR-LV4CQN48PC6/I5`。CPU 取综合报告中的 `system_cpu` 子树，整机取布线报告。每个 LUT1 至 LUT4 均计为 1 个 LUT，专用 `MUX2_LUT5` 和 `MUX2_LUT6` 另计。

| 资源 | 默认 CPU | 默认整机 |
|---|---:|---:|
| LUT | 360 | 586 |
| FF | 55 | 185 |
| ALU | 11 | 45 |
| MUX2_LUT5 / MUX2_LUT6 | 87 / 0 | 113 / 0 |
| DSP 宏 | 2 | 2 |
| BSRAM | 2 | 8 |
| CLS | 231（含共享） | 377 |

与 [V5.0.37](docs/fazy_reports/fazy_v5.0.37.md) 相比，CPU 涉及的 CLS 从 241 降至 **231**，其中 197 个由 CPU 独占，34 个与其他层级共享。CPU 全部 LUT、专用 MUX 和 ALU 合计从 461 降至 457，整机从 387 降至 **377 CLS**。CPU 的 CLS 根据布线坐标统计，整机 CLS 取厂商报告。详见[布局实验](docs/fazy_reports/cls3.md)。

两个 `MULTALU36X18` 宏位于同一物理块 `DSP_R19[3]`。整机 Fmax 为 29.600 MHz，27 MHz 下建立和保持余量分别为 3.254 ns 和 0.558 ns。

## 跑分与验证

本版仅验证默认配置。Verilator 短测周期与 V5.0.37 相同，分数按 27 MHz 和单次布线的 Fmax 折算。

| 测试 | 周期 | 退休指令 | RAW 停顿 | 27 MHz | 29.600 MHz |
|---|---:|---:|---:|---:|---:|
| CoreMark（1 次） | 345,058 | 250,881 | 62,563 | 78.25 | 85.78 |
| Dhrystone（100 次，DMIPS） | 47,816 | 36,213 | 6,501 | 32.14 | 35.23 |

默认版通过 21 组定向仿真和 JTAG 同步应答、状态读取、地址递增检查。

**V5.0.38 尚未上板。** [V5.0.29 默认版](https://github.com/stonechs/TinyVexRiscv/releases/tag/fazy-v5.0.29)在 Tang Nano 4K 上测得相同的跑分周期数。CoreMark 短测未达到正式计分要求的 10 秒。

## 默认配置

| 项目 | 配置 |
|---|---|
| 指令集 | RV32I + Zmmul (`MUL`, `MULH`, `MULHSU`, `MULHU`)，无硬件除法和取余 |
| 存储器 | 8 KiB 指令 RAM，4 KiB 数据 RAM，默认关闭越界检查，越界地址可能映射到已有存储位置 |
| 外设 | GPIO、32 位定时器、JTAG USER1 加载与 USER2 状态读取 |
| 中断 | 默认关闭。启用后须保持电平至受理，中断入口为 `0x20`，用 `MRET` 返回。EX 跳转优先。 |
| 构建参数 | `SocDsp=0`, `DspOutputReg=1`, `ExplicitMux2=1`, `TimerBits=32`, `BoundsCheck=0`, `InterruptEnable=0` |

## 构建与测试

复现本版请使用标签 `fazy-v5.0.38` 对应的源码。构建脚本的 `-Version` 参数用于命名输出目录，不会切换源码。按[环境记录](docs/environment.md)配置 Java 17、sbt 1.6.0、SpinalHDL 1.13.0、Gowin EDA 1.9.11.03 Education 和 OSS CAD Suite，在工作树根目录运行 PowerShell。

### 默认版

```powershell
./script/release_fazy/build.ps1 -Version 5.0.38
python -B script/release_fazy/test_dsp.py --version 5.0.38
python -B script/release_fazy/benchmark.py build/v5038_socdsp0_soc
```

### 可选 IRQ 版（本版未验证）

```powershell
./script/release_fazy/build.ps1 -Version 5.0.38 -InterruptEnable 1
python -B script/release_fazy/test_dsp.py --version 5.0.38 --interrupt-enable 1
python -B script/release_fazy/benchmark.py build/v5038_socdsp0_irq_soc
```

两套工程使用独立目录，跑分写入各自的 `bench/results.json`。构建脚本拒绝覆盖已有的 `impl/` 目录。完整的环境变量和 JTAG 测试命令见[复现步骤](docs/fazy_reports/fazy_v5.0.38.md#复现)。

默认版使用 87 个 CPU `MUX2_LUT5`，已消除 `MUX2_LUT6`。构建脚本会把 PC[12:2] 的 11 个 FF 与各自的 ALU 放在同一槽位。请保留生成的 CST 约束。如需由综合器推断多路选择器，在构建和定向测试时分别添加 `-ExplicitMux2 0` 和 `--explicit-mux2 0`。本版未复测该选项。

如需预构建工程，可下载 [V5.0.33 发布包](https://github.com/stonechs/TinyVexRiscv/releases/tag/fazy-v5.0.33)。默认版和 IRQ 版 ZIP 均包含高云工程、位流、RTL、固件和主机工具，可用发布页的 `SHA256SUMS.txt` 校验。

### Yosys FPGA 综合

在本分支源码根目录运行以下命令。沿用现有 Scala 环境，另需 Python 3 和 OSS CAD Suite。若 Yosys 不在 `PATH` 中，可将 `OSS_CAD_SUITE` 指向套件根目录。

```powershell
./script/release_fazy/build.ps1 -Version 5.0.38 -OssCad
```

输出为 `build/v5038_socdsp0_soc_oss/` 下的 `synth.json`、`gate.v` 和 `yosys.log`。该入口只做综合。需要布局布线和位流时，去掉 `-OssCad` 使用 Gowin。感谢 [@tansiret](https://github.com/tansiret) 在 [PR #1](https://github.com/stonechs/TinyVexRiscv/pull/1) 中提出开源 FPGA 构建方案。详见[仿真命令与验证结果](docs/oss_fpga.md)。

## 源码与历史

[CPU 与 SoC 的 Scala 源码](src/fazy/scala) · [Tang Nano 4K 板级 RTL 与约束](src/board/tangnano4k/rtl) · [JTAG 加载器](src/board/tangnano4k/rtl/jtag_user1_word_loader_sync_ip.v) · [构建与测试脚本](script/release_fazy)

[V5 开发汇总](docs/fazy_reports/fazy_area_summary.md) · [V4 历史文档](README-legacy.md)

## 上游版本与鸣谢

Fazy 使用仓库内的 [VexRiscv 源码快照](src/upstream/vexriscv/UPSTREAM.md)，对应上游 [SpinalHDL/VexRiscv 提交 `baf7dc82`](https://github.com/SpinalHDL/VexRiscv/tree/baf7dc82f855eddaf5b0a20a6802c526f127e38a)。SoC 基于该版本的 [Murax 参考设计](https://github.com/SpinalHDL/VexRiscv/blob/baf7dc82f855eddaf5b0a20a6802c526f127e38a/src/main/scala/vexriscv/demo/Murax.scala) 改造。感谢 SpinalHDL 和 VexRiscv 的贡献者。

[VexRiscv MIT 许可证](src/upstream/vexriscv/LICENSE)
