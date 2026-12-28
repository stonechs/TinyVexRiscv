# Atto V7.0.11

**中文** | [English](README.en.md)

Atto 是面向 Tang Nano 4K 的小型 RISC-V CPU。V7.0.11 让 DSP 反馈和写回复用低字节选择逻辑，并将加载指令的符号扩展限制在高位。相比 V7.0.10，CPU 减少 5 个 LUT，整机减少 2 个 LUT，CLS 增加 18 个，Fmax 提高 0.159 MHz。

[版本记录](docs/project_status.md) · [资源与验证报告](EXPERIMENT.md)

## 默认配置

| 资源 | CPU | 整机 |
|---|---:|---:|
| LUT | 253 | 462 |
| ALU | 13 | 48 |
| FF | 34 | 163 |
| BSRAM | 2 | 8 |
| DSP | 1 | 1 |
| CLS | — | 519 |

CPU 取综合报告，整机取布局布线报告。全局 Fmax 为 30.131 MHz，板载时钟为 27 MHz。建立和保持余量分别为 2.283 ns 和 0.411 ns。

EX 与 MEM 分时执行，乘法、移位和加减法共用一个 MULTALU36X18。BEQ/BNE 和无链接 JAL/JALR 仍可在 EX 提前取指，大小分支在 MEM 使用 DSP 的比较结果。支持独立指令和数据 RAM、JTAG 加载、GPIO、32 位定时器、可选电平中断和 MRET。默认关闭地址越界检查，越界地址可能映射到已有存储位置。中断输入需要保持到被接受。

V7.0.11 已通过 Tang Nano 4K 实板短测。CoreMark 为 523,099 拍，Dhrystone 100 次为 74,228 拍，与 Verilator 仿真一致。按 27 MHz 折算为 51.62 CoreMark 和 20.70 DMIPS。未发布远程版本。

## 构建与测试

在 `atto` 工作树根目录运行。V7.0.11 沿用 `src/fazy` 和 `script/release_fazy`，构建输出独立保存在 `build/v7011_*`。工具链见[环境记录](docs/environment.md)。

```powershell
./script/release_fazy/build.ps1 -Version 7.0.11
python -B script/release_fazy/test_dsp.py --version 7.0.11
python -B tests/fazy/atto_ex_redirect.py build/v7011_socdsp0_soc
python -B tests/fazy/atto_dsp_window.py build/v7011_socdsp0_soc --routed --feedback-mux
python -B script/release_fazy/benchmark.py build/v7011_socdsp0_soc
python -B script/release_fazy/package_atto.py --version 7.0.11
```

[CPU 和 SoC 源码](src/fazy/scala) · [板级 RTL](src/board/tangnano4k/rtl) · [V5 历史](docs/fazy_reports/fazy_area_summary.md)

默认版[工程压缩包](dist/V7.0.11/release/AttoV7.0.11.zip)和[位流](dist/V7.0.11/release/AttoV7.0.11.fs)由打包命令在本机生成。本地版本标签为 `atto-v7.0.11`。
