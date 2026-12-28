# ASIC V6.0.11

V6.0.11 采用 PC 复用方案 B。取指与 EX 共享 PC[10:2]，EX 单独保存 PC[12:11]。相比 [V6.0.10](docs/asic_v6.0.10.md)，CPU 节省 8 FF，增加 2 LUT。整机节省 8 FF 和 3 CLS，增加 4 LUT。保留 EX、MEM 固定交替和顺序预取。[V6.0.0](docs/asic_baseline.md) 保留为初始基线。

- RV32I + Zmmul，支持 MUL、MULH、MULHSU、MULHU，无除法和取余
- 无外部停顿时，移位量 N 用 N+1 拍 EX，MUL 按 rs1 无符号值分为 8、16、32 拍 EX，三种高半乘法用 33 拍 EX。最后再用一拍 MEM。跳转成立后需额外一拍填充取指
- 默认关闭 IRQ，目标 Tang Nano 4K

## 默认配置

CPU 使用 325 LUT、87 FF、32 ALU、2 BSRAM。整机使用 579 LUT、217 FF、67 ALU、8 BSRAM、420 CLS。两个层级均为 0 DSP。布局选项 2、布线选项 1，全局 Fmax 为 30.780 MHz。

[正式构建、资源、时序及跑分对比](docs/asic_v6.0.11.md)

## 构建与测试

```powershell
./script/asic/build.ps1
./script/asic/firmware.ps1 -CoreMarkO3
python -B script/asic/benchmark.py build/asic_v6011_soc --coremark-o3
./script/asic/test_shift.ps1
```

构建输出位于 `build/asic_v6011_soc`。构建脚本默认使用本机 Java 17、sbt 和 Gowin 工具路径，可通过参数覆盖。已有布线目录时构建脚本会停止，避免覆盖产物。若 Verilator 编译预编译头时磁盘空间不足，见[低空间构建方法](docs/known_failures.md)。

从 V6.0.5 起，CoreMark 只报告 Zmmul `-O3`，Dhrystone 保留 100 次。以上命令将结果写入 `bench/o3_results.json`。已完成默认版综合、布线、位流生成、RTL 跑分、专项仿真和布线后网表功能检查，尚未上板。
