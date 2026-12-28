# ASIC V6.0.20

[本轮验证报告](docs/asic_v6.0.20.md)对比 [V6.0.19](docs/asic_v6.0.19.md)。优化数据 RAM 写入和 JTAG 加载器，整机减少 21 LUT、2 FF、5 CLS。CPU 引出原有 RS2，重新映射后 CPU 层级多计 5 LUT。同频短测周期不变，Fmax 降低 1.138 MHz，27 MHz 最小建立余量 0.122 ns。[V6.0.0](docs/asic_baseline.md) 保留为初始基线。

- RV32I + Zmmul，支持 MUL、MULH、MULHSU、MULHU，无除法和取余
- 无外部停顿时，移位量 N 用 N+1 拍 EX，MUL 按 rs1 无符号值分为 8、16、32 拍 EX，三种高半乘法用 33 拍 EX。最后再用一拍 MEM。分支、跳转和 AUIPC 在发射时保留 PC，后继指令需要一拍补取
- 默认关闭 IRQ，目标 Tang Nano 4K

## 默认配置

CPU 使用 254 LUT、66 FF、32 ALU、2 BSRAM。整机使用 485 LUT、193 FF、67 ALU、8 BSRAM、408 CLS。两个层级均为 0 DSP。布局选项 2、布线选项 1，全局 Fmax 为 27.089 MHz，满足 27 MHz。

| 标准单元库 | RF 单列 CPU / 整机 GE | RF 展开 CPU / 整机 GE |
|---|---:|---:|
| [Nangate45](docs/asic_nangate45.md) | 1,901.67 / 3,502.00 | 15,546.67 / 17,153.67 |
| [SAED32 RVT SS](docs/asic_saed32.md) | 1,814.50 / 3,291.50 | 12,326.33 / 13,782.17 |

RF 为寄存器堆。两库分别以 NAND2_X1 和 NAND2X0_RVT 为 1 GE。均不计程序与数据存储器、PLL 和 JTAG 硬宏。

## 构建与测试

按[环境说明](docs/environment.md)配置工具。先用 `-SkipArea` 完成 FPGA 构建和验证，再对同一份 RTL 分别映射两套库。省略该参数时，构建脚本会在 Gowin 成功后自动运行 Nangate45。

```powershell
./script/asic/build.ps1 -SkipArea
./script/asic/firmware.ps1 -CoreMarkO3
$env:MAKEFLAGS='VM_PARALLEL_BUILDS=0'
python -B script/asic/benchmark.py build/asic_v6020_soc --coremark-o3
./script/asic/test_shift.ps1
python -B script/asic/nangate45.py build/asic_v6020_soc
python -B script/asic/nangate45.py build/asic_v6020_soc --tech saed32
```

构建输出位于 `build/asic_v6020_soc`。构建脚本默认使用本机 Java 17、sbt 和 Gowin 工具路径，可通过参数覆盖。已有布线目录时构建脚本会停止，避免覆盖产物。若 Verilator 编译预编译头时磁盘空间不足，见[低空间构建方法](docs/known_failures.md)。

从 V6.0.5 起，CoreMark 只报告 Zmmul `-O3`，Dhrystone 保留 100 次。以上命令将结果写入 `bench/o3_results.json`。已完成默认版综合、布线、位流生成、RTL 跑分、专项仿真和布线后网表功能检查，尚未上板。
