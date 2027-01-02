**中文** · [English](README.md)

# AsicNano V6.1.9

**[当前 FPGA 工程](docs/project_status.md#clock20)使用 20 MHz 系统时钟。** Tang Nano 4K 的 27 MHz 晶振经 PLL 分频输出 20 MHz。RVI、RVC S36 和 RVI 中断版均通过 20 MHz 时序检查。下方 V6.1.8 图表和下载包保留原版数据，旧位流仍运行在标称 27 MHz。

![AsicNano V6.1.8 RV32I CPU 的 ASIC 等效门数为 Nangate45 1,635 GE、SKY130 HD 1,699 GE。FPGA 上 CPU 使用 303 LUT4、49 FF、32 ALU、0 DSP Core。RTL 仿真短测为 1.427352 CoreMark/MHz、0.770937 DMIPS/MHz。](docs/asic_reports/asic_v6.1.8_rvi_soc_cpu.svg)

*V6.1.8 默认关闭压缩指令和中断。前两张图统计 SoC 中归属 CPU 的资源，ASIC 等效门数不含寄存器堆。详见 [RVI 数据来源](#v618-rvi)。*

![AsicNano V6.1.8 压缩模式 CPU。Nangate45 1,825 GE、SKY130 HD 1,882 GE。FPGA 使用 400 LUT4、50 FF、32 ALU、0 DSP Core。RTL 仿真短测为 1.427352 CoreMark/MHz、0.770937 DMIPS/MHz。](docs/asic_reports/asic_v6.1.8_rvc_soc_cpu.svg)

*V6.1.8 开启压缩指令，关闭中断。FPGA 使用 S36，ASIC 使用 C2。*

## V6.1.9 RV32C 下载 · 关闭中断 · 20 MHz

[在 GitHub 下载 AsicNano V6.1.9](https://github.com/stonechs/TinyVexRiscv/releases/tag/asic-v6.1.9) · [化简后的独立译码器 (.v)](dist/V6.1.9/AsicNano-V6.1.9-RVC-F2-decoder.v) · [Verilog 源码](dist/V6.1.9/AsicNano-V6.1.9-RVC-F2-Verilog.zip) · [Gowin 工程与位流](dist/V6.1.9/AsicNano-V6.1.9-RVC-F2-Gowin.zip) · [SHA-256](dist/V6.1.9/SHA256SUMS.txt)

两个 ZIP 都包含真值表无关项化简前后的分层 RTL。`RV32C/MuraxJtag_original.v` 是 Scala 原版，`RV32C/MuraxJtag.v` 是 BDD-STA 化简版。仿真时任选一份，保留同目录的寄存器堆初始化文件。S36 独立译码器的 55 位输出顺序见 `boundary.json`。Gowin 工程只编译 `F2.v` 和 `gw_jtag.v`。

## V6.1.9 FPGA 时序优化

**RVC + IRQ 通过 25 MHz 静态时序检查。** 直接从指令 RAM 的两个半字识别 `MRET`，配合取指布局调整，整机报告的 Fmax 从 19.804 提升至 **25.014 MHz**。CPU 从 550 降至 **502 LUT**，从 362 降至 **327 CLS**。建立裕量仅 **12 ps**。

以下可选优化使用已有的 V6.1.9 Tang Nano 4K 工程。四种配置在各自的验收频率下均无建立、保持违例。**板级 PLL 仍为 20 MHz**，尚未按表中更高的频率上板验证。

| 配置 | LUT | FF | CLS | 验收频率 (MHz) | 整机 Fmax (MHz) | 最差裕量 (ns) |
|---|---:|---:|---:|---:|---:|---:|
| [RVI](docs/asic_reports/asic_v6.1.9_rvi27.md) | 303 / 516 | 49 / 177 | 186 / 328 | 27 | 27.491 | +0.090 |
| [RVI + IRQ](docs/asic_reports/asic_v6.1.9_irq27.md) | 324 / 551 | 64 / 191 | 234 / 371 | 26.3 | 26.907 | +0.010 |
| [RVC S36](docs/asic_reports/asic_v6.1.9_rvc25.md) | 400 / 630 | 50 / 178 | 257 / 401 | 25 | 25.104 | +0.083 |
| [RVC + IRQ](docs/asic_reports/asic_v6.1.9_rvc_irq25.md) | 502 / 748 | 66 / 193 | 327 / 469 | 25 | 25.014 | +0.012 |

资源按 **SoC 内的 CPU / 整机** 列出，CPU 的 CLS 含与外设共用的位置。四种配置均使用 32 / 67 个 ALU、2 / 8 个 BSRAM 和 **0 / 0 个 DSP Core**。每次构建均通过[自动 SAT 分析](docs/asic_reports/asic_v6.1.9_autosta.md)重新生成时序例外。

复现 RVC + IRQ 结果时，使用已有的 20 MHz、PC13 工程，输出目录须为新目录。以下命令验证 `MRET` 判断等价性，并在副本中重新综合、布线和分析时序。原始功能测试工程仍有时序违例。

```powershell
./script/fpga/build.ps1 -AutoStaSource build/asic_v619_rvc_d_irq_soc `
  -AutoStaOutput build/sta25/asic_v619_rvc_d_irq_soc -AutoStaRvcIrqMHz 25
```

开启 IRQ 但未触发中断时，RVC 的 RTL 仿真成绩为 **1.427352 CoreMark/MHz**（`-O3`）和 **0.770937 DMIPS/MHz**。独立的中断仿真通过了两次进入与返回，覆盖跨字 `MRET`。[时序、资源与测试详情](docs/asic_reports/asic_v6.1.9_rvc_irq25.md)

### CPU 资源与性能对比

![七组独立 CPU 对比。AsicNano RVI 和 RVC 在 Gowin 上分别使用 331 和 424 LUT，SKY130 HD 通用映射分别为 1,715 和 2,077 GE。](docs/asic_reports/asic_v6.1.8_cpu_comparison.svg)

**独立 CPU 综合**采用通用总线接口。AsicNano V6.1.8（PC13，关闭中断）启用 RV32C 后使用 **424 LUT、50 FF、32 ALU、0 DSP**，比 RVI 多 **93 LUT 和 1 FF**。在相同接口下，S36 将原始 C2 的 528 LUT 降至 424 LUT（−19.7%）。上方的 400 LUT 是 SoC 内的 CPU 用量，部分总线逻辑由整机共享。[独立综合与等价验证](docs/asic_reports/asic_v6.1.8_qcore.md)

红色标出各列最优值，含并列。图中 ASIC 列统一使用通用映射，RVC 取 C2 RTL，均不计寄存器堆。另用 AsicNano 专用映射时，独立核在 SKY130 HD 上为 **1,654 GE（RVI）** 和 **1,943 GE（RVC）**。AsicNano 使用硬件乘法，其他三款核使用软件乘法。四组 RVC 独立仿真短测均复现 1.427352 CoreMark/MHz 和 0.770937 DMIPS/MHz。[完整对比与测试方法](docs/AsicNano_cpu_comparison.md)

[中间 Verilog](dist/V6.1.8/AsicNano-V6.1.8-RVC-F2-Verilog.zip) · [Gowin 工程与位流](dist/V6.1.8/AsicNano-V6.1.8-RVC-F2-Gowin.zip) · [SHA-256](dist/V6.1.8/SHA256SUMS.txt) · [验证报告](docs/asic_reports/asic_v6.1.8.md)

## Gowin 压缩版构建

执行 `./script/fpga/build.ps1 -CompressedEnable` 即可启用 RV32C。PC13 无中断配置默认采用 S36，纯译码占 **141 LUT**，含阶段控制的扩展译码占 **159 LUT**，CPU / 整机占 **400 / 630 LUT**、257 / 401 CLS。输出目录为 `build/asic_v619_rvc_f2_soc`。加 `-RvcLegacyD6` 或 `-RvcLegacyE` 可复建旧版。中断版沿用独立实现。

S36 保留 C.NOP。相对 V6.1.6，等价检查排除了 362 个 HINT、0x0000 和 C.EBREAK。E 参考版在 63 个 C.LUI x0 HINT、0x0000 和 C.EBREAK 上存在内部观察差异。参数 -RvcLegacyE 选择的是早期布局方案。

S36 的 ASIC 构建默认使用 `c2-dc`，把经过 SAT 验证的逐位无关项传给 Yosys，再做全加器绑定和标准单元映射。上方指标沿用 [V6.1.8 发布评估](docs/asic_reports/asic_v6.1.8.md)的 `c2-ge` 口径，见[新旧流程对照](docs/asic_nangate45.md)。

[FPGA 脚本](script/fpga)管理板级构建、布局布线、固件和跑分。使用 `-SkipArea` 只跑 FPGA。已有板级 RTL 时，可执行 `./script/asic/evaluate.ps1 -Design build/asic_v619_rvc_f2_soc` 单独运行 [ASIC 评估](script/asic)。[Nangate45 和 SKY130 HD](third_party/asic/README.md) 已包含在仓库中。

**V6.1.9 压缩版按 20 MHz 验收。** 建立裕量 +1.895 ns，保持裕量 +0.709 ns，寄存器堆读地址的半周期预算为 25 ns，裕量 +5.002 ns。保留原有 SAT 验证的反馈路径约束和单独的下一次取指建立豁免。RVC 中断版需另行运行上方的 25 MHz 分析流程。此前的[实板验证](docs/asic_reports/asic_v6.1.8_board.md)使用 V6.1.8 位流。

<a id="v618-rvi"></a>

## V6.1.8 默认配置（RVI）

V6.1.8 与 V6.1.4 的 `src/` 目录完全相同。RVI 顶图沿用 [V6.1.4 的 Gowin 布线与 RTL 跑分](docs/asic_reports/asic_v6.1.4.md)和 [V6.0.41 的 ASIC 等效门数](docs/asic_reports/asic_v6.0.41.md)。V6.1.8 的两种配置均已重新进行[独立 CPU 综合](docs/AsicNano_cpu_comparison.md)，整机仅重新构建了 RV32C 配置。

[下载上一版 V6.0.34 工程、位流、跑分程序与快速指南](https://github.com/stonechs/TinyVexRiscv/releases/tag/asic-v6.0.34)

[验证报告](docs/asic_reports/asic_v6.0.41.md) · [指令验证与豁免](#指令验证与豁免) · [V6.0.19 至 V6.0.22 对比](docs/asic_reports/asic_v6.0.19_to_v6.0.22.md) · [初始基线](docs/asic_baseline.md)

**V6.0.23 CPU 与 SoC 设计说明** · [中文版 PDF](docs/AsicNano_cpu_design_v6023.pdf) · [English PDF](docs/AsicNano_cpu_design_v6023.en.pdf) · [设计与优化复盘](docs/AsicNano_design_and_optimization.md)

AsicNano 是以 **ASIC 面积优化**为目标的 RV32I + Zmmul 处理器。采用三级流水线，普通指令每 2 拍发射 1 条。乘法与移位共用 32 位整数加减法器和写回寄存器，**FPGA 实现不使用 DSP Core**。

V6.1.8 默认 RVI 配置的 CPU 使用 **186 CLS、49 FF**。V6.0.41 外部中断版使用 64 FF，比 V6.0.40 中断版少 14 个。

[V6.1.4 RVI 通过 25.62 MHz 时序检查](docs/asic_reports/asic_v6.1.4.md)，[V6.0.41 中断版](docs/asic_reports/asic_v6.0.41.md)通过 21.75 MHz。板级 PLL 仍输出 27 MHz，两种配置均未通过 27 MHz 时序验收。[V6.0.41 实板跑分及中断回环测试通过](docs/asic_reports/asic_v6.0.41_board.md)。

*V6.0.23 流水线示意图*

![AsicNano V6.0.23 三级流水线，展示 ID、EX、MEM/WB、共享加减法器、写回字反馈和下降沿写回。](docs/asic_reports/asic_v6.0.23_pipeline.zh.png)

## 选择适合的分支

按 2027-01-01 核对的 GitHub 分支版本比较。四个分支均采用 ID、EX、MEM 三级流水线。发射间隔指取指就绪且无停顿时，相邻两条独立普通指令进入 EX 的间隔。下表列出各分支默认配置，另列 AsicNano 的可选压缩版。

| 分支 | 适用场景 | 发射间隔 | 流水线设计 |
|---|---|---|---|
| **AsicNano** | 缩小 ASIC 核心面积，或 FPGA 没有空闲 DSP | 2 拍 | EX 与 MEM 交替，复用整数加减法器和写回寄存器 |
| [area](https://github.com/stonechs/TinyVexRiscv/tree/area) | 优先提高 FPGA 吞吐率 | 1 拍 | MEM 结果就绪后，可直接旁路到下一条指令的 RS1 或 RS2 |
| [fazy](https://github.com/stonechs/TinyVexRiscv/tree/fazy) | 保持每拍发射，同时节省 FPGA 逻辑 | 1 拍 | EX 与 MEM 重叠，遇到写后读（RAW）依赖时等待前一条指令写回 |
| [atto](https://github.com/stonechs/TinyVexRiscv/tree/atto) | 优先节省 FPGA 触发器 | 2 拍 | EX 与 MEM 交替，指令 RAM 保持指令，组合译码直接驱动 EX 和 MEM，DSP 仅在 EX 推进时更新 |

### FPGA 资源与 Fmax

这里比较各分支在 Tang Nano 4K 上的正式 SoC 构建，CPU 列只统计其中归属处理器的资源。LUT 包括 Gowin 的 LUT1 至 LUT4。Fmax 取整机布线后时序报告。

| 分支与版本 | CPU LUT/FF/ALU | 整机 LUT/FF/ALU | 整机 CLS | DSP 块 | 整机 Fmax（MHz） |
|---|---:|---:|---:|---:|---:|
| [AsicNano V6.1.8 RVC](docs/asic_reports/asic_v6.1.8.md) | 400/50/32 | 630/178/67 | 401 | **0** | 23.757 |
| [AsicNano V6.1.8 RVI¹](docs/asic_reports/asic_v6.1.4.md) | 303/49/32 | 516/177/67 | 328 | **0** | 26.382 |
| [area V4.8.62](https://github.com/stonechs/TinyVexRiscv/blob/8f5be5c4e003e613003e0f5b18baae31837243d5/docs/v4_reports/official_v4862.md) | 487/102/11 | 693/231/44 | 549 | 1 | 27.007 |
| [fazy V5.0.38](https://github.com/stonechs/TinyVexRiscv/blob/c2040c7f3908b8a25455b1f39c2ae453b6601df0/docs/fazy_reports/fazy_v5.0.38.md) | 360/55/11 | 586/185/45 | 377 | 1 | 29.600 |
| [atto V7.1.16](https://github.com/stonechs/TinyVexRiscv/blob/8cdf8cb642b398bfdc72f0a95bf6dab65ec0151a/README.md) | 312/13/11 | 499/142/45 | **327** | 1 | **33.320** |

¹ 两张分支表中的 V6.1.8 RVI 行沿用 V6.1.4 复测数据。

area、fazy 和 atto 各用两个 `MULTALU36X18` 原语，共占一个物理 DSP 块。**AsicNano 不使用 DSP Core**。与 atto V7.1.16 相比，AsicNano RVI 的 CPU 少用 9 个 LUT，多用 36 个 FF，整机多用 1 个 CLS。

### 每 MHz 跑分与 27 MHz 总分

CoreMark（Zmmul `-O3`）运行 1 次，Dhrystone 运行 100 次。27 MHz 总分按 RTL 仿真周期折算。area、fazy 和 atto 通过了 27 MHz 静态时序检查。AsicNano V6.1.8 RVI 和 RVC 分别按 25.62 和 23.75 MHz 验收，27 MHz 数字仅供同频比较。

| 分支与版本 | CoreMark/MHz | DMIPS/MHz | CoreMark @ 27 MHz | DMIPS @ 27 MHz |
|---|---:|---:|---:|---:|
| AsicNano V6.1.8 RVC | 1.427352 | 0.770937 | 38.54 | 20.82 |
| AsicNano V6.1.8 RVI¹ | 1.427352 | 0.770937 | 38.54 | 20.82 |
| area V4.8.62 | **3.844483** | **1.489342** | **103.80** | **40.21** |
| fazy V5.0.38 | 2.898064 | 1.190296 | 78.25 | 32.14 |
| atto V7.1.16 | 1.992977 | 0.785839 | 53.81 | 21.22 |

例如，`ADD x3, x1, x2` 后紧跟 `SUB x4, x3, x5` 时，area 可将加法结果直接送给减法指令，fazy 需要等待写回。表中 area 的 CPU 比 fazy 多用 127 个 LUT4 和 47 个 FF，CoreMark/MHz 高约 32.7%。

### 各分支近期改动

- **area V4.8.62** 调整共享 PC 加法器的进位链，整机 Fmax 从 25.608 提升到 27.007 MHz。27 MHz 下建立余量仅 0.010 ns。
- **fazy V5.0.38** 将 PC 的 11 对 ALU 和 FF 放到对应槽位，简化乘移因子选择。相比 V5.0.37，CPU 和整机各减少 10 个 CLS，整机 Fmax 从 29.981 降至 29.600 MHz，跑分周期不变。
- **atto V7.1.16** 新增 [Yosys FPGA 综合与板级网表仿真](https://github.com/stonechs/TinyVexRiscv/blob/8cdf8cb642b398bfdc72f0a95bf6dab65ec0151a/docs/oss_fpga.md)。Gowin 默认配置复建为 327 CLS、33.320 MHz。CoreMark 和 Dhrystone 分别用 501,762 和 72,426 拍。

## FPGA 资源

### 开启 RV32C

资源列按 **CPU / 整机** 排列，均关闭中断。这些版本均使用 2 / 8 个 BSRAM 和 **0 / 0 个 DSP Core**。CPU CLS 包含与外设共享的位置，MUX 统计专用选择器。Fmax 取 Gowin 的整机布线后静态时序报告。V6.1.9 采用 20 MHz 约束，V6.1.6 至 V6.1.8 采用 23.75 MHz 约束，之前各行采用 16 MHz 约束。

| 版本 | CLS | LUT4 | FF | ALU | MUX | LUT4+ALU+MUX | Fmax（MHz） |
|---|---:|---:|---:|---:|---:|---:|---:|
| **[V6.1.9 S36](docs/project_status.md#clock20)** | **257 / 401** | **400 / 630** | **50 / 178** | **32 / 67** | **99 / 123** | **531 / 820** | **21.639** |
| [V6.1.8 S36](docs/asic_reports/asic_v6.1.8.md) | 257 / 401 | 400 / 630 | 50 / 178 | 32 / 67 | 99 / 123 | 531 / 820 | 23.757 |
| [V6.1.7 F2-E](docs/asic_reports/asic_v6.1.7.md) | 263 / 410 | 414 / 644 | 50 / 178 | 32 / 67 | 99 / 123 | 545 / 834 | 23.883 |
| [V6.1.6 F2](docs/asic_reports/asic_v6.1.6.md) | 268 / 414 | 429 / 659 | 50 / 178 | 32 / 67 | 99 / 123 | 560 / 849 | 24.571 |
| [V6.1.5 F2](docs/asic_reports/asic_v6.1.5.md) | 268 / 414 | 429 / 659 | 50 / 178 | 32 / 67 | 99 / 123 | 560 / 849 | 20.136 |
| [V6.1.4 D6](docs/asic_reports/asic_v6.1.4.md) | 275 / 425 | 441 / 671 | 50 / 178 | 32 / 67 | 99 / 123 | 572 / 861 | 18.420 |
| [V6.1.3 D6](docs/asic_reports/asic_v6.1.3.md) | 275 / 425 | 441 / 671 | 50 / 178 | 32 / 67 | 99 / 123 | 572 / 861 | 18.420 |
| [V6.1.2 E](docs/asic_reports/asic_v6.1.2_rvc_e.md) | 276 / 427 | 476 / 715 | 50 / 178 | 32 / 67 | 99 / 123 | 607 / 905 | 17.239 |
| [V6.1.1 D](docs/asic_reports/asic_v6.1.1_rvc_d.md) | 302 / 449 | 476 / 715 | 50 / 178 | 32 / 67 | 99 / 123 | 607 / 905 | 16.495 |
| [V6.1.0](docs/asic_reports/asic_v6.1.0_rvc.md) | 320 / 460 | 507 / 742 | 50 / 178 | 32 / 67 | 99 / 123 | 638 / 932 | 16.509 |

V6.1.8 S36 相比 V6.1.7 F2-E，CPU 和整机各减少 **14 个 LUT**，分别减少 **6 和 9 个 CLS**。整机 Fmax 从 23.883 降至 23.757 MHz，仍通过 23.75 MHz 时序检查。两项跑分的周期数不变。

### 关闭 RV32C（默认）

各版 CPU 均使用 2 个 BSRAM 和 **0 个 DSP Core**。MUX 统计布线网表中的专用选择器。合计列统计逻辑原语数量，CPU CLS 列估算实际占用的位置数，包含共享位置。Fmax 为整机布线结果。

| 版本 | CPU CLS | LUT4 | FF | ALU | MUX | LUT4+ALU+MUX | Fmax（MHz） |
|---|---:|---:|---:|---:|---:|---:|---:|
| **[V6.1.9](docs/project_status.md#clock20)** | **186** | **303** | **49** | **32** | **98** | **433** | **26.084** |
| [V6.1.4（V6.1.8 沿用）](docs/asic_reports/asic_v6.1.4.md) | 186 | 303 | 49 | 32 | 98 | 433 | 26.382 |
| [V6.0.41](docs/asic_reports/asic_v6.0.41.md) | 186 | 303 | 49 | 32 | 98 | 433 | 26.382 |
| [V6.0.40](docs/asic_reports/asic_v6.0.40.md) | 186 | 303 | 49 | 32 | 98 | 433 | 26.382 |
| [V6.0.39](docs/asic_reports/asic_v6.0.39.md) | 186 | 303 | 49 | 32 | 98 | 433 | 26.038 |
| [V6.0.38](docs/asic_reports/asic_v6.0.38.md) | 186 | 303 | 49 | 32 | 98 | 433 | 25.917 |
| [V6.0.37](docs/asic_reports/asic_v6.0.37.md) | 204 | 303 | 49 | 32 | 98 | 433 | 25.747 |
| [V6.0.36](docs/asic_reports/asic_v6.0.36.md) | 204 | 308 | 50 | 32 | 98 | 438 | 25.507 |
| [V6.0.35](docs/asic_reports/asic_v6.0.35.md) | 200 | 298 | 50 | 32 | 98 | 428 | 25.012 |
| [V6.0.34](docs/asic_reports/asic_v6.0.34.md) | 181 | 294 | 52 | 32 | 98 | 424 | 27.635 |
| [V6.0.33](docs/asic_reports/asic_v6.0.33.md) | 188 | 294 | 52 | 32 | 98 | 424 | 26.354 |
| [V6.0.32](docs/asic_reports/asic_v6.0.32.md) | 196 | 294 | 52 | 32 | 98 | 424 | 27.440 |
| [V6.0.31](docs/asic_reports/asic_v6.0.31.md) | 201 | 292 | 52 | 32 | 98 | 422 | 19.391 |
| [V6.0.30](docs/asic_reports/asic_v6.0.30.md) | 188 | 281 | 52 | 32 | 98 | 411 | 25.458 |
| [V6.0.29](docs/asic_reports/asic_v6.0.29.md) | 189 | 281 | 52 | 32 | 98 | 411 | 25.451 |
| [V6.0.28](docs/asic_reports/asic_v6.0.28.md) | 195 | 277 | 52 | 32 | 106 | 415 | 25.028 |
| [V6.0.27](docs/asic_reports/asic_v6.0.27.md) | 197 | 276 | 55 | 32 | 106 | 414 | 25.987 |
| [V6.0.26](docs/asic_reports/asic_v6.0.26.md) | 199 | 275 | 55 | 32 | 106 | 413 | 25.286 |
| [V6.0.25](docs/asic_reports/asic_v6.0.25.md) | 211 | 270 | 55 | 32 | 137 | 439 | 25.028 |
| [V6.0.24](docs/asic_reports/asic_v6.0.24.md) | 211 | 270 | 55 | 32 | 137 | 439 | 25.028 |
| [V6.0.23](docs/asic_reports/asic_v6.0.23.md) | 264 | 252 | 66 | 32 | 239 | 523 | 27.300 |

V6.0.23 采用 27 MHz 约束，其 CLS 和 MUX 来自 [V6.0.24 报告](docs/asic_reports/asic_v6.0.24.md)的基线审计。V6.0.24 至 V6.0.38 采用 [25 MHz 分阶段约束](script/fpga/iram_yrx_25.sdc)。V6.0.39 至 V6.0.41 的默认构建使用[网表生成的约束](script/fpga/state6_timing.py)，按 25.62 MHz 验收。

CPU 独占 168 个 CLS，与外设共享 18 个。整机保持 328 CLS。[布局脚本](script/fpga/compact_state6.py)使用参考布局固定 749 个逻辑实例的位置，并核对网表、位置和时序约束。

## ASIC 等效门数

每格按 **CPU / 整机** 列出整数 GE。V6.1.x 开启 RV32C，V6.0.x 关闭 RV32C，所有版本均关闭中断。主表将 32 × 32 位寄存器堆（RF）和同步读端口单列，两表均不计入 6 个 SP、JTAG 和 PLL 硬宏。

| 版本 | [Nangate45](docs/asic_nangate45.md) | [SKY130 HD](docs/asic_sky130.md) |
|---|---:|---:|
| **[V6.1.8](docs/asic_reports/asic_v6.1.8.md)** | **1,825 / 3,443** | **1,882 / 3,519** |
| [V6.1.7](docs/asic_reports/asic_v6.1.7.md) | 1,825 / 3,443 | 1,882 / 3,519 |
| [V6.1.6](docs/asic_reports/asic_v6.1.6.md) | 1,825 / 3,443 | 1,882 / 3,519 |
| [V6.1.5](docs/asic_reports/asic_v6.1.5.md) | 1,825 / 3,443 | 1,882 / 3,519 |
| [V6.1.4](docs/asic_reports/asic_v6.1.4.md) | 2,074 / 3,732 | 2,098 / 3,691 |
| [V6.1.3](docs/asic_reports/asic_v6.1.3.md) | 1,988 / 3,662 | 2,077 / 3,723 |
| [V6.1.2](docs/asic_reports/asic_v6.1.2_rvc_e.md) | 2,007 / 3,682 | 2,065 / 3,712 |
| [V6.1.1](docs/asic_reports/asic_v6.1.1_rvc_d.md) | 2,007 / 3,682 | 2,065 / 3,712 |
| [V6.1.0](docs/asic_reports/asic_v6.1.0_rvc.md) | 2,004 / 3,678 | 2,107 / 3,753 |
| [V6.0.41](docs/asic_reports/asic_v6.0.41.md) / [V6.0.40](docs/asic_reports/asic_v6.0.40.md) (RV32C 关闭) | 1,635 / 3,236 | 1,699 / 3,267 |

RF 单列时，Nangate45 的 CPU 从 V6.1.0 的 2,004 GE 降至 V6.1.8 的 **1,825 GE**（减少 8.93%），整机从 3,678 GE 降至 **3,443 GE**。与关闭 RV32C 的 V6.0.41 相比，V6.1.8 的 CPU 多 190 GE。

各版差异也受综合流程影响。V6.1.3 采用发布时的 C2 RTL，V6.1.4 采用 D6 网表，V6.1.5 改用分层 C2 RTL、库内全加器和 SAT 优化，详见[映射对比](docs/asic_reports/asic_v6.1.5.md)。V6.1.6、V6.1.7 的 C2 RTL 与 V6.1.5 逐字节相同，沿用同一组测量结果。V6.1.8 沿用相同的 C2 RTL，重新运行标准单元映射。

<details>
<summary>包含标准单元实现的寄存器堆（CPU / 整机，GE）</summary>

| 版本 | [Nangate45](docs/asic_nangate45.md) | [SKY130 HD](docs/asic_sky130.md) |
|---|---:|---:|
| **[V6.1.8](docs/asic_reports/asic_v6.1.8.md)** | **15,209 / 16,827** | **15,824 / 17,460** |
| [V6.1.7](docs/asic_reports/asic_v6.1.7.md) | 15,209 / 16,827 | 15,824 / 17,460 |
| [V6.1.6](docs/asic_reports/asic_v6.1.6.md) | 15,209 / 16,827 | 15,824 / 17,460 |
| [V6.1.5](docs/asic_reports/asic_v6.1.5.md) | 15,209 / 16,827 | 15,824 / 17,460 |
| [V6.1.4](docs/asic_reports/asic_v6.1.4.md) | 15,453 / 17,111 | 16,095 / 17,688 |
| [V6.1.3](docs/asic_reports/asic_v6.1.3.md) | 15,449 / 17,123 | 16,086 / 17,732 |
| [V6.1.2](docs/asic_reports/asic_v6.1.2_rvc_e.md) | 15,455 / 17,130 | 16,059 / 17,705 |
| [V6.1.1](docs/asic_reports/asic_v6.1.1_rvc_d.md) | 15,455 / 17,130 | 16,059 / 17,705 |
| [V6.1.0](docs/asic_reports/asic_v6.1.0_rvc.md) | 15,454 / 17,129 | 16,114 / 17,761 |
| [V6.0.41](docs/asic_reports/asic_v6.0.41.md) / [V6.0.40](docs/asic_reports/asic_v6.0.40.md) (RV32C 关闭) | 15,300 / 16,902 | 15,563 / 17,134 |

</details>

Yosys + ABC 映射后，Nangate45 和 SKY130 HD 分别以 `NAND2_X1` 和 `sky130_fd_sc_hd__nand2_1` 为 1 GE。不同工艺的 GE 比值不能直接换算成芯片面积比。

### V6.1.8 CPU 后端验证（Nangate45，实验性）

**仅供研究。** 两份 CPU 版图均通过典型工艺角下的 100 MHz 布线后时序复查。本次仅验证开启 RV32C 的 CPU（13 位 PC，关闭中断），未对整机、指令 SRAM 和数据 SRAM 阵列做物理实现。[Nangate45](https://github.com/The-OpenROAD-Project/OpenROAD-flow-scripts/blob/81d3e8f335dfeac866a6e60726a3b3be13dd0e12/flow/platforms/nangate45/README.md) 是不可流片的研究库，本次未做版图与原理图一致性检查（LVS）或多工艺角签核。

| RF 单列 · 66 × 66 µm | RF 展开 · 172 × 172 µm |
|:---:|:---:|
| [![CPU 金属层布线图，RF 仅保留接口](docs/asic_reports/asic_v6.1.8_ng45_route_rf_ports_preview.png)](docs/asic_reports/asic_v6.1.8_ng45_route_rf_ports.png) | [![CPU 金属层布线图，RF 展开为标准单元](docs/asic_reports/asic_v6.1.8_ng45_route_rf_cells_preview.png)](docs/asic_reports/asic_v6.1.8_ng45_route_rf_cells.png) |

两图由各自的 GDS 版图生成，按等宽显示，物理比例不同。点击图片查看 2,000 × 2,000 像素原图。

| CPU 指标 | RF 单列，仅保留读写接口 | RF 展开为标准单元 |
|---|---:|---:|
| 映射后、驱动修复前（GE） | 1,825 | 15,209 |
| [驱动修复后、布局前](docs/asic_reports/asic_v6.1.8_ng45.md)（GE） | 1,854 | 15,524 |
| **布线后逻辑（GE）** | **2,009** | **16,150** |
| 版图尺寸（µm） | 66 × 66 | 172 × 172 |
| 建立时序频率上限，布局前 → 布线后（MHz） | 108.920 → **107.861** | 108.053 → **106.718** |
| 100 MHz 建立 / 保持裕量（ns） | +0.364 / +0.032 | +0.315 / +0.024 |
| OpenROAD 布线违规 / KLayout 版图 DRC 违规 | 0 / 0 | 0 / 0 |

OpenROAD 按 **25 MHz** 约束布局布线。随后用 OpenSTA 在同一版图上复查 **100 MHz** 时序，并扫描时钟周期求建立时序上限。分析采用 OpenRCX 提取的寄生参数和传播时钟，工艺角为 TT、1.10 V、25 °C，SRAM 读取延迟按阵列 0.50 ns 加输出驱动延迟计算。布线后 GE 计入时钟树和时序修复缓冲器，排除填充与行端单元。RF 展开版包含 1,024 个存储触发器及其读写逻辑。

## 跑分

两种配置的 RTL 仿真周期数一致。总分分别按通过静态时序检查的频率和 Gowin 整机 Fmax 折算。CoreMark 只跑一轮，未达到正式计分时长。

| 版本 | 测试 | 周期 | 退休指令 | 每 MHz | 验收频率下总分 | Fmax 下总分 |
|---|---|---:|---:|---:|---:|---:|
| V6.1.8 RVC | CoreMark Zmmul `-O3` | 700,598 | 250,881 | 1.427352 | 33.900 | 33.910 |
| V6.1.8 RVC | Dhrystone × 100 (DMIPS) | 73,826 | 36,213 | 0.770937 | 18.310 | 18.315 |
| V6.1.8 RVI¹ | CoreMark Zmmul `-O3` | 700,598 | 250,881 | 1.427352 | 36.569 | 37.656 |
| V6.1.8 RVI¹ | Dhrystone × 100 (DMIPS) | 73,826 | 36,213 | 0.770937 | 19.751 | 20.339 |

[V6.1.8 压缩版](docs/asic_reports/asic_v6.1.8.md)的验收频率和 Fmax 分别为 23.75 和 23.757 MHz。[Tang Nano 4K 实测](docs/asic_reports/asic_v6.1.8_board.md)中，CoreMark 和 Dhrystone 各跑 5 次，周期数均与 RTL 一致。¹ 默认 RVI 沿用 [V6.1.4 复测](docs/asic_reports/asic_v6.1.4.md)的 25.62 和 26.382 MHz。[V6.0.41 实板](docs/asic_reports/asic_v6.0.41_board.md)读回周期与 RTL 一致。板载 PLL 标称 27 MHz，两种配置均未通过 27 MHz 静态时序验收。

## 历史版本 ASIC 频率估算（`e55e3af8`）

该下降沿取指版本经 OpenSTA 同步建立时序分析，估算最高频率为 **CPU 单独 151.47 MHz**、**整机 123.42 MHz**。

以上仅为布局布线前的估算。采用 Nangate45（TT、1.10 V、25 °C），寄存器堆展开为标准单元，假设 SRAM 读取延迟为 0.50 ns。部分高扇出网络超出库限制，整机仍有 9 个异步复位移除违例。两个频率均未经时序签核或硅片实测。

## 默认配置

- RV32I + Zmmul，支持 MUL、MULH、MULHSU、MULHU，无除法和取余
- 无外部停顿时，移位量 N 用 1 + min(N, 32 − N) 拍 EX，MUL 按 rs1 无符号值分为 8、16、32 拍 EX，三种高半乘法用 33 拍 EX。最后再用一拍 MEM。直接跳转在 PC 计算阶段复用加法器，JALR 使用原 rs1 和立即数。
- 默认关闭 IRQ，目标 Tang Nano 4K

系统使用 13 位 PC、8 KiB 指令 RAM、4 KiB 数据 RAM 和 32 位计时器，支持 JTAG 加载与状态读回。

默认板级配置要求 MEM 在一拍内完成。Load 数据须在下降沿写回前有效，重定向目标必须在同一下降沿被接受，之后不再重试。独立集成时须在下降沿寄存 `iBus.cmd.valid && iBus.cmd.ready`，并将结果送回 `iBus.rsp.valid`。需要延迟读响应或重定向重试时，使用 `-Ff50 acb`。

## 指令验证与豁免

### V6.1.8 压缩版

[S36 正式布线网表](docs/asic_reports/asic_v6.1.8.md)重放 **237 份固件，235 份通过，2 份豁免**。结果 CSV 与 V6.1.7 逐字节一致。另通过 RTL 和布线后的跨字取指、PC+2 / PC+4、乘移测试及 S36 等价检查。[实板重放](docs/asic_reports/asic_v6.1.8_board_isa.csv)的 237 份固件状态和结果编号均与网表一致，保留原有两项豁免。

[V6.1.5 的 C2 与 F2 对照](docs/asic_reports/asic_v6.1.5_isa.md)在两个半字位置各验证 3,127 个 Zca 用例。27 项 C2 有界形式化检查均在该版通过。[逐固件数据](docs/asic_reports/asic_v6.1.5_isa.csv) · [形式化结果](docs/asic_reports/asic_v6.1.5_formal.csv)

### V6.0.41 非压缩版

V6.0.41 默认配置（PC13、关闭 IRQ）在整机 RTL 仿真和 Tang Nano 4K 上各运行 111 个固件。两端的固件哈希、状态和用例编号全部一致。项目验收结果为 **109 项通过、2 项豁免**。CPU 的 15 项形式化检查单独统计。

| 测试集 | 本轮范围 | 验证结果 |
|---|---|---|
| riscv-tests | 43 个 RV32UI 用例及 4 条 Zmmul 乘法指令 | 两端各 45 项通过、2 项豁免，乘法 4/4 通过 |
| riscv-arch-test | 提取 25 条指令的 8,396 个 ACT4 向量，用本地参考模型核对 | 两端各 48/48 个固件通过 |
| riscv-dv | 复用 PyGen 选指令方法，16 个种子覆盖 23 条指令、4,096 次运算 | 两端各 16/16 个固件通过 |
| riscv-formal | 使用上游指令模型和 Yosys SAT 检查 CPU 从 EX 到 MEM 的写回 | 15/15 条指令通过 |

**两项豁免均保留原始失败记录。** 仅适用于当前 PC13 配置。

- `rv32ui-ma_data` 要求非对齐访存。固件必须将半字按 2 字节、字按 4 字节对齐。当前硬件不会可靠地报告非对齐异常，可能静默读错或写错数据。
- `rv32ui-fence_i` 要求执行刚写入数据 RAM 的代码。当前指令与数据 RAM 分离，数据 RAM 不可执行，未声明 Zifencei 扩展。普通 `fence` 测试通过。

本轮未运行完整的 ACT4/Sail、UVM 或全核 RVFI 验证，结果不代表 RISC-V 官方认证。[验证报告与复现步骤](docs/asic_reports/asic_v6.0.41_isa.md) · [固件原始结果](docs/asic_reports/asic_v6.0.41_isa.csv) · [形式化结果](docs/asic_reports/asic_v6.0.41_formal.csv)

## 可选外部中断

`-InterruptEnable` 在构建时启用中断，省略时关闭。默认的 13 位 PC 下，运行 `./script/fpga/build.ps1 -InterruptEnable -SkipArea` 生成 `build/asic_v619_irq_soc`，自动使用六位流水状态、单 EPC 和 GPIO 共用同步器。旧版对照可加 `-IrqStage base`。

`irq_pin` 为高电平有效输入。固件须在 `0x20` 安排中断入口，使用 `MRET` 返回。默认闪灯固件没有中断服务程序。没有软件使能位或事件锁存，外设须保持请求至响应并在返回前撤销。

## 构建与测试

以下命令适用于当前 V6.1.9 源码的默认非压缩配置。输出目录由 `VERSION` 决定。按[环境说明](docs/environment.md)配置工具。`-SkipArea` 将 FPGA 验证和ASIC 评估分开执行。省略时，Gowin 构建成功后自动评估 Nangate45。SKY130 HD 仍需单独运行。

```powershell
./script/fpga/build.ps1 -SkipArea
./script/fpga/firmware.ps1 -CoreMarkO3
$design = 'build/asic_v619_soc'
$env:MAKEFLAGS='VM_PARALLEL_BUILDS=0'
python -B script/fpga/benchmark.py $design --coremark-o3
./script/fpga/test_shift.ps1 -Design $design
./script/fpga/test_pc_width.ps1 -PcWidth 13 -Design $design
python -B tests/asic/feedback_guard.py
python -B script/fpga/state6_timing.py check $design --mhz 20
python -B tests/asic/state6_timing_test.py $design
python -B script/asic/nangate45.py $design
python -B script/asic/nangate45.py $design --tech sky130
```

默认构建先在 `build/asic_v619_soc_guide` 生成 25 MHz 参考布局，再从参考网表生成 20 MHz 约束并将紧凑布局写入 `build/asic_v619_soc`。请使用新的输出目录。仅需参考布局时使用 `-Ff50 state6`。Java 17、sbt 和 Gowin 的路径可用参数覆盖。若 Verilator 编译预编译头时磁盘空间不足，见[低空间构建方法](docs/known_failures.md)。

跑分结果写入 `bench/o3_results.json`。默认 PC13、IRQ 关闭构建使用 `state6`，CPU 占 49 FF。`-Compact25` 和 `-Reuse25` 仍选用 V6.0.36 的 50 FF 配置。复现 APB 版本请使用标签 `asic-v6.0.35`。详见[复现步骤](docs/asic_reports/asic_v6.0.41.md#验证与复现)。

## 实验性 Yosys FPGA 输出

感谢 [@tansiret](https://github.com/tansiret) 在 [PR #1](https://github.com/stonechs/TinyVexRiscv/pull/1) 中提供 OSS CAD Suite 构建流程和专用 TAP 接法。AsicNano 将其适配到 PC13 无中断配置。两条流程都在系统时钟沿采样 PLL 锁定状态。默认构建仍使用 Gowin。

```powershell
./script/fpga/build.ps1 -OssCad
./script/fpga/build.ps1 -OssCad -CompressedEnable
```

两条命令分别在 `build/asic_v619_oss_synth/fpga` 和 `build/asic_v619_oss_rvc_synth/fpga` 下生成 `synth.json` 与 `gate.v`。可用 `OSS_CAD_SUITE` 指定安装目录。压缩版使用分层 C2 RTL，无需 Gowin 或 RVC 映射网表。

加 `-OssRoute` 后，nextpnr 按 20 MHz 检查时序，失败时停止生成位流。[V6.1.4 实测](docs/asic_reports/asic_v6.1.4.md)中，默认版和压缩版分别为 18.687 和 10.500 MHz，均有保持违例。V6.1.8 的下载位流和上方时序数据来自 Gowin。

## 源码

[AsicNano V6.1.9 硬件源码](src) · [CPU 与 SoC 的 Scala 源码](src/fazy/scala) · [Tang Nano 4K 板级 RTL 与约束](src/board/tangnano4k/rtl) · [JTAG 加载器](src/board/tangnano4k/rtl/jtag_user1_word_loader_sync_ip.v) · [FPGA](script/fpga) · [ASIC](script/asic) · [Liberty](third_party/asic)

AsicNano 从 [Fazy V5.0.29](https://github.com/stonechs/TinyVexRiscv/releases/tag/fazy-v5.0.29) 发布后的[源码整理提交 `9cd70778`](https://github.com/stonechs/TinyVexRiscv/tree/9cd70778f41a51c5c6152403b3ac0a008d731ea3) 分出。两个设计的差异见 [V6.0.0 基线对比](docs/asic_baseline.md)。

## 上游版本与鸣谢

构建使用仓库内的 [VexRiscv 源码快照](src/upstream/vexriscv)，对应上游 [SpinalHDL/VexRiscv 提交 `baf7dc82`](https://github.com/SpinalHDL/VexRiscv/tree/baf7dc82f855eddaf5b0a20a6802c526f127e38a)。AsicNano 的 SoC 基于该版本的 [Murax 参考设计](https://github.com/SpinalHDL/VexRiscv/blob/baf7dc82f855eddaf5b0a20a6802c526f127e38a/src/main/scala/vexriscv/demo/Murax.scala) 改造。

感谢 SpinalHDL 和 VexRiscv 的贡献者提供硬件描述语言、处理器框架和 Murax 示例。

[VexRiscv MIT 许可证](src/upstream/vexriscv/LICENSE)
