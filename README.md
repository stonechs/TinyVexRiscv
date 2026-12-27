# ASIC V6.0.2

V6.0.2 在 [V6.0.1](docs/asic_v6.0.1.md) 的逐位移位器上增加 32 拍乘法，复用 EX→MEM 写回寄存器、右移通路、计数器和流水线暂停控制。[V6.0.0](docs/asic_baseline.md) 保留为无乘法基线。

- RV32I + Zmmul，支持 MUL、MULH、MULHSU、MULHU，无除法和取余
- 移位每拍一位，乘法每拍处理一位，均不使用 DSP
- 默认关闭 IRQ，目标 Tang Nano 4K

## 默认配置

CPU 使用 531 LUT、135 FF、76 ALU、2 BSRAM。整机使用 797 LUT、265 FF、113 ALU、8 BSRAM、549 CLS。两个层级均为 0 DSP。全局 Fmax 为 27.303 MHz。

[资源、时序、跑分及历史版本对比](docs/asic_v6.0.2.md)

## 构建与测试

```powershell
./script/asic/build.ps1
./script/asic/firmware.ps1
python -B script/asic/benchmark.py build/asic_v602_soc
./script/asic/test_shift.ps1
```

构建输出位于 `build/asic_v602_soc`。构建脚本默认使用本机 Java 17、sbt 和 Gowin 工具路径，可通过参数覆盖。已有布线目录时构建脚本会停止，避免覆盖产物。

默认固件启用 Zmmul，CoreMark 使用 `-Os`。报告中另列 RV32I 对照和 Zmmul `-O3` 的复现命令。已完成默认版综合、布线、位流生成、RTL 跑分、乘法及移位专项仿真，尚未上板。
