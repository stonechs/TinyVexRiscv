# ASIC V6.0.6

V6.0.6 把单步移位放在写回寄存器到加法器的反馈路径上。相比 [V6.0.5](docs/asic_v6.0.5.md)，CPU 从 440 降至 350 LUT（−20.45%），整机从 702 降至 606 LUT（−13.68%），FF 数量不变。[V6.0.0](docs/asic_baseline.md) 保留为初始基线。

- RV32I + Zmmul，支持 MUL、MULH、MULHSU、MULHU，无除法和取余
- 无外部停顿时，移位量 N 用 N+1 拍，MUL 用 32 拍，三种高半乘法用 33 拍
- 默认关闭 IRQ，目标 Tang Nano 4K

## 默认配置

CPU 使用 350 LUT、103 FF、43 ALU、2 BSRAM。整机使用 606 LUT、233 FF、79 ALU、8 BSRAM、455 CLS。两个层级均为 0 DSP。布局选项 2、布线选项 1，全局 Fmax 为 27.119 MHz。

[资源、时序、跑分及历史版本对比](docs/asic_v6.0.6.md)

## 构建与测试

```powershell
./script/asic/build.ps1
./script/asic/firmware.ps1 -CoreMarkO3
python -B script/asic/benchmark.py build/asic_v606_soc --coremark-o3
./script/asic/test_shift.ps1
```

构建输出位于 `build/asic_v606_soc`。构建脚本默认使用本机 Java 17、sbt 和 Gowin 工具路径，可通过参数覆盖。已有布线目录时构建脚本会停止，避免覆盖产物。

从 V6.0.5 起，CoreMark 只报告 Zmmul `-O3`，Dhrystone 保留 100 次。以上命令将结果写入 `bench/o3_results.json`。已完成默认版综合、布线、位流生成、RTL 跑分、专项仿真和布线后网表功能检查，尚未上板。
