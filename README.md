# Atto V7.1.2

**中文** | [English](README.en.md) | [版本记录](docs/project_status.md) | [实测报告](EXPERIMENT.md)

> 本工作树为 [乘移因子与 DSP 预装优化实验](EXPERIMENT.md)。CPU 降至 298 LUT 和 144 MUX，整机 377 CLS，Fmax 31.051 MHz。下文为 V7.1.2 正式版记录。

V7.1.2 复用寄存器堆第二读口的地址逻辑，在 Decode 阶段将 U 型立即数的 5 位送入 DSP。保留 V7.1.1 的两拍执行和下降沿取指。原有的重叠流水设计保留在 `atto-v7.1.0`。

## 默认设计

- 面向 Tang Nano 4K 的 RV32I + Zmmul 处理器，支持整数乘法，除法和取余由软件实现。
- 普通指令占用 EX、MEM 各一拍。前一条退出 MEM 时，下一条才能进入 EX。命令未接收或加载响应未到时，保持当前阶段。
- MEM 下降沿，寄存器堆使用当前指令的输出字段写回，指令 RAM 同时读取下一条 PC。两个 `MULTALU36X18` 宏共用一个物理 DSP 块，执行加减、乘法和移位，上半宏还分时保存 EX 的 29 位编码数据，其中 5 位与寄存器堆第二读口地址共用。
- 8 KiB 指令 RAM，4 KiB 数据 RAM，GPIO、32 位定时器及 JTAG 加载与状态读取。默认关闭中断和越界检查，越界地址可能映射到已有存储位置。

## 资源与性能

| 资源 | CPU | 整机 |
|---|---:|---:|
| LUT | 306 | 502 |
| MUX5 / MUX6 | 122 / 27 | 164 / 43 |
| MUX | 149 | 207 |
| ALU | 11 | 45 |
| LUT+MUX+ALU | 466 | 754 |
| FF | 15 | 146 |
| BSRAM | 2 | 8 |
| DSP 宏 | 2 | 2 |
| CLS | — | 378 |

CPU 的 LUT、FF、ALU 取综合报告的 `system_cpu` 子树，整机数据和全部 MUX 数量取布线结果。27 MHz 下建立和保持余量分别为 5.038 ns、0.708 ns，Fmax 为 **31.251 MHz**。相比 V7.1.1，CPU 减少 5 LUT，增加 5 个 MUX5，整机减少 4 CLS。

Verilator 短测中 CoreMark 用时 501,763 拍，Dhrystone 100 次用时 72,427 拍。按 27 MHz 折算为 **53.81 CoreMark、21.22 DMIPS**，与 V7.1.1 同频得分相同。尚未上板验证。

## 构建与测试

使用 `atto-v7.1.2` 对应的源码，在工作树根目录按[环境记录](docs/environment.md)配置工具。版本参数只选择构建配置和输出目录。V7.1 沿用 Fazy 的 `-ExplicitMux2` 参数，默认值为 1。旧的 `-WideMuxMode` 仅适用于 V7.0.13。

```powershell
./script/release_fazy/build.ps1 -Version 7.1.2 -Gowin (Get-Command gw_sh.exe).Source
$d = 'build/v712_socdsp0_soc'
python -B script/release_fazy/test_dsp.py --version 7.1.2
python -B tests/jtag/test_sync_ack.py $d
python -B script/release_fazy/benchmark.py $d
python -B script/release_fazy/package_atto.py --version 7.1.2
```

默认版输出位于 `build/v712_socdsp0_soc/`。打包后可在本地打开[工程压缩包](dist/V7.1.2/release/AttoV7.1.2.zip)、[位流](dist/V7.1.2/release/AttoV7.1.2.fs)和[校验清单](dist/V7.1.2/release/SHA256SUMS.txt)。复建请使用新目录，旧版交付件保留在各自的版本目录中。

[CPU 和 SoC 源码](src/fazy/scala) · [板级 RTL](src/board/tangnano4k/rtl) · [文档索引](docs/README.md)
