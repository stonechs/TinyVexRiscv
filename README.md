# Atto V7.0.6

**中文** | [English](README.en.md)

Atto 是面向 Tang Nano 4K 的小型 RISC-V CPU。V7.0.6 复用位运算输出和 DSP 反馈选择器，保留 15 位指令暂存。相比 V7.0.5，CPU 减少 25 个 LUT，整机减少 28 个 LUT 和 2 个 CLS。

[版本记录](docs/project_status.md) · [资源与验证报告](EXPERIMENT.md)

## 默认配置

| 资源 | CPU | 整机 |
|---|---:|---:|
| LUT | 299 | 505 |
| ALU | 13 | 48 |
| FF | 34 | 164 |
| BSRAM | 2 | 8 |
| DSP | 1 | 1 |
| CLS | — | 450 |

CPU 取综合报告，整机取布局布线报告。全局 Fmax 为 28.039 MHz，板载时钟为 27 MHz。建立和保持余量分别为 0.686 ns 和 0.408 ns。

EX 与 MEM 分时执行，乘法、移位和加减法共用一个 MULTALU36X18。BEQ/BNE 和无链接 JAL/JALR 仍可在 EX 提前取指，大小分支在 MEM 使用 DSP 的比较结果。支持独立指令和数据 RAM、JTAG 加载、GPIO、32 位定时器、可选电平中断和 MRET。默认关闭地址越界检查，越界地址可能映射到已有存储位置。中断输入需要保持到被接受。

Verilator 短测中，CoreMark 为 523,099 拍，Dhrystone 100 次为 74,228 拍，按 27 MHz 折算为 51.62 CoreMark 和 20.70 DMIPS。V7.0.6 尚未上板，未发布远程版本。

## 构建与测试

在 `atto` 工作树根目录运行。V7.0.6 沿用 `src/fazy` 和 `script/release_fazy`，构建输出独立保存在 `build/v706_*`。工具链见[环境记录](docs/environment.md)。

```powershell
./script/release_fazy/build.ps1 -Version 7.0.6
python -B script/release_fazy/test_dsp.py --version 7.0.6
python -B tests/fazy/atto_ex_redirect.py build/v706_socdsp0_soc
python -B script/release_fazy/benchmark.py build/v706_socdsp0_soc
python -B script/release_fazy/package_atto.py --version 7.0.6
```

[CPU 和 SoC 源码](src/fazy/scala) · [板级 RTL](src/board/tangnano4k/rtl) · [V5 历史](docs/fazy_area_summary.md)

默认版[工程压缩包](dist/V7.0.6/release/AttoV7.0.6.zip)和[位流](dist/V7.0.6/release/AttoV7.0.6.fs)由打包命令在本机生成。本地版本标签为 `atto-v7.0.6`。
