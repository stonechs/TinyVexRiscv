# Atto V7.0.0

**中文** | [English](README.en.md)

Atto 是面向 Tang Nano 4K 的小型 RISC-V CPU。V7.0.0 从 [Fazy V5.0.30](docs/fazy_v5.0.30.md) 分出，合入[乘移与 JTAG 选择逻辑优化](docs/experiments/fazy-v5030-mux.md)。默认配置的 CPU 使用 **254 LUT**，整机使用 **450 LUT**。

[版本报告](docs/atto_v7.0.0.md) · [资源、时序与位流校验值](docs/atto_reports/v700.json)

## 默认配置

| 资源 | CPU | 整机 |
|---|---:|---:|
| LUT | 254 | 450 |
| ALU | 32 | 67 |
| FF | 59 | 189 |
| BSRAM | 2 | 8 |
| DSP | 1 | 1 |
| CLS | — | 433 |

CPU 取综合报告，整机取布局布线报告。整机另有 180 个 MUX2_LUT5 和 24 个 MUX2_LUT6。全局 Fmax 为 28.084 MHz，板载时钟为 27 MHz。

EX 与 MEM 分时执行，乘法和移位共用一个 MULTALU36X18，所有左移均在一拍 EX 内完成。支持独立指令和数据 RAM、JTAG 加载、GPIO、32 位定时器、可选电平中断和 MRET。默认关闭地址越界检查，越界地址可能映射到已有存储位置。中断输入需要保持到被接受。

Verilator 短测中，CoreMark 为 549,195 拍，Dhrystone 100 次为 77,528 拍，按 27 MHz 折算为 49.16 CoreMark 和 19.82 DMIPS。V7.0.0 尚未上板，未发布远程版本。

## 构建与测试

在 `atto` 工作树根目录运行。V7.0.0 沿用 `src/fazy` 和 `script/release_fazy`，构建输出独立保存在 `build/v700_*`。工具链见[环境记录](docs/environment.md)。

```powershell
./script/release_fazy/build.ps1 -Version 7.0.0
./script/release_fazy/build.ps1 -Version 7.0.0 -InterruptEnable 1
python -B script/release_fazy/test_dsp.py --version 7.0.0
python -B script/release_fazy/test_dsp.py --version 7.0.0 --interrupt-enable 1
python -B script/release_fazy/benchmark.py build/v700_socdsp0_soc
```

[CPU 和 SoC 源码](src/fazy/scala) · [板级 RTL](src/board/tangnano4k/rtl) · [V5 历史](docs/fazy_area_summary.md)

本地版本标签为 `atto-v7.0.0`。
