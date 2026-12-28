# AsicNano V6.0.23

**中文** · [English](README.en.md) · [验证报告](docs/asic_v6.0.23.md) · [V6.0.19 至 V6.0.22 对比](docs/asic_v6.0.19_to_v6.0.22.md) · [初始基线](docs/asic_baseline.md)

AsicNano 是面向小面积实现的 RV32I + Zmmul 处理器。Tang Nano 4K 默认配置使用 **0 DSP**，27 MHz 下仿真短测折算为 **27.76 CoreMark、18.83 DMIPS**。

![AsicNano V6.0.23 资源。CPU 为 252 LUT、66 FF、32 ALU、Nangate45 1,885 GE、SAED32 1,785 GE。整机为 480 LUT、193 FF、67 ALU、Nangate45 3,485 GE、SAED32 3,262 GE。](docs/asic_v6.0.23_resources.svg)

整机（SoC）包含 CPU。上图的等效门数（GE）按寄存器堆单列统计，[完整对比](#asic-等效门数)另列寄存器堆展开为标准单元的结果。

## FPGA 资源

| 层级 | 版本 | LUT | FF | ALU | BSRAM | DSP | CLS | Fmax（MHz） |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| CPU | V6.0.22 | 248 | 66 | 32 | 2 | 0 | — | — |
| CPU | **V6.0.23** | **252** | **66** | **32** | 2 | 0 | — | — |
| 整机 | V6.0.22 | 475 | 193 | 67 | 8 | 0 | 411 | 27.676 |
| 整机 | **V6.0.23** | **480** | **193** | **67** | 8 | 0 | 406 | **27.300** |

CPU 数据取综合层级 `system_cpu`。整机包含 CPU，数据取 Gowin 布局布线报告。目标器件为 GW1NSR-LV4CQN48PC6/I5，布局选项 2、布线选项 1。相比 [V6.0.22](docs/asic_v6.0.22.md)，CPU 增加 4 LUT，整机增加 5 LUT、减少 5 CLS。27 MHz 下最小建立余量为 0.407 ns，最小保持余量为 0.708 ns。

## 跑分

| 测试 | 周期 | 退休指令 | 每 MHz | 27 MHz | Fmax（27.300 MHz） |
|---|---:|---:|---:|---:|---:|
| CoreMark（Zmmul `-O3`） | 972,637 | 250,881 | 1.028133 | **27.76** | 28.07 |
| Dhrystone（100 次，DMIPS） | 81,629 | 36,213 | 0.697242 | **18.83** | 19.03 |

两版 RTL 仿真周期相同。CoreMark 仅运行一次迭代，未达到正式计分时长。27 MHz 和 Fmax 两列按仿真周期折算，尚未上板验证。

## ASIC 等效门数

| 标准单元库 | 寄存器堆（RF） | V6.0.22 CPU | V6.0.23 CPU | V6.0.22 整机 | V6.0.23 整机 |
|---|---|---:|---:|---:|---:|
| [Nangate45](docs/asic_nangate45.md) | 单列 | 1,908 | **1,885** | 3,508 | **3,485** |
| Nangate45 | 展开 | 15,563 | **15,486** | 17,170 | **17,093** |
| [SAED32 RVT SS](docs/asic_saed32.md) | 单列 | 1,796 | **1,785** | 3,273 | **3,262** |
| SAED32 RVT SS | 展开 | 11,679 | **12,229** | 13,135 | **13,685** |

Yosys + ABC 映射结果以 GE 表示，四舍五入到整数。两库分别以 NAND2_X1 和 NAND2X0_RVT 为 1 GE。RF 单列时不计入 32 × 32 位寄存器堆和同步读端口，展开时将其映射为标准单元。整机均不计程序与数据存储器、PLL 和 JTAG 硬宏。

## 默认配置

- RV32I + Zmmul，支持 MUL、MULH、MULHSU、MULHU，无除法和取余
- 无外部停顿时，移位量 N 用 N+1 拍 EX，MUL 按 rs1 无符号值分为 8、16、32 拍 EX，三种高半乘法用 33 拍 EX。最后再用一拍 MEM。分支、跳转和 AUIPC 在发射时保留 PC，后继指令需要一拍补取
- 默认关闭 IRQ，目标 Tang Nano 4K

系统使用 13 位 PC、8 KiB 指令 RAM、4 KiB 数据 RAM 和 32 位计时器，支持 JTAG 加载与状态读回。

V6.0.23 恢复 [V6.0.21 的数据通路](docs/asic_v6.0.21.md)。非零寄存器移位首拍装入 N−1，乘数高 16 位直接按索引选位。[V6.0.22 乘移说明](doc/asic_v6.0.22_mul_shift.md)中的指令拍数仍适用，内部计数值有变化。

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
