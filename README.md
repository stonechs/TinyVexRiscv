# Fazy

**中文** | [English](README.en.md)

**面向 FPGA 的超紧凑 RISC-V CPU。**

Fazy 在小型单时钟 RISC-V 内核中实现硬件乘法和移位。V5.0.30 默认配置在高云 Tang Nano 4K 上使用 272 个 CPU LUT4 等效单元。

[V5.0.30 合入与验证报告](docs/fazy_v5.0.30.md) · [已发布的 V5.0.29](https://github.com/stonechs/VexRiscv/releases/tag/fazy-v5.0.29)

## FPGA 资源

| 资源 | CPU | 整机 |
|---|---:|---:|
| LUT4 等效单元 | 272 | 474 |
| FF | 59 | 189 |
| ALU | 32 | 67 |
| CLS | — | 414 |
| DSP | — | 1 |
| BSRAM | — | 8 |

全局布线后 Fmax 为 **29.615 MHz**，板载时钟为 27 MHz。数据来自 GW1NSR-LV4CQN48PC6/I5 的一次高云综合和布局布线。LUT 统计包含 LUT1 至 LUT4，MUX2_LUT5 和 MUX2_LUT6 单独统计。

## 性能与实板验证

| 指标 | V5.0.30 |
|---|---:|
| CoreMark/MHz | 1.820847 |
| 27 MHz CoreMark | 49.16 |
| Dhrystone DMIPS/MHz | 0.734124 |
| 27 MHz DMIPS | 19.82 |

V5.0.30 的 RTL 仿真中，CoreMark 短测为 549,195 拍，Dhrystone 100 次为 77,528 拍。27 MHz 得分由仿真周期折算。EX 和 MEM 分时执行，乘法和移位共用一个 DSP，所有左移均在一拍 EX 内完成。

V5.0.30 尚未上板。已发布的 V5.0.29 默认版在 Tang Nano 4K 上通过 FPGA SRAM 校验及 JTAG 固件写入回读，实测 CoreMark 为 345,058 拍，Dhrystone 100 次为 47,816 拍。

## 功能

- 使用 FPGA DSP 实现硬件乘法和移位
- 同步寄存器堆和加载处理
- 独立指令与数据 RAM，支持 JTAG 加载
- GPIO 和 32 位定时器
- 可选电平中断和 MRET
- 发布包包含默认与 IRQ 两种高云工程

默认关闭地址越界检查，越界地址可能映射到已有存储位置。中断输入需要保持到被接受。

## 下载与构建

当前源码为 V5.0.30，尚未发布。可从 [Fazy V5.0.29](https://github.com/stonechs/VexRiscv/releases/tag/fazy-v5.0.29) 下载默认版或 IRQ 版 ZIP。每个压缩包包含高云工程、位流、RTL、固件及主机工具。使用发布页的 SHA256SUMS.txt 校验压缩包。

源码构建使用 Java 17、固定版本的 SBT 和 SpinalHDL，以及 Gowin EDA 1.9.11.03 Education。构建脚本使用固定的 VexRiscv 上游提交，输出位于 build/。

```powershell
./script/release_fazy/build.ps1 -Version 5.0.30
./script/release_fazy/build.ps1 -Version 5.0.30 -InterruptEnable 1
python -B script/release_fazy/test_dsp.py --version 5.0.30
python -B script/release_fazy/benchmark.py build/v5030_socdsp0_soc
```

默认配置为 SocDsp=0、DspOutputReg=1、TimerBits=32、BoundsCheck=0。配置说明见 [版本报告](docs/fazy_v5.0.30.md)。

## 源码与历史

- [CPU 和 SoC Scala 源码](src/fazy/scala)
- [板级 RTL](src/board/tangnano4k/rtl)
- [V5 开发汇总](docs/fazy_area_summary.md)
- [V4 历史文档](https://github.com/stonechs/VexRiscv/blob/1446d896/README-legacy.md)

Fazy V5 使用 `fazy-v5.0.x` 标签发布。
