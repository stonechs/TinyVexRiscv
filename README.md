# ASIC V6.0.13

相比 [V6.0.12](docs/asic_v6.0.12.md)，本版将另外 5 位指令字段暂存于写回寄存器，EX 指令及功能码存储从 19 FF 降至 14 FF。CPU 和整机各少 5 FF，分别增加 14 和 15 LUT。整机少 1 CLS，布线后 Fmax 降至 31.140 MHz，满足 27 MHz。保留 PC 方案 B、EX 与 MEM 交替时序和完整的 20 位 U 型立即数。[V6.0.0](docs/asic_baseline.md) 保留为初始基线。

- RV32I + Zmmul，支持 MUL、MULH、MULHSU、MULHU，无除法和取余
- 无外部停顿时，移位量 N 用 N+1 拍 EX，MUL 按 rs1 无符号值分为 8、16、32 拍 EX，三种高半乘法用 33 拍 EX。最后再用一拍 MEM。跳转成立后需额外一拍填充取指
- 默认关闭 IRQ，目标 Tang Nano 4K

## 默认配置

CPU 使用 343 LUT、72 FF、32 ALU、2 BSRAM。整机使用 596 LUT、202 FF、67 ALU、8 BSRAM、417 CLS。两个层级均为 0 DSP。布局选项 2、布线选项 1，全局 Fmax 为 31.140 MHz。

[高位偏移复用、资源、时序及跑分对比](docs/asic_v6.0.13.md)

## 构建与测试

```powershell
./script/asic/build.ps1
./script/asic/firmware.ps1 -CoreMarkO3
python -B script/asic/benchmark.py build/asic_v6013_soc --coremark-o3
./script/asic/test_shift.ps1
```

构建输出位于 `build/asic_v6013_soc`。构建脚本默认使用本机 Java 17、sbt 和 Gowin 工具路径，可通过参数覆盖。已有布线目录时构建脚本会停止，避免覆盖产物。若 Verilator 编译预编译头时磁盘空间不足，见[低空间构建方法](docs/known_failures.md)。

从 V6.0.5 起，CoreMark 只报告 Zmmul `-O3`，Dhrystone 保留 100 次。以上命令将结果写入 `bench/o3_results.json`。已完成默认版综合、布线、位流生成、RTL 跑分、专项仿真和布线后网表功能检查，尚未上板。
