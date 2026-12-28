# ASIC V6.0.12

V6.0.12 复用写回寄存器和乘移计数器，保留 LUI、AUIPC 的完整 20 位立即数。相比 [V6.0.11](docs/asic_v6.0.11.md)，CPU 用于保存 EX 指令的 FF 从 29 降至 19，CPU 和整机各减少 10 FF，分别增加 4 和 2 LUT。整机减少 2 CLS。保留 PC 方案 B 和 EX、MEM 固定交替时序。[V6.0.0](docs/asic_baseline.md) 保留为初始基线。

- RV32I + Zmmul，支持 MUL、MULH、MULHSU、MULHU，无除法和取余
- 无外部停顿时，移位量 N 用 N+1 拍 EX，MUL 按 rs1 无符号值分为 8、16、32 拍 EX，三种高半乘法用 33 拍 EX。最后再用一拍 MEM。跳转成立后需额外一拍填充取指
- 默认关闭 IRQ，目标 Tang Nano 4K

## 默认配置

CPU 使用 329 LUT、77 FF、32 ALU、2 BSRAM。整机使用 581 LUT、207 FF、67 ALU、8 BSRAM、418 CLS。两个层级均为 0 DSP。布局选项 2、布线选项 1，全局 Fmax 为 33.673 MHz。

[字段复用、资源、时序及跑分对比](docs/asic_v6.0.12.md)

## 构建与测试

```powershell
./script/asic/build.ps1
./script/asic/firmware.ps1 -CoreMarkO3
python -B script/asic/benchmark.py build/asic_v6012_soc --coremark-o3
./script/asic/test_shift.ps1
```

构建输出位于 `build/asic_v6012_soc`。构建脚本默认使用本机 Java 17、sbt 和 Gowin 工具路径，可通过参数覆盖。已有布线目录时构建脚本会停止，避免覆盖产物。若 Verilator 编译预编译头时磁盘空间不足，见[低空间构建方法](docs/known_failures.md)。

从 V6.0.5 起，CoreMark 只报告 Zmmul `-O3`，Dhrystone 保留 100 次。以上命令将结果写入 `bench/o3_results.json`。已完成默认版综合、布线、位流生成、RTL 跑分、专项仿真和布线后网表功能检查，尚未上板。
