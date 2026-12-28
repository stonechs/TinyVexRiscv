# Atto V7.1.0

**中文** | [English](README.en.md) | [版本记录](docs/project_status.md) | [实测报告](EXPERIMENT.md)

## 下降沿取指实验 · 2026-12-28

当前分支 `exp/atto-v710-iram` 让指令 RAM 保持当前指令至 MEM 下降沿写回，DSP 在 EX 提供编码指令。默认 CPU 用 15 FF，整机 382 CLS、31.139 MHz。详见[测量、限制与复现](EXPERIMENT.md)。下文为前序实验及正式基线记录。

## 串行 EX/MEM 实验 · 2026-12-28

前序分支 `exp/atto-v710-serial` 基于 V7.1.0。普通指令占用 EX、MEM 各一拍，两级互斥，下一条在前一条退出 MEM 时进入 EX。默认 CPU 用 29 FF，整机 407 CLS、28.922 MHz。见[实验记录与复现命令](EXPERIMENT.md)。下文保留正式基线的配置、数据和发布说明。

## V7.1.0 正式基线

Atto V7.1 从 Fazy V5.0.36 重新起步。首版 V7.1.0 的 `src/` 和 `tests/` 与 `fazy` 提交 `f7bc1bba` 一致。旧版可从标签 `atto-v7.0.13` 检出。

## 默认设计

- 面向 Tang Nano 4K 的 RV32I + Zmmul 处理器。支持整数乘法，无硬件除法和取余。
- ID、EX、MEM 三级流水。取指就绪时，相邻独立普通指令可以每拍进入 EX。遇到读后写相关时，流水线等待寄存器堆写回。
- 两个 `MULTALU36X18` 宏分别使用同一个物理 DSP 块的 A、B 两半，用于整数加减、乘法和移位。
- 8 KiB 指令 RAM，4 KiB 数据 RAM，GPIO、32 位定时器及 JTAG 加载与状态读取。默认关闭中断和越界检查，越界地址可能映射到已有存储位置。

设计细节见 [Fazy V5.0.36 设计说明](docs/Fazy_cpu_design_v5036.pdf) 和[来源版本报告](docs/fazy_reports/fazy_v5.0.36.md)。

## 资源与性能

| 资源 | CPU | 整机 |
|---|---:|---:|
| LUT | 310 | 503 |
| FF | 55 | 185 |
| ALU | 11 | 45 |
| BSRAM | 2 | 8 |
| DSP 宏 | 2 | 2 |
| CLS | — | 418 |

CPU 数据来自综合报告的 `system_cpu` 子树，整机数据来自布线报告。27 MHz 下建立和保持余量分别为 3.060 ns、0.411 ns，Fmax 为 **29.431 MHz**。相比 V7.0.13 默认版，整机少用 114 CLS，多用 49 LUT、22 FF，少用 3 ALU。

Verilator 短测中 CoreMark 用时 345,058 拍，Dhrystone 100 次用时 47,816 拍。按 27 MHz 折算为 **78.25 CoreMark、32.14 DMIPS**。尚未上板验证。

## 构建与测试

使用 `atto-v7.1.0` 对应的源码，在工作树根目录按[环境记录](docs/environment.md)配置工具。版本参数只选择构建配置和输出目录。V7.1 沿用 Fazy 的 `-ExplicitMux2` 参数，默认值为 1。旧的 `-WideMuxMode` 仅适用于 V7.0.13。

```powershell
./script/release_fazy/build.ps1 -Version 7.1.0 -Gowin (Get-Command gw_sh.exe).Source
$d = 'build/v710_socdsp0_soc'
python -B script/release_fazy/test_dsp.py --version 7.1.0
python -B tests/jtag/test_sync_ack.py $d
python -B script/release_fazy/benchmark.py $d
python -B script/release_fazy/package_atto.py --version 7.1.0
```

默认版输出位于 `build/v710_socdsp0_soc/`。打包后可在本地打开[工程压缩包](dist/V7.1.0/release/AttoV7.1.0.zip)、[位流](dist/V7.1.0/release/AttoV7.1.0.fs)和[校验清单](dist/V7.1.0/release/SHA256SUMS.txt)。复建请使用新目录，旧版交付件保留在各自的版本目录中。

[CPU 和 SoC 源码](src/fazy/scala) · [板级 RTL](src/board/tangnano4k/rtl) · [文档索引](docs/README.md)
