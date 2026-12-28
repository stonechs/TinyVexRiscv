# Fazy V5.0.33 实验四　压缩 CPU 寄存器

2026-12-28，在 `D:/2026work/Vex/experiments/fazy-v5033-alu4` 独立工作树进行。起点为[实验三 C](fazy_v5033_alu3.md)的 `packed` 配置，提交 `e2ecc88429d8fc3c9849bc982df1de2e6fa24db9`。正式对照为 `fazy-v5.0.33`（`fb7c1732`）。目标是减少 CPU 逻辑 FF，同时保留 EX/MEM 的执行节拍、硬件乘法和 32 位计时器。

## 结论

- 优先节省 FF 和 CLS 时选 `c5pc`。相对实验三 C，CPU 从 81 降到 66 FF，整机从 211 降到 196 FF，CLS 从 410 降到 405。代价是 CPU 多 13 LUT，整机多 16 LUT。布线 Fmax 提高 1.399 MHz，综合及布线结果只代表本次构建。
- 优先限制 LUT 增量时，`c5` 的 CPU 只增加 1 LUT，整机增加 6 LUT，省 5 FF 和 3 CLS。若严格要求整机 LUT 和 Logic 都不增加，本轮没有更好的替代方案。
- `c15pcrd` 把 CPU 压到 55 FF，代价为整机多 42 LUT 和 10 CLS。相对正式版，`c5pc` 的整机 FF 相同，少 34 ALU 和 14 CLS，多 46 LUT 和 12 Logic。不能仅凭 FF 或 CLS 下降判定所有面积指标都更好。

## 寄存器去向

| PNR 网表中 system_cpu 下的 FF | 三 C | c5pc | c15pcrd |
|---|---:|---:|---:|
| EX 压缩指令 | 29 | 29 | 29 |
| Fetch PC | 11 | 11 | 11 |
| EX PC | 11 | 1 | 1 |
| DSP 低位在逻辑区的暂存 | 15 | 10 | 0 |
| MEM 的 rd、funct3 | 8 | 8 | 8 |
| MEM 独立写使能 | 1 | 1 | 0 |
| 取指启动、递增、EX/MEM 有效、Load 等待、高低字选择 | 6 | 6 | 6 |
| 合计 | 81 | 66 | 55 |

### 复用上半 DSP 的 CREG

[ExMulShift.scala](../src/fazy/scala/ExMulShift.scala) 保留了下半宏可直接用于 EX 的组合结果。令 T 表示下半 MAC 输出，U 表示上半 MAC 输出。乘法采用二倍缩放，原有 64 位结果由 U[48:0] 和单独打一拍的 T[15:1] 拼成。上半宏的乘积流水寄存器和 CREG 本来就受同一 advance 控制。

- `c5` 把 T[5:1] 放在 C[53:49]，T[15:6] 留在逻辑 FF。取低字的 MUL 把两个操作数都当成无符号整数，二倍乘积右移 16 位后严格小于 2^49。逻辑左移也满足这个界限。普通 ALU 和零位算术右移的上半乘积为零。取高字时只使用 U[48:17]，负乘积对更高位的影响可以忽略。
- `c15` 取低字时只需要 U[16:0]，因此把上半乘数截为零扩展的 22 位，乘以无符号 16 位高半字后小于 2^38。加上下半乘积传来的进位仍小于 2^39。上半乘积为零时，C 中截断的负数也不会向暂存区进位。这样 C[53:39] 可以存放全部 15 位。取高字时恢复全宽乘数和 C[48:39]，保留符号。额外的门控和选择逻辑使 LUT 成本明显升高。

### EX PC 和 x0

[FazyPipeline.scala](../src/fazy/scala/FazyPipeline.scala) 的 `pc` 只保存 EX 的 PC[2]。本配置使用 13 位字对齐 PC、单项同步取指缓冲、无预测和无中断。EX 有效时，Decode 的地址与 EX 相同或领先一个字。若保存的位为 1 且当前地址的位 [i-1:2] 全为 0，恢复第 i 位时需要取反。EX 停顿时保留保存位，回绕按 13 位模运算处理。

[FazyFetch.scala](../src/fazy/scala/FazyFetch.scala) 中 JALR 跳转使用 RS2 口提供的基址，同一条指令的链接地址还需要原 EX PC。只把恢复逻辑折进跳转选择器仍需给写回通路重建 PC，故保留两条通路共用的恢复值。

`rd` 用目的地址 x0 表示不写回。MEM 仍保存 5 位标签和 3 位访问格式，Load 等待独立保留，所以读到 x0 的 Load 仍然等总线响应。`c5pcrd` 和 `c15pcrd` 直接用操作码控制标签清零，因为写 x0 时标签本身就是 0。布线网表显示标签使用 5 个 DFFRE。RF 本体和两个读口未改动。

## 综合、布线和时序

器件 GW1NSR-LV4CQN48PC6/I5，Gowin Education 1.9.11.03，布局和布线选项均为 2。DspOutputReg=1，SocDsp=0，IRQ=0，BoundsCheck=0，TimerBits=32，ExplicitMux2=1。核对了顶层、CST、SDC、初始化文件、两个跑分固件和构建 Tcl。CPU 资源取自综合 XML 中的 system_cpu，逻辑 FF 另用布线网表逐个复核。整机资源取自布线报告，Logic 是 LUT 和 ALU 之和。

| 配置 | CPU LUT / ALU / FF | 整机 LUT / ALU / FF | Logic | CLS | Fmax MHz | 27 MHz Setup / Hold ns |
|---|---:|---:|---:|---:|---:|---:|
| 正式 V5.0.33 | 280 / 43 / 66 | 477 / 79 / 196 | 556 | 419 | 30.407 | 4.150 / 0.411 |
| 三 C | 310 / 11 / 81 | 507 / 45 / 211 | 552 | 410 | 29.324 | 2.936 / 0.567 |
| rd | 307 / 11 / 80 | 509 / 45 / 210 | 554 | 414 | 30.350 | 4.088 / 0.408 |
| c5 | 311 / 11 / 76 | 513 / 45 / 206 | 558 | 407 | 29.818 | 3.500 / 0.709 |
| c15 | 335 / 11 / 66 | 531 / 45 / 196 | 576 | 410 | 29.406 | 3.031 / 0.558 |
| pc | 323 / 11 / 71 | 523 / 45 / 201 | 568 | 410 | 30.283 | 4.015 / 0.411 |
| c5rd | 311 / 11 / 75 | 513 / 45 / 205 | 558 | 413 | 30.420 | 4.165 / 0.558 |
| **c5pc** | **323 / 11 / 66** | **523 / 45 / 196** | **568** | **405** | **30.723** | **4.488 / 0.709** |
| c5pcrd | 320 / 11 / 65 | 523 / 45 / 195 | 568 | 411 | 29.258 | 2.858 / 0.565 |
| c15pcrd | 349 / 11 / 55 | 549 / 45 / 185 | 594 | 420 | 30.157 | 3.878 / 0.411 |

所有构建均使用 8 个 BSRAM 和两个 MULTALU36X18，约束在 DSP_R19[3] 的 A/B 两半，合计一个 DSP Block。实验三 C 和本轮各配置均使用 154 个 MUX2_LUT5 和 33 个 MUX2_LUT6，正式版为 162 和 24。FF 可和组合逻辑共用 CLS，减少 FF 数量未必能释放对应数量的 CLS。`c5pc` 的最差 setup 路径由 CPU 的 FazyPipeline_saved_1_s0 到 system_instructionRam/ram_ram_3，数据到达时间 32.749 ns，要求时间 37.238 ns。

## 验证与复现

在本工作树用 PowerShell 执行以下命令。每次构建需要尚未生成 impl 的独立目录，输出在 `build/v5033_socdsp0_dspadd_packed_<配置>_soc`。

```powershell
$env:OSS_CAD_SUITE="$env:LOCALAPPDATA/oss-cad-suite"
$env:GOWIN_IDE='C:/Gowin/Gowin_V1.9.11.03_Education_x64/IDE'
$env:JAVA_TOOL_OPTIONS='-XX:ActiveProcessorCount=2'
$env:FAZY_DSP_ADD='1'
$env:FAZY_MAC_ENCODE='packed'
foreach ($n in 'rd','c5','c15','pc','c5rd','c5pc','c5pcrd','c15pcrd') {
    $env:FAZY_FF=$n
    ./script/release_fazy/build.ps1 -Version 5.0.33
    $d="build/v5033_socdsp0_dspadd_packed_${n}_soc"
    python -B script/release_fazy/test_dsp.py --version 5.0.33 --rtl "$d/MuraxJtag.v"
    if ($LASTEXITCODE) { throw "Regression failed $n" }
    python -B script/release_fazy/benchmark.py $d
    if ($LASTEXITCODE) { throw "Benchmark failed $n" }
}
```

- Icarus Verilog 加 Gowin 原语库验证每组 20 个原有测试，包括 107,520 次 DSP 时钟及 CE 检查、2,048 次乘法边界与停顿、18,496 次共享加法器检查、8,192 次写使能及 31 组物理 x0 写保护检查。四个 pc 配置另跑 [ff_pc_tb](../tests/fazy/ff_pc_tb.v)。它通过真实指令和数据接口产生随机等待，并始终以原 EX PC 寄存器行为作为对照。每组检查 5,119 次有效 EX，覆盖 330 次停顿、156 次跳转、2 次地址回绕和 78 次 Load。
- [跑分测试平台](../tests/fazy/benchmark_ram_tb.v) 原先用 MEM 操作码细分 RAW 停顿。rd 配置裁掉无用的 MEM 操作码后，首次统计把 DSP 相关停顿误报成 0。测试平台现在按 MEM 推进使能从 EX 采样完整指令，未增加 FPGA 寄存器。原始日志保留在 `build/rd-bench-preprobe.log`。
- Verilator 使用相同的 CoreMark 和 Dhrystone 100 固件，八组结果与正式版的计数一致。按 27 MHz 换算为 78.25 CoreMark 和 32.14 DMIPS。按 c5pc 的单次布线 Fmax 推算为 89.04 CoreMark 和 36.57 DMIPS。未烧板，未验证非默认中断、变长指令或其他取指接口。

| 软件 | 周期 | 退休指令 | RAW 停顿 | 其中乘法及移位相关 | 每 MHz |
|---|---:|---:|---:|---:|---:|
| CoreMark | 345058 | 250881 | 62563 | 8181 | 2.898064 |
| Dhrystone 100 | 47816 | 36213 | 6501 | 200 | 1.190296 |

最终源码重新生成全部八组 RTL。六组与首次构建逐字节一致，`rd` 和 `c5` 仅调整了 low 信号声明与连续赋值的顺序。两组均在 `build/repro` 中再次综合和布线，资源和时序均一致。逐行对比位流，唯一差异为创建时间注释。

## 归档

本地归档标签 `exp/fazy-v5033-alu4` 指向本记录对应提交，可用 `git rev-parse 'exp/fazy-v5033-alu4^{}'` 查询。保留实验工作树、生成 RTL、回归日志、bench/results.json、布线报告和位流。正式分支未改动。

推荐配置的位流位于 `build/v5033_socdsp0_dspadd_packed_c5pc_soc/impl/pnr/MuraxV4.fs`，本次生成文件的 SHA-256 为 `50ff129edfcd88e7337acd769c5903de193468f0d09897b9b383773eeca415b6`，含时间戳。
