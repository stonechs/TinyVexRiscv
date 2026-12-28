# Atto V7.0.2

**中文** | [English](README.en.md)

Atto 是面向 Tang Nano 4K 的小型 RISC-V CPU。V7.0.2 支持 BEQ/BNE、JAL x0 和 JALR x0 在 EX 阶段提前取跳转目标。默认配置的 CPU 使用 **264 LUT**，整机使用 **452 LUT**。

[版本记录](docs/project_status.md) · [资源与验证报告](EXPERIMENT.md)

## 默认配置

| 资源 | CPU | 整机 |
|---|---:|---:|
| LUT | 264 | 452 |
| ALU | 32 | 67 |
| FF | 58 | 188 |
| BSRAM | 2 | 8 |
| DSP | 1 | 1 |
| CLS | — | 436 |

CPU 取综合报告，整机取布局布线报告。全局 Fmax 为 29.210 MHz，板载时钟为 27 MHz。

EX 与 MEM 分时执行，乘法和移位共用一个 MULTALU36X18，所有左移均在一拍 EX 内完成。支持独立指令和数据 RAM、JTAG 加载、GPIO、32 位定时器、可选电平中断和 MRET。默认关闭地址越界检查，越界地址可能映射到已有存储位置。中断输入需要保持到被接受。

Verilator 短测中，CoreMark 为 523,099 拍，Dhrystone 100 次为 74,228 拍，按 27 MHz 折算为 51.62 CoreMark 和 20.70 DMIPS。V7.0.2 尚未上板，未发布远程版本。

## 构建与测试

在 `atto` 工作树根目录运行。V7.0.2 沿用 `src/fazy` 和 `script/release_fazy`，构建输出独立保存在 `build/v702_*`。工具链见[环境记录](docs/environment.md)。

```powershell
./script/release_fazy/build.ps1 -Version 7.0.2
python -B script/release_fazy/test_dsp.py --version 7.0.2
python -B tests/fazy/atto_ex_redirect.py build/v702_socdsp0_soc
python -B script/release_fazy/benchmark.py build/v702_socdsp0_soc
python -B script/release_fazy/package_atto.py --version 7.0.2
```

[CPU 和 SoC 源码](src/fazy/scala) · [板级 RTL](src/board/tangnano4k/rtl) · [V5 历史](docs/fazy_area_summary.md)

本地版本标签为 `atto-v7.0.2`。
