# Fazy V5.0.34　DSP 复用与 55 FF 默认内核

2026-12-28，正式分支 `fazy` 在 [V5.0.33](fazy_v5.0.33.md)（`fb7c1732`）上合入实验五 `70b60a77` 的 `ctrl` 方案。开发记录保存在本地标签 `exp/fazy-v5033-alu5`。本版不需要设置 FAZY 实验环境变量。原分支和实验分支的对照基线不同，下面分别给出差值。

- 相比正式 V5.0.33，CPU 减少 32 ALU、11 FF，增加 50 LUT。整机减少 34 ALU、11 FF 和 13 CLS，增加 49 LUT。整机 Logic 从 556 增至 571，Fmax 提高 0.412 MHz。
- 相比实验四 `c15pcrd`，CPU 从 349 降为 330 LUT，保持 11 ALU 和 55 FF。整机减少 23 LUT 和 14 CLS，Fmax 提高 0.662 MHz。

## 数据通路

[默认内核](../../src/fazy/scala/GenerateFazy.scala)在 13 位 PC、关闭中断和对齐调试、内部 DSP 写回时使用共享加法器。IRQ 版和外部写回保留原 EX PC 与独立加法器。保留原有 32 位计时器、同步 RF、EX/MEM 重叠、RAW 互锁、RAM 和 JTAG 装载逻辑。

- [两个 MULTALU36X18](../../src/fazy/scala/ExMulShift.scala) 共用一个 DSP Block。下半宏在 EX 提供加减、比较所需的进位和访存地址。上半宏 CREG 在有效推进时接收低 15 位，在 MEM 停顿时与乘积同步保持。
- [ALU 与移位逻辑](../../src/fazy/scala/FazyDatapath.scala) 在乘移时复用原有逻辑 LUT 屏蔽乘数高位，移位量选择器同时提供算术低位和 Store 数据。移位因子复用四列译码，右移索引按模 32 取负。[跳转逻辑](../../src/fazy/scala/FazyFetch.scala) 合并部分偏移选择和重定向使能。
- [流水线](../../src/fazy/scala/FazyPipeline.scala) 根据同步取指地址和保存的 PC[2] 重建 EX PC。x0 目的地址表示禁止写回，Load 等待独立保留。默认 CPU 的 55 个逻辑 FF 包括压缩指令 29、取指 PC 11、EX PC 1、MEM 目的地址与访问格式 8、其余控制 6。

## 综合及布线

器件 GW1NSR-LV4CQN48PC6/I5，Gowin Education 1.9.11.03。CPU 资源取综合 XML 的 system_cpu 子树，整机资源取布线报告。MUX2 和 CPU FF 另用布线网表核对。各配置均占用 8 个 BSRAM、2 个 DSP Macro。内部写回约束到 DSP_R19[3] 的 A/B 两半。默认版的最差建立路径从 CPU 寄存器堆到指令 RAM。频率来自单次布线的静态时序分析。

| 配置 | CPU LUT / ALU / FF | 整机 LUT / ALU / FF | MUX5 / MUX6 | CLS | Fmax MHz | 27 MHz Setup / Hold ns |
|---|---:|---:|---:|---:|---:|---:|
| V5.0.33 默认 | 280 / 43 / 66 | 477 / 79 / 196 | 162 / 24 | 419 | 30.407 | 4.150 / 0.411 |
| V5.0.34 默认 | 330 / 11 / 55 | 526 / 45 / 185 | 154 / 33 | 406 | 30.819 | 4.590 / 0.411 |
| V5.0.34 IRQ | 316 / 43 / 80 | 514 / 79 / 212 | 162 / 24 | 441 | 30.309 | 4.044 / 0.708 |
| V5.0.34 外部写回 | 398 / 43 / 97 | 601 / 79 / 227 | 58 / 0 | 432 | 29.970 | 3.671 / 0.558 |
| V5.0.34 关闭显式 MUX2 | 433 / 11 / 55 | 689 / 45 / 185 | 15 / 0 | 440 | 27.828 | 1.102 / 0.558 |

四组均使用布局选项 2 和布线选项 2。关闭显式 MUX2 时，综合器仍推断出 15 个 MUX2_LUT5。这组配置把 Load 符号位选择与低字节写回并行计算，缩短数据 RAM 到 RF 的半周期路径，见[时序复核](../known_failures.md)。四组均保持 27 MHz 要求，未对该路径添加时序例外。

默认版与实验五 ctrl 生成的 RTL 只在两条 32 位计时器赋值的全宽切片写法上有差异。排除注释后，默认位流配置与实验五 ctrl 一致，IRQ、外部写回分别与 V5.0.33 同配置一致。调整非显式 MUX2 的 Load 路径后，重新生成其他三组 RTL，核对与实际运行验证的输入逐字节一致。完整数据见 [v5034.json](v5034.json)。

## 仿真与性能

Icarus Verilog 使用高云原语仿真库。默认、IRQ、外部写回、关闭显式 MUX2 分别通过 21、19、15、21 项定向测试。共享加法器两版各检查 5,119 次 EX PC、3,584 次物理 RF 与停顿保持、18,496 次共享加法及地址运算。内部写回三版各检查 107,520 次 DSP 时钟和使能、2,048 次乘法边界和停顿。中断专测覆盖 100 次请求。JTAG 仿真通过同步 ACK 及 32,768 次地址递增检查。

MEM 只保留目的标签和访存格式时，跑分测试平台在 MEM 推进时独立采样 EX 指令，继续区分乘移相关的 RAW 停顿。该采样只用于仿真。四组 Verilator 短测的 results.json 均与 V5.0.33 对应配置逐字节相同。CoreMark 用 345,058 拍，退休 250,881 条，RAW 停顿 62,563 次。Dhrystone 100 次用 47,816 拍，退休 36,213 条，RAW 停顿 6,501 次。IRQ 跑分时中断拉低。

CoreMark/MHz 为 2.898064，DMIPS/MHz 为 1.190296。27 MHz 下折算为 78.25 CoreMark、32.14 DMIPS。Fmax 下的折算值如下。未做实板验证，短测不满足 CoreMark 正式计分的 10 秒要求。

| 配置 | Fmax MHz | CoreMark | DMIPS |
|---|---:|---:|---:|
| 默认 | 30.819 | 89.32 | 36.68 |
| IRQ | 30.309 | 87.84 | 36.08 |
| 外部写回 | 29.970 | 86.85 | 35.67 |
| 关闭显式 MUX2 | 27.828 | 80.65 | 33.12 |

## 构建与验证

在检出 `fazy-v5.0.34` 的新工作树执行。工具链见 [environment.md](../environment.md)。版本参数用于选择输出目录，已有 impl 的工程不会被覆盖。

```powershell
$env:OSS_CAD_SUITE="$env:LOCALAPPDATA/oss-cad-suite"
$env:GOWIN_IDE='C:/Gowin/Gowin_V1.9.11.03_Education_x64/IDE'
$env:JAVA_TOOL_OPTIONS='-XX:ActiveProcessorCount=2'
foreach ($cfg in @(
    @(1,0,1,'v5034_socdsp0_soc'),
    @(1,1,1,'v5034_socdsp0_irq_soc'),
    @(0,0,1,'v5034_ext_socdsp0_soc'),
    @(1,0,0,'v5034_socdsp0_nomux2_soc')
)) {
    $mode,$irq,$mux,$name=$cfg
    ./script/release_fazy/build.ps1 -Version 5.0.34 -DspOutputReg $mode -InterruptEnable $irq -ExplicitMux2 $mux
    python -B script/release_fazy/test_dsp.py --version 5.0.34 --dsp-output-reg $mode --interrupt-enable $irq --explicit-mux2 $mux
    if ($LASTEXITCODE) { throw "Directed tests failed $name" }
    python -B script/release_fazy/benchmark.py "build/$name"
    if ($LASTEXITCODE) { throw "Benchmarks failed $name" }
}
python -B tests/jtag/test_sync_ack.py build/v5034_socdsp0_soc
$env:PATH="$env:OSS_CAD_SUITE/bin;$env:OSS_CAD_SUITE/lib;$env:PATH"
iverilog.exe -g2012 -s loader_increment_tb -o build/v5034_inc.vvp src/board/tangnano4k/rtl/jtag_user1_word_loader_ram.v tests/jtag/v5030_loader_increment_tb.v
vvp.exe build/v5034_inc.vvp
```
