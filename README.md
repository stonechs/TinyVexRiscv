# ASIC V6.0.3

V6.0.3 在 [V6.0.2](docs/asic_v6.0.2.md) 的基础上按指令分别计算乘积低字或高字。乘法和逐位移位共用 EX→MEM 写回寄存器、计数器及暂停控制，省下 32 个 FF。CPU 与整机的 FF 数均回到无乘法的 [V6.0.1](docs/asic_v6.0.1.md) 水平。[V6.0.0](docs/asic_baseline.md) 保留为初始基线。

- RV32I + Zmmul，支持 MUL、MULH、MULHSU、MULHU，无除法和取余
- 移位每拍一位，乘法每拍处理一位，均不使用 DSP
- 默认关闭 IRQ，目标 Tang Nano 4K

## 默认配置

CPU 使用 563 LUT、103 FF、76 ALU、2 BSRAM。整机使用 830 LUT、233 FF、113 ALU、8 BSRAM、559 CLS。两个层级均为 0 DSP。全局 Fmax 为 30.643 MHz。

[资源、时序、跑分及历史版本对比](docs/asic_v6.0.3.md)

## 构建与测试

```powershell
./script/asic/build.ps1
./script/asic/firmware.ps1
python -B script/asic/benchmark.py build/asic_v603_soc
./script/asic/test_shift.ps1
```

构建输出位于 `build/asic_v603_soc`。构建脚本默认使用本机 Java 17、sbt 和 Gowin 工具路径，可通过参数覆盖。已有布线目录时构建脚本会停止，避免覆盖产物。

默认固件启用 Zmmul，CoreMark 使用 `-Os`。报告中另列 RV32I 对照和 Zmmul `-O3` 的复现命令。已完成默认版综合、布线、位流生成、RTL 跑分、乘法及移位专项仿真，尚未上板。
