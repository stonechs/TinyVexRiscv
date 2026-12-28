# 在 Fazy V5.0.35 默认核上增加 IRQ

2026-12-28，基线为 fazy 的 `161dcb62`，延续 `exp/fazy-irq-dsp-alu-20261228`。本次保留默认核的共享 DSP 加法、PC 压缩、取指 MUX、寄存器堆和 MEM 目的标签编码。[上一轮](irq_compact_pc_experiment.md)的独立加法器方案仅作对照。

## 增量

相对正式分支，硬件源码只改 [GenerateFazy.scala](../../src/fazy/scala/GenerateFazy.scala) 和 [FazyFetch.scala](../../src/fazy/scala/FazyFetch.scala)。IRQ 开关不再改变主 ALU 和流水寄存器的实现。关闭 IRQ 重新生成的 MuraxJtag.v 与原默认版逐字节相同，SHA-256 为 `5cbe51df4e39df3aec6a1c47d0045586aa59a2eed079a49e65f83fac0f9cee2f`。

中断在 Decode 可推进时受理。EX 已经决定跳转时优先执行跳转，中断或 MRET 对应的 Decode 指令不会进入 EX。保留双触发器同步、电平请求、入口 0x20、完整 MRET 译码和单层返回。CPU 增加的 14 FF 来自 11 位字地址、1 位中断状态和 2 位同步寄存器。

取指加法器使用 11 位字地址。中断进入或返回时，令 T 为目标字地址，两个输入同时送入 T 右移一位的值，最低位进位输入送入 T 的最低位。结果为 `2 × (T >> 1) + (T & 1) = T`。高位利用 JALR 选择器原来未使用的输入，去掉加法器输出端逐位选择 IRQ 目标的逻辑。偏移 LUT 同时处理分支优先级。当前流水中调试冲刷同时移除 EX 和 Decode，若新增只冲刷 Decode 的来源，需要重新检查中断受理条件。

## 综合与布线

GW1NSR-LV4CQN48PC6/I5，Gowin Education 1.9.11.03，布局和布线选项均为 2，27 MHz。CPU 取综合 XML 的 system_cpu 子树，整机资源取布线报告，Fmax 取单次布线静态时序。前两行来自[正式报告](fazy_v5.0.35.md)。

| 配置 | CPU LUT / ALU / FF | 整机 LUT / ALU / FF | CLS | Fmax MHz | Setup / Hold ns |
|---|---|---|---:|---:|---:|
| 默认核，IRQ 关闭 | 310 / 11 / 55 | 503 / 45 / 185 | 418 | 29.431 | 3.060 / 0.411 |
| 正式 IRQ，独立加法器 | 316 / 43 / 80 | 514 / 79 / 212 | 441 | 30.309 | 4.044 / 0.708 |
| 默认核直接开启 IRQ，905c9c6b | 341 / 11 / 69 | 538 / 45 / 201 | 447 | 28.190 | 1.564 / 0.567 |
| 默认核加入 IRQ，取指加法器复用 | 333 / 11 / 69 | 530 / 45 / 201 | 445 | 29.365 | 2.984 / 0.708 |

新方案使用 8 个 BSRAM、两个 MULTALU36X18，分别约束在 DSP_R19[3] 的 A、B 两半。布线网表包含 191 个 MUX2_LUT5 和 53 个 MUX2_LUT6。最差建立路径从 EX 指令寄存器经 DSP、停顿判定、取指选择和 PC 加法器到指令 RAM。相对 905c9c6b，顶层、CST、SDC、TCL、RF 初始化和跑分固件一致。

中间方案把 IRQ 受理信号串到加法器前，Fmax 只有 25.629 MHz。另两种组合分别得到 526 LUT、444 CLS、27.178 MHz 和 527 LUT、438 CLS、27.000 MHz，建立余量只有 0.244 和 0.001 ns。本轮选用时序余量更大的 530 LUT 方案。这些中间方案只用于筛选。

## 验证

Icarus 配合高云原语模型通过 24 组定向测试。覆盖 100 次 IRQ、处理期间复位、5,119 次 EX PC 对照和 18,496 次共享算术及地址检查。[返回地址测试](../../tests/fazy/irq_target_tb.v)直接驱动译码和仲裁输入，遍历全部 2,048 个字对齐返回地址，同时检查 EX 跳转优先级、停顿以及与 MRET 相差一位的 32 种指令。另跑取指停顿下 100 次 IRQ 和持续电平下 10 次 IRQ，均通过。中断输入仍须保持到接收，不保证捕获单拍脉冲。

Verilator 短测期间 IRQ 为低。CoreMark 用 345,058 拍，退休 250,881 条，RAW 停顿 62,563 拍。Dhrystone 100 次用 47,816 拍，退休 36,213 条，RAW 停顿 6,501 拍。结果文件与 905c9c6b 逐字节一致。CoreMark/MHz 为 2.898064，DMIPS/MHz 为 1.190296。按 27 MHz 折算为 78.25 CoreMark、32.14 DMIPS，按 29.365 MHz 折算为 85.10 CoreMark、34.95 DMIPS。无中断服务开销，未上板。

## 复现

在实验提交的独立工作树中执行，工具路径见[环境记录](../environment.md)。5.0.35 用于选择构建目录，未更新正式版本。

```powershell
$env:OSS_CAD_SUITE="$env:LOCALAPPDATA/oss-cad-suite"
$env:GOWIN_IDE='C:/Gowin/Gowin_V1.9.11.03_Education_x64/IDE'
$env:JAVA_TOOL_OPTIONS='-XX:ActiveProcessorCount=2'
./script/release_fazy/build.ps1 -Version 5.0.35 -InterruptEnable 1
python -B script/release_fazy/test_dsp.py --version 5.0.35 --dsp-output-reg 1 --interrupt-enable 1
python -B script/release_fazy/benchmark.py build/v5035_socdsp0_irq_soc
./script/release_v4844/generate.ps1 -Java "$env:JAVA_HOME/bin/java.exe" -Launcher "$env:SBT_HOME/bin/sbt-launch.jar" -OutputDirectory build/default-priority -SocDsp 0
$env:PATH="$env:OSS_CAD_SUITE/bin;$env:OSS_CAD_SUITE/lib;$env:PATH"
Push-Location build/v5035_socdsp0_irq_soc
foreach ($variant in 'FETCH_STALL','HELD') {
    iverilog.exe -g2012 -DSYNTHESIS -DFAZY_IRQ -DFAZY_5027 "-D$variant" -s irq_tb -o "$variant.vvp" MuraxJtag.v "$env:GOWIN_IDE/simlib/gw1n/prim_sim.v" ../../tests/fazy/v5025_irq_tb.v
    vvp.exe "$variant.vvp"
}
Pop-Location
```
