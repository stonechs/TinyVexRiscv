# Fazy

**中文** | [English](README.en.md)

**面向 FPGA 的超紧凑 RISC-V CPU。**

Fazy 在小型单时钟 RISC-V 内核中实现硬件乘法和移位。V5.0.36 默认配置在高云 Tang Nano 4K 上使用 310 个 CPU LUT4 等效单元和 55 个 CPU FF。

[下载 V5.0.33](https://github.com/stonechs/VexRiscv/releases/tag/fazy-v5.0.33) · [V5.0.36 版本报告](docs/fazy_reports/fazy_v5.0.36.md) · [V5.0.36 构建数据](docs/fazy_reports/v5036.json)

## FPGA 资源

| 资源 | CPU | 整机 |
|---|---:|---:|
| LUT4 等效单元 | 310 | 503 |
| FF | 55 | 185 |
| ALU | 11 | 45 |
| CLS | — | 418 |
| DSP Macro | 2 | 2 |
| BSRAM | — | 8 |

全局布线后 Fmax 为 **29.431 MHz**，板载时钟为 27 MHz。数据来自 GW1NSR-LV4CQN48PC6/I5 的一次高云综合和布局布线。LUT 统计包含 LUT1 至 LUT4，MUX2_LUT5 和 MUX2_LUT6 单独统计。

## 性能与实板验证

| 指标 | V5.0.36 |
|---|---:|
| CoreMark/MHz | 2.898064 |
| 27 MHz CoreMark | 78.25 |
| Dhrystone DMIPS/MHz | 1.190296 |
| 27 MHz DMIPS | 32.14 |

V5.0.36 默认版与 V5.0.35 的 RTL 相同。开启 IRQ 后保留 DSP 加减法、EX PC 压缩和取指 MUX，复用取指加法器生成中断入口和返回地址。IRQ 版 CPU 使用 333 LUT、11 ALU、69 FF，整机 445 CLS，布线后 Fmax 为 29.365 MHz。两版均使用同一物理 DSP Block 中的两个 `MULTALU36X18`，保留 EX/MEM 流水重叠和 RAW 互锁。

无中断服务时，CoreMark 仿真短测为 345,058 拍，Dhrystone 100 次为 47,816 拍。V5.0.36 尚未上板。V5.0.29 默认版已在 Tang Nano 4K 上实测相同周期数。

## 功能

- 使用 FPGA DSP 实现硬件乘法和移位
- 同步寄存器堆和加载处理
- 独立指令与数据 RAM，支持 JTAG 加载
- GPIO 和 32 位定时器
- 可选电平中断和 MRET
- 发布包包含默认与 IRQ 两种高云工程

默认关闭地址越界检查，越界地址可能映射到已有存储位置。中断输入需要保持到被接受。

## 下载与构建

可从 [Fazy V5.0.33](https://github.com/stonechs/VexRiscv/releases/tag/fazy-v5.0.33) 下载默认版或 IRQ 版 ZIP。每个压缩包包含高云工程、位流、RTL、固件及主机工具。使用发布页的 SHA256SUMS.txt 校验压缩包。

源码构建使用 Java 17、固定版本的 SBT 和 SpinalHDL，以及 Gowin EDA 1.9.11.03 Education。构建脚本使用固定的 VexRiscv 上游提交，输出位于 build/。

```powershell
./script/release_fazy/build.ps1 -Version 5.0.36
./script/release_fazy/build.ps1 -Version 5.0.36 -InterruptEnable 1
python -B script/release_fazy/test_dsp.py --version 5.0.36
python -B script/release_fazy/benchmark.py build/v5036_socdsp0_soc
python -B script/release_fazy/test_dsp.py --version 5.0.36 --interrupt-enable 1
python -B script/release_fazy/benchmark.py build/v5036_socdsp0_irq_soc
```

默认配置为 SocDsp=0、DspOutputReg=1、TimerBits=32、BoundsCheck=0。配置说明见 [V5.0.36 版本报告](docs/fazy_reports/fazy_v5.0.36.md)。

### MUX2 开关

`ExplicitMux2` 默认为 `1`，显式例化 Gowin 的 `MUX2_LUT5` 和 `MUX2_LUT6`。传入 `0` 后，CPU 与 SoC 使用普通二选一表达式，由综合器自行映射。两种配置使用独立输出目录。详见[本版验证记录](docs/fazy_reports/fazy_v5.0.36.md)。

```powershell
./script/release_fazy/build.ps1 -Version 5.0.36 -ExplicitMux2 0
python -B script/release_fazy/test_dsp.py --version 5.0.36 --explicit-mux2 0
```

## 源码与历史

- [CPU 和 SoC Scala 源码](src/fazy/scala)
- [板级 RTL](src/board/tangnano4k/rtl)
- [V5 开发汇总](docs/fazy_reports/fazy_area_summary.md)
- [V4 历史文档](https://github.com/stonechs/VexRiscv/blob/1446d896/README-legacy.md)

Fazy V5 使用 `fazy-v5.0.x` 标签发布。
