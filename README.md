# ASIC V6.0.14

相比 [V6.0.13](docs/asic_v6.0.13.md)，CPU 减少 35 LUT（10.20%），整机减少 30 LUT 和 13 CLS。CPU 与整机 FF 数量保持不变。分支比较与 MUL 共享判零逻辑，寄存器堆直连读地址，取指按指令类型暂停预取。CoreMark 和 Dhrystone 同频短测分别下降 2.51% 和 3.31%，新增周期全部用于补取指令。[V6.0.0](docs/asic_baseline.md) 保留为初始基线。

- RV32I + Zmmul，支持 MUL、MULH、MULHSU、MULHU，无除法和取余
- 无外部停顿时，移位量 N 用 N+1 拍 EX，MUL 按 rs1 无符号值分为 8、16、32 拍 EX，三种高半乘法用 33 拍 EX。最后再用一拍 MEM。分支、跳转和 AUIPC 在发射时保留 PC，后继指令需要一拍补取
- 默认关闭 IRQ，目标 Tang Nano 4K

## 默认配置

CPU 使用 308 LUT、72 FF、32 ALU、2 BSRAM。整机使用 566 LUT、202 FF、67 ALU、8 BSRAM、404 CLS。两个层级均为 0 DSP。布局选项 2、布线选项 1，全局 Fmax 为 31.409 MHz。

[LUT 分配、方案取舍、时序及跑分](docs/asic_v6.0.14.md) · [两版逐实例清单](docs/asic_v6.0.14_cpu_lut.csv)

[Yosys + Nangate45 面积对比](docs/asic_nangate45.md)中，寄存器堆单列时 CPU 和整机分别为 1,644.412 和 2,918.552 µm²。寄存器堆也用标准单元实现时分别为 12,534.452 和 13,808.592 µm²。两组均不含程序与数据存储器、PLL 和 JTAG 硬宏。

[SAED32 RVT SS 面积评估](docs/asic_saed32.md)使用同一份 RTL 重新映射。运行 `python -B script/asic/nangate45.py build/asic_v6014_soc --tech saed32` 可单独生成报告。默认构建继续使用 Nangate45。

## 构建与测试

首次构建前按[环境说明](docs/environment.md)配置 Nangate45。构建脚本默认在 Gowin 成功后运行面积评估，`-SkipArea` 可单独构建 FPGA。对已有构建运行 `python -B script/asic/nangate45.py build/asic_v6014_soc` 即可补测面积。

```powershell
./script/asic/build.ps1
./script/asic/firmware.ps1 -CoreMarkO3
python -B script/asic/benchmark.py build/asic_v6014_soc --coremark-o3
./script/asic/test_shift.ps1
```

构建输出位于 `build/asic_v6014_soc`。构建脚本默认使用本机 Java 17、sbt 和 Gowin 工具路径，可通过参数覆盖。已有布线目录时构建脚本会停止，避免覆盖产物。若 Verilator 编译预编译头时磁盘空间不足，见[低空间构建方法](docs/known_failures.md)。

从 V6.0.5 起，CoreMark 只报告 Zmmul `-O3`，Dhrystone 保留 100 次。以上命令将结果写入 `bench/o3_results.json`。已完成默认版综合、布线、位流生成、RTL 跑分、专项仿真和布线后网表功能检查，尚未上板。
