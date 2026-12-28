# Atto V7.0.13

**中文** | [English](README.en.md)

Atto 是面向 Tang Nano 4K 的小型 RISC-V CPU。V7.0.13 新增 `WideMuxMode`。默认模式 2 与 V7.0.12 生成相同的 RTL。选择模式 1 可将整机占用从 532 CLS 降到 462 CLS，整机 LUT 从 454 增至 542，Fmax 从 28.242 MHz 降到 27.324 MHz。发布包采用默认模式，模式 1 可按下方命令从源码构建。

[版本记录](docs/project_status.md) · [资源与验证报告](EXPERIMENT.md)

## 默认配置

| 资源 | CPU | 整机 |
|---|---:|---:|
| LUT | 246 | 454 |
| ALU | 13 | 48 |
| FF | 34 | 163 |
| BSRAM | 2 | 8 |
| DSP | 1 | 1 |
| CLS | — | 532 |

CPU 取综合报告，整机取布局布线报告。全局 Fmax 为 28.242 MHz，板载时钟为 27 MHz。建立和保持余量分别为 0.814 ns 和 0.408 ns。

EX 与 MEM 分时执行，乘法、移位和加减法共用一个 MULTALU36X18。BEQ/BNE 和无链接 JAL/JALR 仍可在 EX 提前取指，大小分支在 MEM 使用 DSP 的比较结果。支持独立指令和数据 RAM、JTAG 加载、GPIO、32 位定时器、可选电平中断和 MRET。默认关闭地址越界检查，越界地址可能映射到已有存储位置。中断输入需要保持到被接受。

V7.0.13 的 Verilator 仿真结果与 V7.0.12 一致。CoreMark 为 523,099 拍，Dhrystone 100 次为 74,228 拍。按 27 MHz 折算为 51.62 CoreMark 和 20.70 DMIPS。本版尚未上板验证。

## 构建与测试

在 `atto` 工作树根目录运行。V7.0.13 沿用 `src/fazy` 和 `script/release_fazy`，构建输出独立保存在 `build/v7013_*`。工具链见[环境记录](docs/environment.md)。

```powershell
./script/release_fazy/build.ps1 -Version 7.0.13
python -B script/release_fazy/test_dsp.py --version 7.0.13
python -B tests/fazy/atto_ex_redirect.py build/v7013_socdsp0_soc
python -B tests/fazy/atto_mux.py build/v7013_socdsp0_soc
python -B tests/fazy/atto_dsp_window.py build/v7013_socdsp0_soc --routed --feedback-mux
python -B script/release_fazy/benchmark.py build/v7013_socdsp0_soc
python -B script/release_fazy/package_atto.py --version 7.0.13
```

### 选择 MUX 实现

`-WideMuxMode` 在生成 RTL 时选择 CPU 和 SoC 的多路选择器实现。板级 JTAG Loader 的地址选择独立配置。三种模式共用 sbt 工作目录，请依次构建。

| 模式 | 映射方式 | CPU LUT | 整机 LUT | 整机 CLS | Fmax |
|---|---|---:|---:|---:|---:|
| 0 | 普通 RTL，由综合器映射 | 623 | 843 | 526 | 30.971 MHz |
| 1 | 仅在选定路径显式使用 MUX2_LUT5/6，兼顾 CLS 和 LUT | 337 | 542 | **462** | 27.324 MHz |
| 2（默认） | 所有 `Cells.wide` 显式使用 MUX2_LUT5/6，保留原打包路径 | 246 | 454 | 532 | 28.242 MHz |

```powershell
./script/release_fazy/build.ps1 -Version 7.0.13 -WideMuxMode 0
python -B script/release_fazy/test_dsp.py --version 7.0.13 --wide-mux-mode 0
python -B tests/fazy/atto_ex_redirect.py build/v7013_socdsp0_mux0_soc
python -B tests/fazy/atto_mux.py build/v7013_socdsp0_mux0_soc
python -B tests/fazy/atto_dsp_window.py build/v7013_socdsp0_mux0_soc --routed

./script/release_fazy/build.ps1 -Version 7.0.13 -WideMuxMode 1
python -B script/release_fazy/test_dsp.py --version 7.0.13 --wide-mux-mode 1
python -B tests/fazy/atto_ex_redirect.py build/v7013_socdsp0_mux1_soc
python -B tests/fazy/atto_mux.py build/v7013_socdsp0_mux1_soc
python -B tests/fazy/atto_dsp_window.py build/v7013_socdsp0_mux1_soc --routed --feedback-mux
python -B script/release_fazy/benchmark.py build/v7013_socdsp0_mux1_soc
```

模式 1 和 2 可加 `--feedback-mux` 检查 DSP 反馈端是否由 MUX5 直接驱动。[三种模式的资源与时序对照](EXPERIMENT.md)

[CPU 和 SoC 源码](src/fazy/scala) · [板级 RTL](src/board/tangnano4k/rtl) · [V5 历史](docs/fazy_reports/fazy_area_summary.md)

默认版[工程压缩包](dist/V7.0.13/release/AttoV7.0.13.zip)和[位流](dist/V7.0.13/release/AttoV7.0.13.fs)由打包命令在本机生成。本地版本标签为 `atto-v7.0.13`。
