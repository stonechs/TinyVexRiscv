# AsicNano V6.1.8

![AsicNano V6.0.41 CPU 的 ASIC 等效门数为 Nangate45 1,635 GE、SAED32 1,504 GE、SKY130 HD 1,699 GE。FPGA 上 CPU 使用 303 LUT4、49 FF、32 ALU、0 DSP Core。RTL 仿真短测为 1.427352 CoreMark/MHz、0.770937 DMIPS/MHz。](docs/asic_reports/asic_v6.0.41_resources.svg)

*V6.0.41 默认 CPU 配置，压缩指令和中断关闭。等效门数不含寄存器堆。*

![AsicNano V6.1.8 压缩模式 CPU。Nangate45 1,825 GE、SAED32 1,644 GE、SKY130 HD 1,882 GE。FPGA 使用 400 LUT4、50 FF、32 ALU、0 DSP Core。RTL 仿真短测为 1.427352 CoreMark/MHz、0.770937 DMIPS/MHz。](docs/asic_reports/asic_v6.1.8_rvc_resources.svg)

*V6.1.8 压缩模式，开启 RV32C，关闭中断。FPGA 用 Gowin 实现 S36，ASIC 用 Yosys 和 ABC 映射 C2，等效门数不含寄存器堆。*

### 独立 CPU 对比

![AsicNano、VexRiscv Micro、SERV 和 QERV 的七组配置。AsicNano RVI 的 SKY130 HD 逻辑门数最低，为 1,715 GE，FF 最少，为 49 个。两种 AsicNano 配置的 CoreMark/MHz 均以 1.427352 领先。](docs/asic_reports/asic_v6.1.8_cpu_comparison.svg)

红色标出各项最优值，含并列。图中各核使用相同流程独立综合，GE 不含寄存器堆。上方两张红字表采用正式整机优化后的 CPU 数据，因此资源数有所不同。跑分来自 RTL 仿真短测。[完整数据与测试方法](docs/AsicNano_cpu_comparison.md)

[中间 Verilog](dist/V6.1.8/AsicNano-V6.1.8-RVC-F2-Verilog.zip) · [Gowin 工程与位流](dist/V6.1.8/AsicNano-V6.1.8-RVC-F2-Gowin.zip) · [SHA-256](dist/V6.1.8/SHA256SUMS.txt) · [验证报告](docs/asic_reports/asic_v6.1.8.md)

## Gowin 压缩版构建

执行 `./script/asic/build.ps1 -CompressedEnable` 即可启用 RV32C。PC13 无中断配置默认采用 S36，纯译码占 **141 LUT**，含阶段控制的扩展译码占 **159 LUT**，CPU / 整机占 **400 / 630 LUT**、257 / 401 CLS。输出目录为 `build/asic_v618_rvc_f2_soc`。加 `-RvcLegacyD6` 或 `-RvcLegacyE` 可复建旧版。中断版沿用独立实现。

S36 保留 C.NOP。相对 V6.1.6，等价检查排除了 362 个 HINT、0x0000 和 C.EBREAK。E 参考版在 63 个 C.LUI x0 HINT、0x0000 和 C.EBREAK 上存在内部观察差异。参数 -RvcLegacyE 选择的是早期布局方案。

**SAED32 面积与时序**在日常构建中只跑默认配置。指定 `-EPost` 或发布时用 `-Release`，同时运行默认和 E_post。两份结果分别保存在 `saed32/` 和 `saed32/E_post/`。时序是固定转换时间的布线前估算，详见[双配置对照及限制](docs/asic_reports/asic_v6.1.8_timing.md)。

**压缩版通过 23.75 MHz 静态时序检查。** 构建时自动生成 SAT 验证的假路径约束，另沿用下一次取指的建立检查豁免。Gowin 摘要为 23.757 MHz，RF 地址裕量仅 +0.002 ns，本版按 23.75 MHz 验收。板载 PLL 仍为 27 MHz，未上板。详见[时序验证](docs/asic_reports/asic_v6.1.8.md)。

## V6.0.41 参考配置

[下载上一版 V6.0.34 工程、位流、跑分程序与快速指南](https://github.com/stonechs/TinyVexRiscv/releases/tag/asic-v6.0.34)

**中文** · [English](README.md) · [验证报告](docs/asic_reports/asic_v6.0.41.md) · [指令验证与豁免](#指令验证与豁免) · [V6.0.19 至 V6.0.22 对比](docs/asic_reports/asic_v6.0.19_to_v6.0.22.md) · [初始基线](docs/asic_baseline.md)

**V6.0.23 CPU 与 SoC 设计说明** · [中文版 PDF](docs/AsicNano_cpu_design_v6023.pdf) · [English PDF](docs/AsicNano_cpu_design_v6023.en.pdf) · [设计与优化复盘](docs/AsicNano_design_and_optimization.md)

AsicNano 是以 **ASIC 面积优化**为目标的 RV32I + Zmmul 处理器。采用三级流水线，普通指令每 2 拍发射 1 条。乘法与移位共用 32 位整数加减法器和写回寄存器，**FPGA 实现不使用 DSP Core**。

V6.0.41 默认关闭中断，CPU 保持 **186 CLS、49 FF**。开启外部中断后，CPU 使用 64 FF，比 V6.0.40 中断版少 14 个。

**[默认配置通过 25.62 MHz 时序检查](docs/asic_reports/asic_v6.0.41.md)**，中断版通过 21.75 MHz。板级 PLL 仍输出 27 MHz，两种配置均未通过 27 MHz 时序验收。[实板跑分及中断回环测试通过](docs/asic_reports/asic_v6.0.41_board.md)。

*V6.0.23 流水线示意图*

![AsicNano V6.0.23 三级流水线，展示 ID、EX、MEM/WB、共享加减法器、写回字反馈和下降沿写回。](docs/asic_reports/asic_v6.0.23_pipeline.zh.png)

## 选择适合的分支

四个设计都采用译码（ID）、执行（EX）、访存与写回（MEM）三级流水线。发射间隔指取指就绪、无额外停顿时，相邻两条独立普通指令进入 EX 的间隔。以下将本版与其他分支截至 2026-12-29 的默认版本对比。

| 分支 | 适用场景 | 发射间隔 | 流水线设计 |
|---|---|---|---|
| **AsicNano** | 缩小 ASIC 核心面积，或 FPGA 没有空闲 DSP | 2 拍 | EX 与 MEM 交替，复用整数加减法器和写回寄存器 |
| [area](https://github.com/stonechs/TinyVexRiscv/tree/area) | 优先提高 FPGA 吞吐率 | 1 拍 | MEM 结果就绪后，可直接旁路到下一条指令的 RS1 或 RS2 |
| [fazy](https://github.com/stonechs/TinyVexRiscv/tree/fazy) | 保持每拍发射，同时节省 FPGA 逻辑 | 1 拍 | EX 与 MEM 重叠，遇到写后读（RAW）依赖时等待前一条指令写回 |
| [atto](https://github.com/stonechs/TinyVexRiscv/tree/atto) | 优先节省 FPGA 触发器 | 2 拍 | EX 与 MEM 交替，指令 RAM 保持当前指令，DSP 内部寄存器保存译码结果 |

### FPGA 资源与 Fmax

各版本均使用 Tang Nano 4K。资源列按 CPU 统计，**LUT4** 列将 Gowin 报告的 LUT1 至 LUT4 每个实例计为一个单元。Fmax 取整机布线后的静态时序分析结果。AsicNano 采用 25.62 MHz 分阶段约束，其他分支采用 27 MHz 约束。

| 分支与版本 | LUT4 | FF | ALU | DSP 原语 | Fmax（MHz） |
|---|---:|---:|---:|---|---:|
| [AsicNano V6.0.41](docs/asic_reports/asic_v6.0.41.md) | **303** | 49 | 32 | **0** | 26.382 |
| [area V4.8.62](https://github.com/stonechs/TinyVexRiscv/blob/a9f053bfec1358d1090ccff6c5ce7ef3291714a5/docs/v4_reports/official_v4862.md) | 487 | 102 | **11** | 2 × MULTALU36X18 | 27.007 |
| [fazy V5.0.36](https://github.com/stonechs/TinyVexRiscv/blob/e92c2c2ff7bcdacc9d0dd148abf2097d9d44143c/docs/fazy_reports/fazy_v5.0.36.md) | 310 | 55 | **11** | 2 × MULTALU36X18 | 29.431 |
| [atto V7.1.7](https://github.com/stonechs/TinyVexRiscv/blob/7c49fd9cc8b656450e9dee4b9544a1513b080e63/EXPERIMENT.md) | 339 | **15** | **11** | 2 × MULTALU36X18 | **33.452** |

area、fazy 和 atto 各用两个 `MULTALU36X18` 原语，每个设计占一个物理 DSP 块。**AsicNano 不使用 DSP Core**，与 atto V7.1.7 相比少用 36 个 LUT4，多用 34 个 FF。

### 每 MHz 跑分与 27 MHz 总分

以下为 RTL 仿真短测结果，CoreMark（Zmmul `-O3`）运行 1 次，Dhrystone 运行 100 次。27 MHz 两列按同一频率折算。AsicNano 通过 25.62 MHz 验收，27 MHz 数字仅供比较，其他三个分支通过了 27 MHz 时序检查。

| 分支与版本 | CoreMark/MHz | DMIPS/MHz | CoreMark @ 27 MHz | DMIPS @ 27 MHz |
|---|---:|---:|---:|---:|
| AsicNano V6.0.41 | 1.427352 | 0.770937 | 38.54 | 20.82 |
| area V4.8.62 | **3.844483** | **1.489342** | **103.80** | **40.21** |
| fazy V5.0.36 | 2.898064 | 1.190296 | 78.25 | 32.14 |
| atto V7.1.7 | 1.992973 | 0.785828 | 53.81 | 21.22 |

例如，`ADD x3, x1, x2` 后紧跟 `SUB x4, x3, x5` 时，area 可将加法结果直接送给减法指令，fazy 需要等待写回。表中 area 的 CPU 比 fazy 多用 177 个 LUT4 和 47 个 FF，CoreMark/MHz 高约 32.7%。

### 各分支近期改动

- **area V4.8.62** 调整共享 PC 加法器的进位链，整机 Fmax 从 25.608 提升到 27.007 MHz。27 MHz 下建立余量仅 0.010 ns。
- **fazy V5.0.36** 的默认版关闭 IRQ，RTL 与 V5.0.35 相同。本次让 IRQ 版也用同一个物理 DSP 块完成整数加减、乘法和移位。与 V5.0.35 的 IRQ 版相比，CPU 的 ALU 从 43 减至 11，FF 从 80 减至 69，LUT4 从 316 增至 333。IRQ 版整机 Fmax 为 29.365 MHz。
- **atto V7.1.7** 复用 PC 基址并重排 DSP 预装字段。相比 V7.1.6，CPU 少用 1 个 LUT4 和 2 个专用 MUX，仍使用 15 个逻辑 FF。Fmax 从 30.568 提升至 33.452 MHz。两项跑分周期数保持不变。

## FPGA 资源

### 开启 RV32C

资源列按 **CPU / 整机** 排列，均关闭中断。九个版本均使用 2 / 8 个 BSRAM 和 **0 / 0 个 DSP Core**。CPU CLS 包含与外设共享的位置，MUX 统计专用选择器。Fmax 取 Gowin 的整机布线后静态时序报告。V6.1.6 至 V6.1.8 采用 23.75 MHz 约束，之前各行采用 16 MHz 约束。

| 版本 | CLS | LUT4 | FF | ALU | MUX | LUT4+ALU+MUX | Fmax（MHz） |
|---|---:|---:|---:|---:|---:|---:|---:|
| **[V6.1.8 S36](docs/asic_reports/asic_v6.1.8.md)** | **257 / 401** | **400 / 630** | **50 / 178** | **32 / 67** | **99 / 123** | **531 / 820** | **23.757** |
| [V6.1.7 F2-E](docs/asic_reports/asic_v6.1.7.md) | 263 / 410 | 414 / 644 | 50 / 178 | 32 / 67 | 99 / 123 | 545 / 834 | 23.883 |
| [V6.1.6 F2](docs/asic_reports/asic_v6.1.6.md) | 268 / 414 | 429 / 659 | 50 / 178 | 32 / 67 | 99 / 123 | 560 / 849 | 24.571 |
| [V6.1.5 F2](docs/asic_reports/asic_v6.1.5.md) | 268 / 414 | 429 / 659 | 50 / 178 | 32 / 67 | 99 / 123 | 560 / 849 | 20.136 |
| [V6.1.4 D6](docs/asic_reports/asic_v6.1.4.md) | 275 / 425 | 441 / 671 | 50 / 178 | 32 / 67 | 99 / 123 | 572 / 861 | 18.420 |
| [V6.1.3 D6](docs/asic_reports/asic_v6.1.3.md) | 275 / 425 | 441 / 671 | 50 / 178 | 32 / 67 | 99 / 123 | 572 / 861 | 18.420 |
| [V6.1.2 E](docs/asic_reports/asic_v6.1.2_rvc_e.md) | 276 / 427 | 476 / 715 | 50 / 178 | 32 / 67 | 99 / 123 | 607 / 905 | 17.239 |
| [V6.1.1 D](docs/asic_reports/asic_v6.1.1_rvc_d.md) | 302 / 449 | 476 / 715 | 50 / 178 | 32 / 67 | 99 / 123 | 607 / 905 | 16.495 |
| [V6.1.0](docs/asic_reports/asic_v6.1.0_rvc.md) | 320 / 460 | 507 / 742 | 50 / 178 | 32 / 67 | 99 / 123 | 638 / 932 | 16.509 |

与 V6.1.4 D6 相比，V6.1.5 F2 的 CPU 和整机各节省 12 个 LUT4，分别减少 7 和 11 个 CLS。整机 Fmax 从 18.420 MHz 提升到 **20.136 MHz**，仍低于板载 PLL 的 27 MHz。

### 关闭 RV32C（默认）

各版 CPU 均使用 2 个 BSRAM 和 **0 个 DSP Core**。MUX 统计布线网表中的专用选择器。合计列统计逻辑原语数量，CPU CLS 列估算实际占用的位置数，包含共享位置。Fmax 为整机布线结果。

| 版本 | CPU CLS | LUT4 | FF | ALU | MUX | LUT4+ALU+MUX | Fmax（MHz） |
|---|---:|---:|---:|---:|---:|---:|---:|
| **[V6.0.41](docs/asic_reports/asic_v6.0.41.md)** | **186** | **303** | **49** | **32** | **98** | **433** | **26.382** |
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

V6.0.23 采用 27 MHz 约束，其 CLS 和 MUX 来自 [V6.0.24 报告](docs/asic_reports/asic_v6.0.24.md)的基线审计。V6.0.24 至 V6.0.38 采用 [25 MHz 分阶段约束](script/asic/iram_yrx_25.sdc)。V6.0.39 至 V6.0.41 的默认构建使用[网表生成的约束](script/asic/state6_timing.py)，按 25.62 MHz 验收。

CPU 独占 168 个 CLS，与外设共享 18 个。整机保持 328 CLS。[布局脚本](script/asic/compact_state6.py)使用参考布局固定 749 个逻辑实例的位置，并核对网表、位置和时序约束。

## ASIC 等效门数

每格按 **CPU / 整机** 列出整数 GE。V6.1.x 开启 RV32C，V6.0.x 关闭 RV32C，所有版本均关闭中断。主表将 32 × 32 位寄存器堆（RF）和同步读端口单列，两表均不计入 6 个 SP、JTAG 和 PLL 硬宏。

| 版本 | [SAED32 RVT SS](docs/asic_saed32.md) | [Nangate45](docs/asic_nangate45.md) | [SKY130 HD](docs/asic_sky130.md) |
|---|---:|---:|---:|
| **[V6.1.8](docs/asic_reports/asic_v6.1.8.md)** | **1,644 / 3,113** | **1,825 / 3,443** | **1,882 / 3,519** |
| [V6.1.7](docs/asic_reports/asic_v6.1.7.md) | 1,644 / 3,113 | 1,825 / 3,443 | 1,882 / 3,519 |
| [V6.1.6](docs/asic_reports/asic_v6.1.6.md) | 1,644 / 3,113 | 1,825 / 3,443 | 1,882 / 3,519 |
| [V6.1.5](docs/asic_reports/asic_v6.1.5.md) | 1,644 / 3,113 | 1,825 / 3,443 | 1,882 / 3,519 |
| [V6.1.4](docs/asic_reports/asic_v6.1.4.md) | 1,943 / 3,509 | 2,074 / 3,732 | 2,098 / 3,691 |
| [V6.1.3](docs/asic_reports/asic_v6.1.3.md) | 1,868 / 3,399 | 1,988 / 3,662 | 2,077 / 3,723 |
| [V6.1.2](docs/asic_reports/asic_v6.1.2_rvc_e.md) | 1,854 / 3,384 | 2,007 / 3,682 | 2,065 / 3,712 |
| [V6.1.1](docs/asic_reports/asic_v6.1.1_rvc_d.md) | 1,854 / 3,384 | 2,007 / 3,682 | 2,065 / 3,712 |
| [V6.1.0](docs/asic_reports/asic_v6.1.0_rvc.md) | 1,878 / 3,408 | 2,004 / 3,678 | 2,107 / 3,753 |
| [V6.0.41](docs/asic_reports/asic_v6.0.41.md) / [V6.0.40](docs/asic_reports/asic_v6.0.40.md) (RV32C 关闭) | 1,504 / 2,945 | 1,635 / 3,236 | 1,699 / 3,267 |

从 V6.1.0 到 V6.1.8，SAED32 的 CPU 从 1,878 降至 **1,644 GE**（减少 12.46%），整机从 3,408 降至 **3,113 GE**。与关闭 RV32C 的 V6.0.41 相比，V6.1.8 的 CPU 多 140 GE。

各版差异也受综合流程影响。V6.1.3 采用发布时的 C2 RTL，V6.1.4 采用 D6 网表，V6.1.5 改用分层 C2 RTL、库内全加器和 SAT 优化，详见[三库对比](docs/asic_reports/asic_v6.1.5.md)。V6.1.6、V6.1.7 的 C2 RTL 与 V6.1.5 逐字节相同，沿用同一组测量结果。V6.1.8 沿用相同的 C2 RTL，重新运行三库映射。

<details>
<summary>包含标准单元实现的寄存器堆（CPU / 整机，GE）</summary>

| 版本 | [SAED32 RVT SS](docs/asic_saed32.md) | [Nangate45](docs/asic_nangate45.md) | [SKY130 HD](docs/asic_sky130.md) |
|---|---:|---:|---:|
| **[V6.1.8](docs/asic_reports/asic_v6.1.8.md)** | **11,430 / 12,900** | **15,209 / 16,827** | **15,824 / 17,460** |
| [V6.1.7](docs/asic_reports/asic_v6.1.7.md) | 11,430 / 12,900 | 15,209 / 16,827 | 15,824 / 17,460 |
| [V6.1.6](docs/asic_reports/asic_v6.1.6.md) | 11,430 / 12,900 | 15,209 / 16,827 | 15,824 / 17,460 |
| [V6.1.5](docs/asic_reports/asic_v6.1.5.md) | 11,430 / 12,900 | 15,209 / 16,827 | 15,824 / 17,460 |
| [V6.1.4](docs/asic_reports/asic_v6.1.4.md) | 11,869 / 13,434 | 15,453 / 17,111 | 16,095 / 17,688 |
| [V6.1.3](docs/asic_reports/asic_v6.1.3.md) | 11,654 / 13,185 | 15,449 / 17,123 | 16,086 / 17,732 |
| [V6.1.2](docs/asic_reports/asic_v6.1.2_rvc_e.md) | 11,756 / 13,287 | 15,455 / 17,130 | 16,059 / 17,705 |
| [V6.1.1](docs/asic_reports/asic_v6.1.1_rvc_d.md) | 11,756 / 13,287 | 15,455 / 17,130 | 16,059 / 17,705 |
| [V6.1.0](docs/asic_reports/asic_v6.1.0_rvc.md) | 11,814 / 13,344 | 15,454 / 17,129 | 16,114 / 17,761 |
| [V6.0.41](docs/asic_reports/asic_v6.0.41.md) / [V6.0.40](docs/asic_reports/asic_v6.0.40.md) (RV32C 关闭) | 11,229 / 12,676 | 15,300 / 16,902 | 15,563 / 17,134 |

</details>

Yosys + ABC 映射后，SAED32、Nangate45、SKY130 HD 分别以 `NAND2X0_RVT`、`NAND2_X1`、`sky130_fd_sc_hd__nand2_1` 为 1 GE。不同工艺的 GE 比值不能直接换算成芯片面积比。

## 跑分

| 测试 | 周期 | 退休指令 | 每 MHz | 25.62 MHz | Fmax（26.382 MHz） |
|---|---:|---:|---:|---:|---:|
| CoreMark（Zmmul `-O3`） | 700,598 | 250,881 | 1.427352 | 36.57 | 37.66 |
| Dhrystone（100 次，DMIPS） | 73,826 | 36,213 | 0.770937 | 19.75 | 20.34 |

CoreMark 单次迭代未达到正式计分时长。两列总分均按 RTL 仿真周期折算。25.62 MHz 通过静态时序检查，26.382 MHz 是 Gowin 报告的 Fmax。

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

`-InterruptEnable` 在构建时启用中断，省略时关闭。默认的 13 位 PC 下，运行 `./script/asic/build.ps1 -InterruptEnable -SkipArea` 生成 `build/asic_v6041_irq_soc`，自动使用六位流水状态、单 EPC 和 GPIO 共用同步器。旧版对照可加 `-IrqStage base`。

`irq_pin` 为高电平有效输入。固件须在 `0x20` 安排中断入口，使用 `MRET` 返回。默认闪灯固件没有中断服务程序。没有软件使能位或事件锁存，外设须保持请求至响应并在返回前撤销。

## 构建与测试

按[环境说明](docs/environment.md)配置工具。先用 `-SkipArea` 完成 FPGA 构建和验证，再对同一份 RTL 分别映射三套库。省略该参数时，构建脚本会在 Gowin 成功后自动运行 Nangate45。

```powershell
./script/asic/build.ps1 -SkipArea
./script/asic/firmware.ps1 -CoreMarkO3
$env:MAKEFLAGS='VM_PARALLEL_BUILDS=0'
python -B script/asic/benchmark.py build/asic_v6041_soc --coremark-o3
./script/asic/test_shift.ps1 -Design build/asic_v6041_soc
./script/asic/test_pc_width.ps1 -PcWidth 13 -Design build/asic_v6041_soc
python -B tests/asic/feedback_guard.py
python -B script/asic/state6_timing.py check build/asic_v6041_soc --mhz 25.62
python -B tests/asic/state6_timing_test.py build/asic_v6041_soc
python -B script/asic/nangate45.py build/asic_v6041_soc
python -B script/asic/nangate45.py build/asic_v6041_soc --tech saed32
python -B script/asic/nangate45.py build/asic_v6041_soc --tech sky130
```

默认构建先在 `build/asic_v6041_soc_guide` 生成 25 MHz 参考布局，再从参考网表生成 25.62 MHz 约束并将紧凑布局写入 `build/asic_v6041_soc`。请使用新的输出目录。仅需参考布局时使用 `-Ff50 state6`。Java 17、sbt 和 Gowin 的路径可用参数覆盖。若 Verilator 编译预编译头时磁盘空间不足，见[低空间构建方法](docs/known_failures.md)。

跑分结果写入 `bench/o3_results.json`。默认 PC13、IRQ 关闭构建使用 `state6`，CPU 占 49 FF。`-Compact25` 和 `-Reuse25` 仍选用 V6.0.36 的 50 FF 配置。复现 APB 版本请使用标签 `asic-v6.0.35`。详见[复现步骤](docs/asic_reports/asic_v6.0.41.md#验证与复现)。

## 实验性 Yosys FPGA 输出

感谢 [@tansiret](https://github.com/tansiret) 在 [PR #1](https://github.com/stonechs/TinyVexRiscv/pull/1) 中提供 OSS CAD Suite 构建流程和专用 TAP 接法。AsicNano 将其适配到 PC13 无中断配置。两条流程都在系统时钟沿采样 PLL 锁定状态。默认构建仍使用 Gowin。

```powershell
./script/asic/build.ps1 -OssCad
./script/asic/build.ps1 -OssCad -CompressedEnable
```

两条命令分别在 `build/asic_v618_oss_synth/fpga` 和 `build/asic_v618_oss_rvc_synth/fpga` 下生成 `synth.json` 与 `gate.v`。可用 `OSS_CAD_SUITE` 指定安装目录。压缩版使用分层 C2 RTL，无需 Gowin 或 RVC 映射网表。

加 `-OssRoute` 后运行 nextpnr，按 27 MHz 检查时序再打包。**两个配置目前均未通过时序**，命令会返回错误并停止生成位流。上方下载包由 Gowin 构建。详见[验证报告](docs/asic_reports/asic_v6.1.4.md)。

## 源码

[AsicNano V6.0.41 硬件源码](src) · [CPU 与 SoC 的 Scala 源码](src/fazy/scala) · [Tang Nano 4K 板级 RTL 与约束](src/board/tangnano4k/rtl) · [JTAG 加载器](src/board/tangnano4k/rtl/jtag_user1_word_loader_sync_ip.v) · [构建与测试脚本](script/asic)

AsicNano 从 [Fazy V5.0.29](https://github.com/stonechs/TinyVexRiscv/releases/tag/fazy-v5.0.29) 发布后的[源码整理提交 `9cd70778`](https://github.com/stonechs/TinyVexRiscv/tree/9cd70778f41a51c5c6152403b3ac0a008d731ea3) 分出。两个设计的差异见 [V6.0.0 基线对比](docs/asic_baseline.md)。

## 上游版本与鸣谢

构建使用仓库内的 [VexRiscv 源码快照](src/upstream/vexriscv)，对应上游 [SpinalHDL/VexRiscv 提交 `baf7dc82`](https://github.com/SpinalHDL/VexRiscv/tree/baf7dc82f855eddaf5b0a20a6802c526f127e38a)。AsicNano 的 SoC 基于该版本的 [Murax 参考设计](https://github.com/SpinalHDL/VexRiscv/blob/baf7dc82f855eddaf5b0a20a6802c526f127e38a/src/main/scala/vexriscv/demo/Murax.scala) 改造。

感谢 SpinalHDL 和 VexRiscv 的贡献者提供硬件描述语言、处理器框架和 Murax 示例。

[VexRiscv MIT 许可证](src/upstream/vexriscv/LICENSE)
