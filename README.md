# ASIC V6.0.1

V6.0.1 在 [V6.0.0 基线](docs/asic_baseline.md) 上复用 EX→MEM 写回寄存器保存移位中间值，节省 32 个 FF。

- RV32I，移除乘法和 DSP
- 移位每拍处理一位
- 默认关闭 IRQ，目标 Tang Nano 4K

## 默认配置

CPU 使用 432 LUT、103 FF、43 ALU、2 BSRAM。整机使用 695 LUT、233 FF、79 ALU、8 BSRAM，DSP 为 0。全局 Fmax 为 30.233 MHz。

[V6.0.1 资源、时序和跑分对比](docs/asic_v6.0.1.md)

## 构建与测试

```powershell
./script/asic/build.ps1
./script/asic/firmware.ps1
python -B script/asic/benchmark.py build/asic_v601_soc
./script/asic/test_shift.ps1
```

构建输出位于 `build/asic_v601_soc`。构建脚本默认使用本机 Java 17、sbt 和 Gowin 工具路径，可通过参数覆盖。已有布线目录时构建脚本会停止，避免覆盖产物。

CPU 和整机资源分别统计。当前版本已完成默认版综合、布线、位流生成及 RTL 跑分和移位专项仿真，尚未上板。
