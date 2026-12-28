# Fazy V5.0.33 实验五　保持 CPU 55 FF 的 LUT 优化

2026-12-28，在 `D:/2026work/Vex/experiments/fazy-v5033-alu5` 独立工作树进行。起点为[实验四](fazy_v5033_alu4.md)的 `c15pcrd`，提交 `49095e2919ebaf44b0231db0af4cdfece2e4ee08`。要验证的问题是，能否在 CPU 恰好使用 55 个逻辑 FF、执行周期不增加的条件下，利用现有 ALU 和移位逻辑减少 LUT。

## 选型

优先压缩 CPU 选 `lane`。CPU 减少 22 LUT（6.30%），整机减少 20 LUT，Fmax 降低 0.424 MHz，仍满足 27 MHz 约束。优先整机 LUT 选 `ctrl`，CPU 减少 19 LUT，整机减少 23 LUT，单次布线 Fmax 提高 0.662 MHz。若按 CLS 选，`fold` 占用最低。

| 配置 | CPU LUT / ALU / FF | 整机 LUT / ALU / FF | Logic | CLS | Fmax MHz | 27 MHz Setup / Hold ns |
|---|---:|---:|---:|---:|---:|---:|
| 四 c15pcrd | 349 / 11 / 55 | 549 / 45 / 185 | 594 | 420 | 30.157 | 3.878 / 0.411 |
| gate | 341 / 11 / 55 | 543 / 45 / 185 | 588 | 408 | 30.174 | 3.896 / 0.558 |
| fold | 331 / 11 / 55 | 533 / 45 / 185 | 578 | 404 | 29.978 | 3.680 / 0.408 |
| lane | **327** / 11 / 55 | 529 / 45 / 185 | 574 | 409 | 29.733 | 3.405 / 0.710 |
| ctrl | 330 / 11 / 55 | **526** / 45 / 185 | 571 | 406 | 30.819 | 4.590 / 0.411 |

器件 GW1NSR-LV4CQN48PC6/I5，Gowin Education 1.9.11.03，布局和布线均为选项 2。核对顶层、CST、SDC、构建 Tcl、初始化文件、两套跑分固件。CPU 数据来自综合 XML 的 system_cpu，另在布线网表统计 CPU 下的 DFF 系列实例。整机数据来自布线报告，Logic 为 LUT 和 ALU 之和。综合与布线的层次、映射不同，CPU 和整机的 LUT 差值可能不同。

保持 PC 宽 13、32 位计时器、IRQ=0、BoundsCheck=0、SocDsp=0、DspOutputReg=1、ExplicitMux2=1。各配置使用 8 个 BSRAM、154 个 MUX2_LUT5、33 个 MUX2_LUT6，以及 DSP_R19[3] 的 A/B 两半共两个 MULTALU36X18。上半宏继续使用 CREG，低 15 位无外部 FF。没有增加寄存器、修改握手或增加流水状态。

## 每一步如何节省 LUT

1. **gate**。原网表上半宏 B[32:22] 和重复的符号扩展共用 12 个独立屏蔽 LUT。乘法和移位时，SRC2 算术输入清零，逻辑结果也不参与普通写回。让[现有逻辑 LUT](../src/fazy/scala/FazyDatapath.scala)在 MUL、SLL 上计算 A AND 0，在高位乘法和右移上计算 A OR 0。[DSP](../src/fazy/scala/ExMulShift.scala) 取逻辑结果 [31:21] 作上半乘数的对应位。符号扩展仍由原信号驱动。算术右移零位时上半因子为 0。普通 ALU 写回上半因子同样为 0，Store 只取下半宏给出的 EX 地址。独立屏蔽 LUT 消失，考虑控制和映射变化后 CPU 净省 8 LUT。上半宏 C[48:39] 在暂存与符号扩展间仍需 10 个选择 LUT。
2. **fold**。复用已有的 5 位移位量选择器。OP、分支和 Store 都选择 RS2，I 类指令选择立即数低位。Store 的算术输入另选 S 型立即数，乘移和 LUI 仍屏蔽算术输入。B/J/JALR 跳转偏移仍由取指逻辑产生。相对 gate 再省 10 个 CPU LUT。
3. **lane**。移位因子按 4 列和 8 组生成。第 i 列和第 i+4 列在移位时相同。Store 低 4 位已由移位量选择器提供，故只保留同时输出 Store 数据 [7:4] 的四个列 LUT，供两组复用。相对 fold 再省 4 LUT。最初在同一 Bits 向量中用高四位驱动低四位触发 SpinalHDL 组合环检查，日志保留在 `build/lane-elaboration.log`。改成四个独立列输出后通过。
4. **ctrl**。在 lane 上改写乘移屏蔽条件，右移索引通过翻转最低置位以上的位实现模 32 取负。[取指加法器](../src/fazy/scala/FazyFetch.scala)的偏移位 3 和 4 把重定向有效条件与 B/J/JALR 立即数选择合到 LUT4。相对 lane，CPU 多 3 LUT，整机少 3 LUT。

`lane` 最差 setup 路径从 FazyPipeline_saved_2_s0 到 system_instructionRam/ram_ram_1，`ctrl` 从 RegFilePlugin_regFile_RegFilePlugin_regFile_0_0_s0 到 system_instructionRam/ram_ram_2。均以 sys_clk 27 MHz 检查时序。Fmax 仅代表本次布线。

## 功能与周期

Icarus Verilog 配合 Gowin 原语库。各组均运行 21 个定向测试。两个直接驱动 ExMulShift 的测试按新的 logicData 接口提供高位屏蔽值，期望乘积仍从完整输入计算。为独立验证上游控制，[ex_writeback_tb](../tests/area_datapath/ex_writeback_tb.v) 在 CPU 层只驱动指令、源寄存器和停顿，补测 MULHSU、MULHU、三种立即数移位及 OR、AND。移位立即数特意与第二读口的低五位不同。每组 EX/MEM 检查由 2,560 增至 4,352 次。另有 DSP 时钟与 CE 107,520 次、乘法边界与保持 2,048 次、分支偏移 24,576 次、移位因子与存储 3,840 次、PC 保持及回绕 5,119 次。

Verilator 仿真使用相同的 RAM 加载接口和固件。各组 bench/results.json 与实验四 c15pcrd 逐字节相同。未改时钟边沿、流水推进条件、Load 等待及 RAW 比较逻辑。

| 固件 | 周期 | 退休指令 | RAW 停顿 | 乘移相关 RAW | 每 MHz |
|---|---:|---:|---:|---:|---:|
| CoreMark | 345058 | 250881 | 62563 | 8181 | 2.898064 |
| Dhrystone 100 | 47816 | 36213 | 6501 | 200 | 1.190296 |

| 换算条件 | CoreMark | DMIPS |
|---|---:|---:|
| 27 MHz，全部配置 | 78.25 | 32.14 |
| 四 c15pcrd，30.157 MHz | 87.40 | 35.90 |
| gate，30.174 MHz | 87.45 | 35.92 |
| fold，29.978 MHz | 86.88 | 35.68 |
| lane，29.733 MHz | 86.17 | 35.39 |
| ctrl，30.819 MHz | 89.32 | 36.68 |

以上分数按仿真周期和对应频率换算。未上板，未验证 IRQ 或其他配置。

## 复现

在本实验树用 PowerShell 执行。原始配置需要清空 FAZY_LUT。构建脚本保护已有 impl 目录，请在新的独立工作树中重建。各组输出相互隔离。

```powershell
$env:OSS_CAD_SUITE="$env:LOCALAPPDATA/oss-cad-suite"
$env:GOWIN_IDE='C:/Gowin/Gowin_V1.9.11.03_Education_x64/IDE'
$env:JAVA_TOOL_OPTIONS='-XX:ActiveProcessorCount=2'
$env:FAZY_DSP_ADD='1'
$env:FAZY_MAC_ENCODE='packed'
$env:FAZY_FF='c15pcrd'
foreach ($n in 'gate','fold','lane','ctrl') {
    $env:FAZY_LUT=$n
    ./script/release_fazy/build.ps1 -Version 5.0.33
    $d="build/v5033_socdsp0_dspadd_packed_c15pcrd_${n}_soc"
    python -B script/release_fazy/test_dsp.py --version 5.0.33 --rtl "$d/MuraxJtag.v"
    if ($LASTEXITCODE) { throw "Regression failed $n" }
    python -B script/release_fazy/benchmark.py $d
    if ($LASTEXITCODE) { throw "Benchmark failed $n" }
}
```

最终 Scala 源码重新生成的四套 MuraxJtag.v 均与综合、布线和仿真使用的文件逐字节一致。关闭 FAZY_LUT 后生成的 MuraxJtag.v 也与实验四 c15pcrd 逐字节一致。核对记录见 `build/verify-check.log`。

## 归档

本地标签 `exp/fazy-v5033-alu5` 对应本记录及实验源码，使用 `git rev-parse 'exp/fazy-v5033-alu5^{}'` 查询提交号。工作树保留 build 下各组 RTL、测试日志、跑分结果、综合布线报告及位流。未改正式分支。

| 配置 | 本次 impl/pnr/MuraxV4.fs 文件 SHA-256，含生成时间 |
|---|---|
| lane | `b28befbe3d7c039df343a8ea985e93e23704f200ca36f4bc46962c7232f8b3a5` |
| ctrl | `738f610f1f946e541a5697d37567ef9caef8458027e208ec667ed4d77a9eb6c5` |
