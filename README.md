# ASIC V6.0.5

V6.0.5 将逐位移位接入 [V6.0.4](docs/asic_v6.0.4.md) 的整数与乘法共享通路，CPU 减少 132 个 LUT，整机减少 75 个 CLS。与无乘法的 [V6.0.1](docs/asic_v6.0.1.md) 相比，CPU 多 8 个 LUT，FF、ALU、BSRAM、DSP 数量相同。[V6.0.0](docs/asic_baseline.md) 保留为初始基线。

- RV32I + Zmmul，支持 MUL、MULH、MULHSU、MULHU，无除法和取余
- 移位每拍一位，乘法每拍处理一位，均不使用 DSP
- 默认关闭 IRQ，目标 Tang Nano 4K

## 默认配置

CPU 使用 440 LUT、103 FF、43 ALU、2 BSRAM。整机使用 702 LUT、233 FF、79 ALU、8 BSRAM、462 CLS。两个层级均为 0 DSP。布局选项 2、布线选项 1，全局 Fmax 为 27.159 MHz。

[资源、时序、跑分及历史版本对比](docs/asic_v6.0.5.md)

## 构建与测试

```powershell
./script/asic/build.ps1
./script/asic/firmware.ps1 -CoreMarkO3
python -B script/asic/benchmark.py build/asic_v605_soc --coremark-o3
./script/asic/test_shift.ps1
```

构建输出位于 `build/asic_v605_soc`。构建脚本默认使用本机 Java 17、sbt 和 Gowin 工具路径，可通过参数覆盖。已有布线目录时构建脚本会停止，避免覆盖产物。

从 V6.0.5 起，CoreMark 只报告 Zmmul `-O3`，Dhrystone 保留 100 次。以上命令将结果写入 `bench/o3_results.json`。已完成默认版综合、布线、位流生成、RTL 跑分和专项仿真，尚未上板。
