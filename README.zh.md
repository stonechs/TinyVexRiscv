# AsicNano V6.0.29

**中文** · [English](README.md) · [验证报告](docs/asic_reports/asic_v6.0.29.md) · [V6.0.19 至 V6.0.22 对比](docs/asic_reports/asic_v6.0.19_to_v6.0.22.md) · [初始基线](docs/asic_baseline.md)

**V6.0.23 CPU 与 SoC 设计说明** · [中文版 PDF](docs/AsicNano_cpu_design_v6023.pdf) · [English PDF](docs/AsicNano_cpu_design_v6023.en.pdf) · [设计与优化复盘](docs/AsicNano_design_and_optimization.md)

AsicNano 是以 **ASIC 面积优化**为目标的 RV32I + Zmmul 处理器。采用三级流水线，普通指令每 2 拍发射 1 条。乘法与移位共用 32 位整数加减法器和写回寄存器，**FPGA 实现不使用 DSP Core**。

![AsicNano V6.0.29 CPU 的 ASIC 等效门数为 Nangate45 1,667 GE、SAED32 1,557 GE。FPGA 使用 281 LUT、52 FF、32 ALU、0 DSP Core。RTL 仿真短测为 1.090980 CoreMark/MHz、0.770927 DMIPS/MHz。](docs/asic_reports/asic_v6.0.29_resources.svg)

*V6.0.23 流水线示意图*

![AsicNano V6.0.23 三级流水线，展示 ID、EX、MEM/WB、共享加减法器、写回字反馈和下降沿写回。](docs/asic_reports/asic_v6.0.23_pipeline.zh.png)

图中等效门数（GE）不含寄存器堆。[ASIC 对比表](#asic-等效门数)另列寄存器堆展开为标准单元的结果。

25 MHz 下，仿真短测折算为 **27.27 CoreMark、19.27 DMIPS**。板级 PLL 仍为 27 MHz，该频率尚未通过时序验证。

## 选择适合的分支

四个设计都采用译码（ID）、执行（EX）、访存与写回（MEM）三级流水线。发射间隔指取指就绪、无额外停顿时，相邻两条独立普通指令进入 EX 的间隔。以下对比采用截至 2026-12-29 各分支在 GitHub 上的默认版本。

| 分支 | 适用场景 | 发射间隔 | 流水线设计 |
|---|---|---|---|
| **AsicNano** | 缩小 ASIC 核心面积，或 FPGA 没有空闲 DSP | 2 拍 | EX 与 MEM 交替，复用整数加减法器和写回寄存器 |
| [area](https://github.com/stonechs/TinyVexRiscv/tree/area) | 优先提高 FPGA 吞吐率 | 1 拍 | MEM 结果就绪后，可直接旁路到下一条指令的 RS1 或 RS2 |
| [fazy](https://github.com/stonechs/TinyVexRiscv/tree/fazy) | 保持每拍发射，同时节省 FPGA 逻辑 | 1 拍 | EX 与 MEM 重叠，遇到读后写相关时等待写回 |
| [atto](https://github.com/stonechs/TinyVexRiscv/tree/atto) | 优先节省 FPGA 触发器 | 2 拍 | EX 与 MEM 交替，指令 RAM 保持当前指令，DSP 内部寄存器保存译码结果 |

### FPGA 资源与 Fmax

各版本均采用 Tang Nano 4K 默认配置。资源取自 CPU 综合报告。在该器件的 **LUT4 架构**上，Gowin 将 LUT1 至 LUT4 每个实例都计为 1 个 LUT。Fmax 取整机布线后的静态时序分析结果。

| 分支与版本 | LUT | FF | ALU | DSP 原语 | Fmax（MHz） |
|---|---:|---:|---:|---|---:|
| [AsicNano V6.0.29](docs/asic_reports/asic_v6.0.29.md) | **281** | 52 | 32 | **0** | 25.451 |
| [area V4.8.62](https://github.com/stonechs/TinyVexRiscv/blob/a9f053bfec1358d1090ccff6c5ce7ef3291714a5/docs/v4_reports/official_v4862.md) | 487 | 102 | **11** | 2 × MULTALU36X18 | 27.007 |
| [fazy V5.0.36](https://github.com/stonechs/TinyVexRiscv/blob/e92c2c2ff7bcdacc9d0dd148abf2097d9d44143c/docs/fazy_reports/fazy_v5.0.36.md) | 310 | 55 | **11** | 2 × MULTALU36X18 | 29.431 |
| [atto V7.1.6](https://github.com/stonechs/TinyVexRiscv/blob/470edeeb4fd5d06a561d7bdbfafabcb6e1473f02/EXPERIMENT.md) | 340 | **15** | **11** | 2 × MULTALU36X18 | **30.568** |

area、fazy 和 atto 各用两个 `MULTALU36X18` 原语，每个设计占一个物理 DSP 块。**AsicNano 不使用 DSP Core**，与 atto V7.1.6 相比少用 59 个 LUT，多用 37 个 FF。

### 每 MHz 跑分与 27 MHz 总分

以下为 RTL 仿真短测结果，CoreMark（Zmmul `-O3`）运行 1 次，Dhrystone 运行 100 次。27 MHz 两列按同一频率折算。AsicNano 通过了 25 MHz 时序检查，其他三个分支通过了 27 MHz 时序检查。四个版本均未上板验证。

| 分支与版本 | CoreMark/MHz | DMIPS/MHz | CoreMark @ 27 MHz | DMIPS @ 27 MHz |
|---|---:|---:|---:|---:|
| AsicNano V6.0.29 | 1.090980 | 0.770927 | 29.46 | 20.82 |
| area V4.8.62 | **3.844483** | **1.489342** | **103.80** | **40.21** |
| fazy V5.0.36 | 2.898064 | 1.190296 | 78.25 | 32.14 |
| atto V7.1.6 | 1.992973 | 0.785828 | 53.81 | 21.22 |

例如，`ADD x3, x1, x2` 后紧跟 `SUB x4, x3, x5` 时，area 可将加法结果直接送给减法指令，fazy 需要等待写回。表中 area 的 CPU 比 fazy 多用 177 个 LUT 和 47 个 FF，CoreMark/MHz 高约 32.7%。

### 各分支近期改动

- **area V4.8.62** 调整共享 PC 加法器的进位链，整机 Fmax 从 25.608 提升到 27.007 MHz。27 MHz 下建立余量仅 0.010 ns。
- **fazy V5.0.36** 的默认版和 IRQ 版共用 DSP 数据通路。表中默认关闭 IRQ。启用 IRQ 后，CPU 使用 333 LUT、69 FF、11 ALU，整机 Fmax 为 29.365 MHz。
- **atto V7.1.6** 由综合器推断加载低字节的首级选择逻辑。与 V7.1.5 相比，CPU 少用 8 个专用 MUX，多用 9 个 LUT，仍只用 15 个逻辑 FF。整机节省 6 个 CLS，Fmax 从 33.294 降到 30.568 MHz。两项跑分的周期数保持不变。

## FPGA 资源

| 版本 | LUT | FF | ALU | BSRAM | DSP Core | 整机 Fmax（MHz） |
|---|---:|---:|---:|---:|---:|---:|
| V6.0.23 | 252 | 66 | 32 | 2 | 0 | 27.300 |
| V6.0.25 | 270 | 55 | 32 | 2 | 0 | 25.028 |
| V6.0.26 | 275 | 55 | 32 | 2 | 0 | 25.286 |
| V6.0.27 | 276 | 55 | 32 | 2 | 0 | 25.987 |
| V6.0.28 | 277 | 52 | 32 | 2 | 0 | 25.028 |
| **V6.0.29** | **281** | **52** | **32** | 2 | **0** | **25.451** |

器件为 GW1NSR-LV4CQN48PC6/I5。资源取自 Gowin 综合报告的 `system_cpu` 层级，Fmax 取自整机布线时序报告。相比 [V6.0.28](docs/asic_reports/asic_v6.0.28.md)，CPU 少用 8 个专用 MUX，多用 4 个 LUT，估算占用从 195 降至 **189 CLS**。25 MHz 分阶段约束下，两种布线均通过。布局 2、布线 1 的建立和保持余量分别为 +0.355 ns、+0.709 ns，布线 2 的 Fmax 为 25.552 MHz。

## 跑分

| 测试 | 周期 | 退休指令 | 每 MHz | 25 MHz | 板级 Fmax（25.451 MHz） |
|---|---:|---:|---:|---:|---:|
| CoreMark（Zmmul `-O3`） | 916,607 | 250,881 | 1.090980 | **27.27** | 27.77 |
| Dhrystone（100 次，DMIPS） | 73,827 | 36,213 | 0.770927 | **19.27** | 19.62 |

CoreMark 只运行一次迭代，未达到正式计分时长。25 MHz 和 Fmax 两列按仿真周期折算，尚未上板验证。

## ASIC 等效门数

| 标准单元库 | 寄存器堆（RF） | V6.0.28 CPU | V6.0.29 CPU |
|---|---|---:|---:|
| [Nangate45](docs/asic_nangate45.md) | 单列 | 1,670 | **1,667** |
| Nangate45 | 展开 | 15,273 | **15,252** |
| [SAED32 RVT SS](docs/asic_saed32.md) | 单列 | 1,632 | **1,557** |
| SAED32 RVT SS | 展开 | 12,548 | **12,384** |

Yosys + ABC 映射结果以 GE 表示，四舍五入到整数。两库分别以 NAND2_X1 和 NAND2X0_RVT 为 1 GE。RF 单列时不计入 32 × 32 位寄存器堆和同步读端口，展开时将其映射为标准单元。

## ASIC 频率估算

下降沿取指版（`e55e3af8`）经 OpenSTA 同步建立时序分析，估算最高频率为 **CPU 单独 151.47 MHz**、**整机 123.42 MHz**。

以上仅为布局布线前的估算。采用 Nangate45（TT、1.10 V、25 °C），寄存器堆展开为标准单元，假设 SRAM 读取延迟为 0.50 ns。部分高扇出网络超出库限制，整机仍有 9 个异步复位移除违例。两个频率均未经时序签核或硅片实测。

## 默认配置

- RV32I + Zmmul，支持 MUL、MULH、MULHSU、MULHU，无除法和取余
- 无外部停顿时，移位量 N 用 N+1 拍 EX，MUL 按 rs1 无符号值分为 8、16、32 拍 EX，三种高半乘法用 33 拍 EX。最后再用一拍 MEM。直接跳转在 PC 计算阶段复用加法器，JALR 使用原 rs1 和立即数。
- 默认关闭 IRQ，目标 Tang Nano 4K

系统使用 13 位 PC、8 KiB 指令 RAM、4 KiB 数据 RAM 和 32 位计时器，支持 JTAG 加载与状态读回。

V6.0.29 仅在 Load 等待响应时保持结果寄存器的低两位。字节和半字读取共用选择器，乘移反馈复用写回逻辑。独立集成时须在下降沿寄存 `iBus.cmd.valid && iBus.cmd.ready`，并将结果送回 `iBus.rsp.valid`。详见[实验对比](docs/asic_reports/asic6028-cls.md)。

## 构建与测试

按[环境说明](docs/environment.md)配置工具。先用 `-SkipArea` 完成 FPGA 构建和验证，再对同一份 RTL 分别映射两套库。省略该参数时，构建脚本会在 Gowin 成功后自动运行 Nangate45。

```powershell
./script/asic/build.ps1 -SkipArea
./script/asic/firmware.ps1 -CoreMarkO3
$env:MAKEFLAGS='VM_PARALLEL_BUILDS=0'
python -B script/asic/benchmark.py build/asic_v6029_soc --coremark-o3
./script/asic/test_shift.ps1
python -B script/asic/nangate45.py build/asic_v6029_soc
python -B script/asic/nangate45.py build/asic_v6029_soc --tech saed32
```

构建输出位于 `build/asic_v6029_soc`。构建脚本默认使用本机 Java 17、sbt 和 Gowin 工具路径，可通过参数覆盖。已有布线目录时构建脚本会停止，避免覆盖产物。若 Verilator 编译预编译头时磁盘空间不足，见[低空间构建方法](docs/known_failures.md)。

跑分结果写入 `bench/o3_results.json`。以上命令使用板级默认约束。复现表中 25 MHz 布线及网表仿真请按[验证报告](docs/asic_reports/asic_v6.0.29.md#复现)使用独立工程。

## 源码

[AsicNano V6.0.29 硬件源码](src) · [CPU 与 SoC 的 Scala 源码](src/fazy/scala) · [Tang Nano 4K 板级 RTL 与约束](src/board/tangnano4k/rtl) · [JTAG 加载器](src/board/tangnano4k/rtl/jtag_user1_word_loader_sync_ip.v) · [构建与测试脚本](script/asic)

AsicNano 从 [Fazy V5.0.29](https://github.com/stonechs/TinyVexRiscv/releases/tag/fazy-v5.0.29) 发布后的[源码整理提交 `9cd70778`](https://github.com/stonechs/TinyVexRiscv/tree/9cd70778f41a51c5c6152403b3ac0a008d731ea3) 分出。两个设计的差异见 [V6.0.0 基线对比](docs/asic_baseline.md)。

## 上游版本与鸣谢

构建使用仓库内的 [VexRiscv 源码快照](src/upstream/vexriscv)，对应上游 [SpinalHDL/VexRiscv 提交 `baf7dc82`](https://github.com/SpinalHDL/VexRiscv/tree/baf7dc82f855eddaf5b0a20a6802c526f127e38a)。AsicNano 的 SoC 基于该版本的 [Murax 参考设计](https://github.com/SpinalHDL/VexRiscv/blob/baf7dc82f855eddaf5b0a20a6802c526f127e38a/src/main/scala/vexriscv/demo/Murax.scala) 改造。

感谢 SpinalHDL 和 VexRiscv 的贡献者提供硬件描述语言、处理器框架和 Murax 示例。

[VexRiscv MIT 许可证](src/upstream/vexriscv/LICENSE)
