# ASIC V6.0.0

`asic` 分支的首个基线，源自 Fazy V5.0.29 后的提交 `9cd70778`。

- RV32I，移除乘法和 DSP
- 移位每拍处理一位
- 默认关闭 IRQ，目标 Tang Nano 4K

## 基线数据

CPU 使用 426 LUT、135 FF、43 ALU、2 BSRAM。整机使用 693 LUT、265 FF、79 ALU、8 BSRAM，DSP 为 0。全局 Fmax 为 30.342 MHz。

[资源、跑分及 FF 归属对比](docs/asic_baseline.md)

## 构建与测试

```powershell
./script/asic/build.ps1
./script/asic/firmware.ps1
python -B script/asic/benchmark.py build/asic_soc
./script/asic/test_shift.ps1
```

构建输出位于 `build/asic_soc`。构建脚本默认使用本机 Java 17、sbt 和 Gowin 工具路径，可通过参数覆盖。已有布线目录时构建脚本会停止，避免覆盖产物。

CPU 和整机资源分别统计。当前基线已完成默认版综合、布线、位流生成及 RTL 跑分和移位专项仿真，尚未上板。
