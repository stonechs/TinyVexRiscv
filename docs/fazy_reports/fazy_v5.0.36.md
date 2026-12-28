# Fazy V5.0.36　默认核与 IRQ 版共用 DSP 数据通路

2026-12-28，基于 [V5.0.35](fazy_v5.0.35.md) 的 `161dcb62` 合入 [IRQ 优化](irq_default_datapath.md)（`b9a653b2`）。默认配置仍关闭 IRQ，生成的 RTL 与 V5.0.35 的 SHA-256 一致。开启 IRQ 后仍使用共享 DSP 加减法、单比特 EX PC 重建、专用取指 MUX 和 MEM 目的寄存器编码。

## 中断处理

[取指逻辑](../../src/fazy/scala/FazyFetch.scala)在 Decode 可以推进时接收电平中断。EX 跳转优先，受理后保存被中断指令的地址，跳到 0x20。MRET 返回保存的地址。中断源应保持到接收，不保证捕获单拍脉冲。

IRQ 和 MRET 共用取指加法器。将目标字地址右移一位，同时送入两个加法输入，以目标字地址的最低位作为进位输入。这样可直接得到目标地址，省去加法器输出端的选择逻辑。新增的 14 个 CPU FF 包括 11 位返回字地址、1 位中断状态和 2 位输入同步寄存器。

## 综合和布局布线

GW1NSR-LV4CQN48PC6/I5，Gowin Education 1.9.11.03，27 MHz，布局和布线选项均为 2。CPU 取综合 XML 的 `system_cpu` 子树，整机资源取布线报告，MUX 数量取布线网表。Fmax 来自单次静态时序分析。[构建数据及哈希](v5036.json)

| 配置 | CPU LUT / ALU / FF | 整机 LUT / ALU / FF | MUX5 / MUX6 | CLS | Fmax MHz | Setup / Hold ns |
|---|---|---|---|---:|---:|---:|
| V5.0.35 IRQ | 316 / 43 / 80 | 514 / 79 / 212 | 162 / 24 | 441 | 30.309 | 4.044 / 0.708 |
| V5.0.36 默认 | 310 / 11 / 55 | 503 / 45 / 185 | 189 / 53 | 418 | 29.431 | 3.060 / 0.411 |
| V5.0.36 IRQ | 333 / 11 / 69 | 530 / 45 / 201 | 191 / 53 | 445 | 29.365 | 2.984 / 0.708 |

与旧 IRQ 版相比，整机减少 34 ALU 和 11 FF，增加 16 LUT 和 4 CLS，Fmax 降低 0.944 MHz。两套新工程均使用 8 个 BSRAM，两个 MULTALU36X18 约束在同一物理块 DSP_R19[3] 的 A/B 两半。IRQ 版 RTL 与实验版逐字节相同。

## 仿真和跑分

默认版通过 21 组定向仿真，IRQ 版通过 24 组。两者都覆盖 5,119 次 EX PC 检查和 18,496 次共享加法及地址检查。IRQ 版另覆盖 100 次中断请求、中断期间复位、全部 2,048 个返回字地址、EX 跳转优先级和 32 个与 MRET 仅差一位的指令。默认工程通过 USER1 同步 ACK、USER2 状态、地址边界和 32,768 次增址检查。

在 Verilator 短测中，IRQ 输入保持低电平，未计入中断处理时间。两套结果均与 V5.0.35 相同。CoreMark 每 MHz 为 2.898064，Dhrystone 每 MHz 为 1.190296 DMIPS。以下分数按对应频率折算，尚未上板，CoreMark 短测不满足正式计分的 10 秒要求。

| 测试 | 周期 | 退休指令 | RAW 停顿 | 27 MHz | 默认版 Fmax | IRQ 版 Fmax |
|---|---:|---:|---:|---:|---:|---:|
| CoreMark | 345,058 | 250,881 | 62,563 | 78.25 | 85.29 | 85.10 |
| Dhrystone 100 次，DMIPS | 47,816 | 36,213 | 6,501 | 32.14 | 35.03 | 34.95 |

本次验证默认版和 IRQ 版，未重跑外部写回、关闭显式 MUX2 等其他配置。

## 复现

从 `fazy-v5.0.36` 对应源码在新的工作树中执行。工具链见[环境记录](../environment.md)。版本参数用于选择输出目录。

```powershell
$env:OSS_CAD_SUITE="$env:LOCALAPPDATA/oss-cad-suite"
$env:GOWIN_IDE='C:/Gowin/Gowin_V1.9.11.03_Education_x64/IDE'
$env:JAVA_TOOL_OPTIONS='-XX:ActiveProcessorCount=2'
foreach ($irq in 1,0) {
    $dir = if ($irq) { 'build/v5036_socdsp0_irq_soc' } else { 'build/v5036_socdsp0_soc' }
    ./script/release_fazy/build.ps1 -Version 5.0.36 -InterruptEnable $irq
    python -B script/release_fazy/test_dsp.py --version 5.0.36 --interrupt-enable $irq
    if ($LASTEXITCODE) { throw "Directed tests failed $dir" }
    python -B script/release_fazy/benchmark.py $dir
    if ($LASTEXITCODE) { throw "Benchmarks failed $dir" }
}
python -B tests/jtag/test_sync_ack.py build/v5036_socdsp0_soc
$env:PATH="$env:OSS_CAD_SUITE/bin;$env:OSS_CAD_SUITE/lib;$env:PATH"
iverilog.exe -g2012 -s loader_increment_tb -o build/v5036_inc.vvp src/board/tangnano4k/rtl/jtag_user1_word_loader_ram.v tests/jtag/v5030_loader_increment_tb.v
vvp.exe build/v5036_inc.vvp
```
