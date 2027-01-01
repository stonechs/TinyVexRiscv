# Fazy V5.0.38 的 Yosys FPGA 综合

2026-12-31 · 基于 `5c23d5b0` · Tang Nano 4K 默认配置

[@tansiret](https://github.com/tansiret) 在 [PR #1](https://github.com/stonechs/TinyVexRiscv/pull/1) 中给出了基于早期 V4 工程的开源 FPGA 流程。这里将其中的专用 JTAG 管脚处理和 Yosys 综合思路适配到本分支的源码构建入口。默认 Gowin 工程和约束继续使用原有接口。

## 复现

```powershell
./script/release_fazy/build.ps1 -Version 5.0.38 -OssCad
$d = 'build/v5038_socdsp0_soc_oss'
python -B script/oss_fpga.py $d --test "$env:GOWIN_IDE/simlib/gw1n/prim_sim.v"
```

第一行需要 Scala 构建环境、Python 3、Yosys，输出目录须为新目录。Windows 默认查找 `%LOCALAPPDATA%/oss-cad-suite`，也可设置 `OSS_CAD_SUITE` 或使用 `PATH`。最后一行是可选的仿真步骤，另需 Icarus 和 Gowin GW1N 原语模型。`GOWIN_IDE` 指向 IDE 目录。

## 综合与验证

- 板级外部复位异步置位，PLL 失锁在系统时钟上升沿采样，锁定后两拍释放。`OSS_CAD` 只隐藏专用 TAP 的四个外部引脚，保留内部 USER1 和 USER2。
- `script/oss_mux.v` 将显式宽 MUX 还原为选择逻辑。Yosys 0.71+50 执行 `synth_gowin -nolutram -nowidelut` 和 `check -assert`，输出 `synth.json`、`gate.v` 和 `yosys.log`。脚本检查 TAP 连接、PLL、两个 MULTALU36X18 和 8 个 BSRAM。
- `tests/oss_board_tb.v` 驱动 PLL 和 TAP 硬宏输出，检查 RTL 复位时序。在默认 RTL、OSS 模式 RTL 和综合网表三种仿真中，通过 USER1 下载程序并恢复执行，CPU 将 `41 × 3` 写到 `0x2004`，暂停后回读均为 123。USER2 状态检查通过。

| Yosys 综合 | LUT / FF / ALU | MULTALU36X18 | BSRAM |
|---|---:|---:|---:|
| CPU | 432 / 57 / 11 | 2 | 2 |
| 整机 | 726 / 184 / 43 | 2 | 8 |

CPU 按 `synth.json` 的 `murax.system_cpu.` 实例名前缀统计。整机包含 CPU 及两个 BufferCC 子模块内的 4 个 FF。LUT 统计 LUT1 至 LUT4，FF 统计 DFF 系列。此处没有运行开源布局布线，不能据此推算 CLS 或 Fmax。

另行去掉 `-OssCad` 运行 Gowin 1.9.11.03。两条路径生成的 `MuraxJtag.v` 逐字节相同。Gowin 布线后整机 377 CLS、29.600 MHz，27 MHz 下建立和保持违例均为 0。`test_dsp.py --version 5.0.38` 通过 21 组定向仿真，`tests/jtag/test_sync_ack.py` 通过同步应答、状态和边界检查。原生 RTL 的 Verilator 短测为 CoreMark 345,058 周期、Dhrystone 100 次 47,816 周期。

本轮未上板。
