# AsicNano V6.0.23

**中文** · [English](README.md) · [验证报告](docs/asic_reports/asic_v6.0.23.md) · [V6.0.19 至 V6.0.22 对比](docs/asic_reports/asic_v6.0.19_to_v6.0.22.md) · [初始基线](docs/asic_baseline.md)

**CPU 与 SoC 设计说明** · [中文版 PDF](docs/AsicNano_cpu_design_v6023.pdf) · [English PDF](docs/AsicNano_cpu_design_v6023.en.pdf)

AsicNano 是以 **ASIC 面积优化**为目标的 RV32I + Zmmul 处理器。采用三级流水线，普通指令每 2 拍发射 1 条。乘法与移位共用 32 位整数加减法器和写回寄存器，**FPGA 实现不使用 DSP Core**。

![AsicNano V6.0.23 CPU 的 ASIC 等效门数为 Nangate45 1,885 GE、SAED32 1,785 GE。FPGA 使用 252 LUT、66 FF、32 ALU、0 DSP Core。RTL 仿真短测为 1.028133 CoreMark/MHz、0.697242 DMIPS/MHz。](docs/asic_reports/asic_v6.0.23_resources.svg)

图中等效门数（GE）不含寄存器堆。[ASIC 对比表](#asic-等效门数)另列寄存器堆展开为标准单元的结果。

27 MHz 下，仿真短测折算为 **27.76 CoreMark、18.83 DMIPS**。

## 选择适合的分支

四个设计都采用译码（ID）、执行（EX）、访存与写回（MEM）三级流水线。表中的发射间隔指取指就绪、无额外停顿时，相邻两条独立普通指令进入 EX 的间隔。多拍运算、数据相关、跳转和访存等待都会影响实际吞吐率。

| 分支 | 优化目标 | 发射间隔 | 设计特点 |
|---|---|---|---|
| **AsicNano** | ASIC 面积 | 2 拍 1 条 | EX 与 MEM 交替，复用加减法器和写回寄存器 |
| [fazy](https://github.com/stonechs/VexRiscv/tree/fazy) | FPGA 面积 | 1 拍 1 条 | EX 与 MEM 重叠，遇到读后写相关时暂停 |
| [atto](#atto) | FPGA 触发器与 DSP 用量 | 2 拍 1 条 | EX 与 MEM 交替，加减、乘法和移位共用一个 DSP 宏 |
| [area](https://github.com/stonechs/VexRiscv/tree/area) | FPGA 吞吐率与面积平衡 | 1 拍 1 条 | 双路数据旁路将 MEM 结果直接送入下一条指令的两个源操作数选择器 |

### FPGA 资源与 Fmax

均为 Tang Nano 4K 默认配置。资源只统计 CPU，Fmax 取整机布局布线后的全局最高频率。DSP 列给出原语数量和类型，便于区分不同宽度的乘法器。

| 分支与版本 | LUT | FF | ALU | DSP 原语 | Fmax（MHz） |
|---|---:|---:|---:|---|---:|
| [AsicNano V6.0.23](docs/asic_reports/asic_v6.0.23.md) | **252** | 66 | 32 | **0** | 27.300 |
| [fazy V5.0.33](https://github.com/stonechs/VexRiscv/blob/fazy/docs/fazy_v5.0.33.md) | 280 | 66 | 43 | 2 × MULTALU36X18 | **30.407** |
| [atto V7.0.10](#atto) | 258 | **34** | 13 | 1 × MULTALU36X18 | 29.972 |
| [area V4.8.58](https://github.com/stonechs/VexRiscv/blob/area/docs/official_v4858.md) | 489 | 102 | 42 | 1 × MULT36X36 | 27.414 |

### 每 MHz 跑分与 27 MHz 总分

| 分支与版本 | CoreMark/MHz | DMIPS/MHz | CoreMark @ 27 MHz | DMIPS @ 27 MHz |
|---|---:|---:|---:|---:|
| AsicNano V6.0.23 | 1.028133 | 0.697242 | 27.76 | 18.83 |
| fazy V5.0.33 | 2.898064 | 1.190296 | 78.25 | 32.14 |
| atto V7.0.10 | 1.911684 | 0.766762 | 51.62 | 20.70 |
| area V4.8.58 | **3.844483** | **1.489342** | **103.80** | **40.21** |

四版使用相同的 CoreMark Zmmul `-O3` 和 Dhrystone 100 次固件。结果来自 RTL 仿真短测。表中 [fazy 的 GitHub 版本](https://github.com/stonechs/VexRiscv/releases/tag/fazy-v5.0.33)把两个 DSP 宏放在同一物理块中。本地 V5.0.35 将 CPU 用量调整为 310 LUT、55 FF、11 ALU，DSP 配置和跑分不变。

### atto

Atto V7.0.10 适合 FF 或 DSP 资源紧张的 FPGA。它用 34 个 FF 和一个 MULTALU36X18 实现 CPU。执行级有效时，`serialStall` 暂停译码发射，下一条指令等到 MEM 拍才可发射。CoreMark 用时 523,099 拍，Dhrystone 100 次用时 74,228 拍。该版本目前仅在本地 `atto` 分支，尚未发布到 GitHub。

## FPGA 资源

| 版本 | LUT | FF | ALU | BSRAM | DSP Core | 整机 Fmax（MHz） |
|---|---:|---:|---:|---:|---:|---:|
| V6.0.22 | 248 | 66 | 32 | 2 | 0 | 27.676 |
| **V6.0.23** | **252** | **66** | **32** | 2 | **0** | **27.300** |

器件为 GW1NSR-LV4CQN48PC6/I5。资源取自 Gowin 综合报告的 `system_cpu` 层级，Fmax 取自整机布线时序报告。相比 [V6.0.22](docs/asic_reports/asic_v6.0.22.md)，CPU 增加 4 LUT。板级设计满足 27 MHz 约束，最小建立余量为 0.407 ns，最小保持余量为 0.708 ns。

## 跑分

| 测试 | 周期 | 退休指令 | 每 MHz | 27 MHz | 板级 Fmax（27.300 MHz） |
|---|---:|---:|---:|---:|---:|
| CoreMark（Zmmul `-O3`） | 972,637 | 250,881 | 1.028133 | **27.76** | 28.07 |
| Dhrystone（100 次，DMIPS） | 81,629 | 36,213 | 0.697242 | **18.83** | 19.03 |

两版 RTL 仿真周期相同。CoreMark 仅运行一次迭代，未达到正式计分时长。27 MHz 和 Fmax 两列按仿真周期折算，尚未上板验证。

## ASIC 等效门数

| 标准单元库 | 寄存器堆（RF） | V6.0.22 CPU | V6.0.23 CPU |
|---|---|---:|---:|
| [Nangate45](docs/asic_nangate45.md) | 单列 | 1,908 | **1,885** |
| Nangate45 | 展开 | 15,563 | **15,486** |
| [SAED32 RVT SS](docs/asic_saed32.md) | 单列 | 1,796 | **1,785** |
| SAED32 RVT SS | 展开 | 11,679 | **12,229** |

Yosys + ABC 映射结果以 GE 表示，四舍五入到整数。两库分别以 NAND2_X1 和 NAND2X0_RVT 为 1 GE。RF 单列时不计入 32 × 32 位寄存器堆和同步读端口，展开时将其映射为标准单元。

## 默认配置

- RV32I + Zmmul，支持 MUL、MULH、MULHSU、MULHU，无除法和取余
- 无外部停顿时，移位量 N 用 N+1 拍 EX，MUL 按 rs1 无符号值分为 8、16、32 拍 EX，三种高半乘法用 33 拍 EX。最后再用一拍 MEM。分支、跳转和 AUIPC 在发射时保留 PC，后继指令需要一拍补取
- 默认关闭 IRQ，目标 Tang Nano 4K

系统使用 13 位 PC、8 KiB 指令 RAM、4 KiB 数据 RAM 和 32 位计时器，支持 JTAG 加载与状态读回。

V6.0.23 恢复 [V6.0.21 的数据通路](docs/asic_reports/asic_v6.0.21.md)。非零寄存器移位首拍装入 N−1，乘数高 16 位直接按索引选位。[V6.0.22 乘移说明](doc/asic_v6.0.22_mul_shift.md)中的指令拍数仍适用，内部计数值有变化。

## 构建与测试

按[环境说明](docs/environment.md)配置工具。先用 `-SkipArea` 完成 FPGA 构建和验证，再对同一份 RTL 分别映射两套库。省略该参数时，构建脚本会在 Gowin 成功后自动运行 Nangate45。

```powershell
./script/asic/build.ps1 -SkipArea
./script/asic/firmware.ps1 -CoreMarkO3
$env:MAKEFLAGS='VM_PARALLEL_BUILDS=0'
python -B script/asic/benchmark.py build/asic_v6023_soc --coremark-o3
./script/asic/test_shift.ps1
python -B script/asic/nangate45.py build/asic_v6023_soc
python -B script/asic/nangate45.py build/asic_v6023_soc --tech saed32
```

构建输出位于 `build/asic_v6023_soc`。构建脚本默认使用本机 Java 17、sbt 和 Gowin 工具路径，可通过参数覆盖。已有布线目录时构建脚本会停止，避免覆盖产物。若 Verilator 编译预编译头时磁盘空间不足，见[低空间构建方法](docs/known_failures.md)。

从 V6.0.5 起，CoreMark 只报告 Zmmul `-O3`，Dhrystone 保留 100 次。以上命令将结果写入 `bench/o3_results.json`。已完成默认版综合、布线、位流生成、RTL 跑分、专项仿真和布线后网表功能检查，尚未上板。

## 源码

[AsicNano V6.0.23 完整源码](https://github.com/stonechs/TinyVexRiscv/tree/fa263552ae028c04a56aba81cb80d0363b4fcc52) · [CPU 与 SoC 的 Scala 源码](src/fazy/scala) · [Tang Nano 4K 板级 RTL 与约束](src/board/tangnano4k/rtl) · [JTAG 加载器](src/board/tangnano4k/rtl/jtag_user1_word_loader_sync_ip.v) · [构建与测试脚本](script/asic)

AsicNano 从 [Fazy V5.0.29](https://github.com/stonechs/TinyVexRiscv/releases/tag/fazy-v5.0.29) 发布后的[源码整理提交 `9cd70778`](https://github.com/stonechs/TinyVexRiscv/tree/9cd70778f41a51c5c6152403b3ac0a008d731ea3) 分出。两个设计的差异见 [V6.0.0 基线对比](docs/asic_baseline.md)。

## 上游版本与鸣谢

构建使用仓库内的 [VexRiscv 源码快照](src/upstream/vexriscv)，对应上游 [SpinalHDL/VexRiscv 提交 `baf7dc82`](https://github.com/SpinalHDL/VexRiscv/tree/baf7dc82f855eddaf5b0a20a6802c526f127e38a)。AsicNano 的 SoC 基于该版本的 [Murax 参考设计](https://github.com/SpinalHDL/VexRiscv/blob/baf7dc82f855eddaf5b0a20a6802c526f127e38a/src/main/scala/vexriscv/demo/Murax.scala) 改造。

感谢 SpinalHDL 和 VexRiscv 的贡献者提供硬件描述语言、处理器框架和 Murax 示例。

[VexRiscv MIT 许可证](src/upstream/vexriscv/LICENSE)
