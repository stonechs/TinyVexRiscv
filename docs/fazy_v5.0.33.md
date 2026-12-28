# Fazy V5.0.33　合并 RAM 装载优化与 MUX2 配置

2026-12-27，在 [V5.0.32](fazy_v5.0.32.md)（`a36183ac`）上合并远端 `fazy` 的两项改动。保留双 MULTALU36X18、EX/MEM 流水重叠、RAW 互锁和乘法高低字选择，未增加执行周期。

- `7e7343ff` 让指令和数据 RAM 共享装载地址选择逻辑，JTAG 的 ACK 和延后 Capture 共用字地址递增逻辑。
- `62a19ab7` 增加显式 MUX2 开关。发布工程保持 `ExplicitMux2=1`，允许用 `-ExplicitMux2 0` 单独构建对照工程。

远端的 [RAM 候选报告](fazy_reports/v5030.md) 和 [MUX 候选报告](fazy_reports/v5031.md) 使用了与本地历史版本重复的编号。两份原始数据另存为 `v5030_candidate.json` 和 `v5031_candidate.json`，本地历史报告及原始数据保持不变。

## 资源与时序

GW1NSR-LV4CQN48PC6/I5，Gowin Education 1.9.11.03。CPU 取综合报告的 system_cpu 子树，整机取布局布线报告。MUX 数量取布线后网表，单独列出 MUX2_LUT5 与 MUX2_LUT6。各配置使用 8 个 BSRAM、2 个 DSP Macro。内部写回的两个 Macro 约束到同一 DSP Block 的 DSP_R19[3][A/B]。

| 配置 | CPU LUT / ALU / FF | 整机 LUT / ALU / FF | MUX5 / MUX6 | CLS | Fmax MHz | 27 MHz Setup / Hold ns |
|---|---:|---:|---:|---:|---:|---:|
| V5.0.32 默认 | 280 / 43 / 66 | 483 / 79 / 196 | 152 / 24 | 416 | 30.904 | 4.679 / 0.411 |
| V5.0.33 默认 | 280 / 43 / 66 | 477 / 79 / 196 | 162 / 24 | 419 | 30.407 | 4.150 / 0.411 |
| V5.0.33 IRQ | 316 / 43 / 80 | 514 / 79 / 212 | 162 / 24 | 441 | 30.309 | 4.044 / 0.708 |
| V5.0.33 外部写回 | 398 / 43 / 97 | 601 / 79 / 227 | 58 / 0 | 432 | 29.970 | 3.671 / 0.558 |
| V5.0.33 关闭显式 MUX2 | 392 / 43 / 66 | 637 / 79 / 196 | 16 / 0 | 440 | 27.016 | 0.023 / 0.411 |

相对 V5.0.32，默认版整机少 6 LUT，增加 10 个 MUX2_LUT5 和 3 CLS，Fmax 下降 0.497 MHz。IRQ 版整机少 10 LUT、2 CLS。两版均达到 27 MHz，最紧建立路径从 FazyPipeline_saved 到指令 RAM。

关闭显式 MUX2 后，综合仍推断出 16 个 MUX2_LUT5。该对照工程采用布局选项 0，其余采用 2，布线选项均为 2。对照工程的最紧建立路径终点改为数据 RAM，余量仅 0.023 ns。数据取自单次静态时序分析，未做多种子统计或实板测试。

## 仿真与交付

Icarus 定向测试全部通过，默认 18 项、IRQ 19 项、外部写回 15 项、关闭显式 MUX2 18 项。各配置均检查 8192 组地址选择，三套内部写回配置各检查 107520 组 DSP 时钟与使能、2048 组乘法边界和停顿。JTAG 同步 ACK 测试通过，另通过 32768 次地址递增检查，覆盖 ACK、Capture、回绕和边界。

四套 Verilator 短测与 V5.0.32 的周期及停顿计数一致。CoreMark 为 345058 周期，退休 250881 条指令。Dhrystone 100 次为 47816 周期，退休 36213 条指令。IRQ 版跑分时中断输入拉低。CoreMark 未达到正式计分的 10 秒要求。以下总分按仿真周期与频率折算。

| 配置 | CoreMark/MHz | 27 MHz CoreMark | Fmax CoreMark | DMIPS/MHz | 27 MHz DMIPS | Fmax DMIPS |
|---|---:|---:|---:|---:|---:|---:|
| 默认 | 2.898064 | 78.25 | 88.12 | 1.190296 | 32.14 | 36.19 |
| IRQ | 2.898064 | 78.25 | 87.84 | 1.190296 | 32.14 | 36.08 |
| 外部写回 | 2.898064 | 78.25 | 86.85 | 1.190296 | 32.14 | 35.67 |
| 关闭显式 MUX2 | 2.898064 | 78.25 | 78.29 | 1.190296 | 32.14 | 32.16 |

[四套配置的计数与 SHA-256](fazy_reports/v5033.json) · [默认版和 IRQ 版工程、位流及校验文件](https://github.com/stonechs/VexRiscv/releases/tag/fazy-v5.0.33)

两个 ZIP 均已解压校验，并用 gw_sh 从包内工程重新生成位流。去除生成时间注释后，位流逐字节一致。

## 复现

工具链见[环境记录](environment.md)。在本版本工作树运行以下命令，保持 SocDsp=0、TimerBits=32、BoundsCheck=0。

```powershell
$env:OSS_CAD_SUITE="$env:LOCALAPPDATA/oss-cad-suite"
$env:GOWIN_IDE='C:/Gowin/Gowin_V1.9.11.03_Education_x64/IDE'
foreach ($cfg in @(@(1,0,1,'v5033_socdsp0_soc'), @(1,1,1,'v5033_socdsp0_irq_soc'),
                   @(0,0,1,'v5033_ext_socdsp0_soc'), @(1,0,0,'v5033_socdsp0_nomux2_soc'))) {
    $mode, $irq, $mux, $name = $cfg
    ./script/release_fazy/build.ps1 -Version 5.0.33 -DspOutputReg $mode -InterruptEnable $irq -ExplicitMux2 $mux
    python -B script/release_fazy/test_dsp.py --version 5.0.33 --dsp-output-reg $mode --interrupt-enable $irq --explicit-mux2 $mux
    python -B script/release_fazy/benchmark.py "build/$name"
}
python -B tests/jtag/test_sync_ack.py build/v5033_socdsp0_soc
$env:PATH="$env:OSS_CAD_SUITE/bin;$env:OSS_CAD_SUITE/lib;$env:PATH"
iverilog.exe -g2012 -s loader_increment_tb -o build/v5033_inc.vvp src/board/tangnano4k/rtl/jtag_user1_word_loader_ram.v tests/jtag/v5030_loader_increment_tb.v
vvp.exe build/v5033_inc.vvp
```
