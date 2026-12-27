# ASIC V6.0.4

V6.0.4 让四条乘法指令复用整数加减法器，移除 33 位乘法专用加减链。沿用 [V6.0.3](docs/asic_v6.0.3.md) 的单字累加方案，乘法、移位和写回共用一个 32 位寄存器。CPU 的 ALU 和 FF 数均与无乘法的 [V6.0.1](docs/asic_v6.0.1.md) 相同。[V6.0.0](docs/asic_baseline.md) 保留为初始基线。

- RV32I + Zmmul，支持 MUL、MULH、MULHSU、MULHU，无除法和取余
- 移位每拍一位，乘法每拍处理一位，均不使用 DSP
- 默认关闭 IRQ，目标 Tang Nano 4K

## 默认配置

CPU 使用 572 LUT、103 FF、43 ALU、2 BSRAM。整机使用 840 LUT、233 FF、79 ALU、8 BSRAM、537 CLS。两个层级均为 0 DSP。全局 Fmax 为 27.536 MHz。

[资源、时序、跑分及历史版本对比](docs/asic_v6.0.4.md)

## 构建与测试

```powershell
./script/asic/build.ps1
./script/asic/firmware.ps1
python -B script/asic/benchmark.py build/asic_v604_soc
./script/asic/test_shift.ps1
```

构建输出位于 `build/asic_v604_soc`。构建脚本默认使用本机 Java 17、sbt 和 Gowin 工具路径，可通过参数覆盖。已有布线目录时构建脚本会停止，避免覆盖产物。

默认固件启用 Zmmul，CoreMark 使用 `-Os`。报告中另列 RV32I 对照和 Zmmul `-O3` 的复现命令。已完成默认版综合、布线、位流生成、RTL 跑分、乘法及移位专项仿真，尚未上板。
