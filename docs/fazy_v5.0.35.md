# Fazy V5.0.35　复用取指、寄存器堆和 DSP 的选择逻辑

2026-12-28，`fazy` 在 [V5.0.34](fazy_v5.0.34.md)（`12520a3c`）基础上合入 [LUT 实验](fazy_v5034_lut.md)（`a6a77516`）。默认 CPU 减少 20 LUT，整机减少 23 LUT（4.37%），CPU 保持 55 FF 和 11 ALU。整机 Logic 从 571 降到 548。代价是 CLS 增加 12，Fmax 降低 1.388 MHz。

## 数据通路

- [寄存器堆](../src/fazy/scala/FazyRegFile.scala)先按停顿信号选指令，再将 rs1 地址用于常规读口和 JALR 基址。JALR 仍从第二口读基址，第一口读 x0。
- [取指](../src/fazy/scala/FazyFetch.scala)在 PC[12:3] 上复用 EX PC 和偏移 LUT 旁的专用 MUX。顺序取指、直接跳转、间接跳转分别选择当前 PC、EX PC、第二读口。保留 PC[2] 和 JALR 低位进位。
- [DSP](../src/fazy/scala/ExMulShift.scala)利用乘数 LUT 配套的 MUX2_LUT5 和 MUX2_LUT6 选择上半乘加器 C[48:39]。保留 DSP 输出寄存器和 MEM 写回时的高低字选择。

三处优化仅在共享加法器和显式 MUX2 同时启用时生效。取指、EX/MEM 和下降沿写回的时序关系不变。其余三种配置沿用原数据通路。

## 综合及布线

器件 GW1NSR-LV4CQN48PC6/I5，Gowin Education 1.9.11.03，27 MHz，各配置布局和布线选项均为 2。CPU 数据来自综合 XML 的 system_cpu 子树，整机来自布线报告，专用 MUX 来自布线网表。各配置均用 8 个 BSRAM、2 个 DSP Macro。内部写回配置把两个 MULTALU36X18 约束在 DSP_R19[3] 的 A/B 两半。Fmax 来自单次静态时序分析。

| 配置 | CPU LUT / ALU / FF | 整机 LUT / ALU / FF | MUX5 / MUX6 | CLS | Fmax MHz | 27 MHz Setup / Hold ns |
|---|---|---|---:|---:|---:|---:|
| V5.0.34 默认 | 330 / 11 / 55 | 526 / 45 / 185 | 154 / 33 | 406 | 30.819 | 4.590 / 0.411 |
| V5.0.35 默认 | 310 / 11 / 55 | 503 / 45 / 185 | 189 / 53 | 418 | 29.431 | 3.060 / 0.411 |
| V5.0.35 IRQ | 316 / 43 / 80 | 514 / 79 / 212 | 162 / 24 | 441 | 30.309 | 4.044 / 0.708 |
| V5.0.35 外部写回 | 398 / 43 / 97 | 601 / 79 / 227 | 58 / 0 | 432 | 29.970 | 3.671 / 0.558 |
| V5.0.35 关闭显式 MUX2 | 433 / 11 / 55 | 689 / 45 / 185 | 15 / 0 | 440 | 27.828 | 1.102 / 0.558 |

默认版最差建立路径从 CPU 的 FazyPipeline_saved_2_s0 到指令 RAM 的 ram_ram_0。默认 RTL 与实验提交逐字节一致。排除位流文件注释后，默认配置与实验版一致，IRQ、外部写回和关闭显式 MUX2 三组分别与 V5.0.34 同配置一致。逐项核对了 TCL、顶层、CST、SDC、RAM 初始化和两个跑分固件。完整数据见 [v5035.json](fazy_reports/v5035.json)。

## 仿真与性能

默认、IRQ、外部写回、关闭显式 MUX2 分别通过 21、19、15、21 项定向测试。默认版覆盖 20,480 次 RF 地址选择、5,119 次 EX PC 检查、3,584 次物理读口与停顿保持、18,496 次共享加法与地址检查、107,520 次 DSP 时钟与使能检查和 2,048 次乘法边界与停顿检查。另通过 JTAG 同步 ACK、地址边界及 32,768 次地址递增检查。

四组 Verilator 短测的 results.json 均与 V5.0.34 对应配置逐字节相同。CoreMark 用 345,058 拍，退休 250,881 条，RAW 停顿 62,563 次。Dhrystone 100 次用 47,816 拍，退休 36,213 条，RAW 停顿 6,501 次。IRQ 跑分期间中断拉低。

CoreMark/MHz 为 2.898064，DMIPS/MHz 为 1.190296。27 MHz 下折算为 78.25 CoreMark、32.14 DMIPS。下表按布线 Fmax 折算。未做实板验证，短测不满足 CoreMark 正式计分的 10 秒要求。

| 配置 | Fmax MHz | CoreMark | DMIPS |
|---|---:|---:|---:|
| 默认 | 29.431 | 85.29 | 35.03 |
| IRQ | 30.309 | 87.84 | 36.08 |
| 外部写回 | 29.970 | 86.85 | 35.67 |
| 关闭显式 MUX2 | 27.828 | 80.65 | 33.12 |

## 构建与验证

在检出 `fazy-v5.0.35` 的新工作树执行。工具链见 [environment.md](environment.md)。版本参数用于选择输出目录，已有 impl 的工程不会被覆盖。

```powershell
$env:OSS_CAD_SUITE="$env:LOCALAPPDATA/oss-cad-suite"
$env:GOWIN_IDE='C:/Gowin/Gowin_V1.9.11.03_Education_x64/IDE'
$env:JAVA_TOOL_OPTIONS='-XX:ActiveProcessorCount=2'
foreach ($cfg in @(
    @(1,0,1,'v5035_socdsp0_soc'),
    @(1,1,1,'v5035_socdsp0_irq_soc'),
    @(0,0,1,'v5035_ext_socdsp0_soc'),
    @(1,0,0,'v5035_socdsp0_nomux2_soc')
)) {
    $mode,$irq,$mux,$name=$cfg
    ./script/release_fazy/build.ps1 -Version 5.0.35 -DspOutputReg $mode -InterruptEnable $irq -ExplicitMux2 $mux
    python -B script/release_fazy/test_dsp.py --version 5.0.35 --dsp-output-reg $mode --interrupt-enable $irq --explicit-mux2 $mux
    if ($LASTEXITCODE) { throw "Directed tests failed $name" }
    python -B script/release_fazy/benchmark.py "build/$name"
    if ($LASTEXITCODE) { throw "Benchmarks failed $name" }
}
python -B tests/jtag/test_sync_ack.py build/v5035_socdsp0_soc
$env:PATH="$env:OSS_CAD_SUITE/bin;$env:OSS_CAD_SUITE/lib;$env:PATH"
iverilog.exe -g2012 -s loader_increment_tb -o build/v5035_inc.vvp src/board/tangnano4k/rtl/jtag_user1_word_loader_ram.v tests/jtag/v5030_loader_increment_tb.v
vvp.exe build/v5035_inc.vvp
```
