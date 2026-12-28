# Fazy V5.0.33 分段计时器与 DSP 加减复用实验

## 目标与基线

2026-12-27，独立工作树 `D:/2026work/Vex/experiments/fazy-v5033-alu2`，基线 `fazy-v5.0.33`（`fb7c1732f101eddc3532cecab827266f001d1084`）。目标是在一个 DSP Block、32 位计时和现有流水周期下减少整机逻辑。两项改动分别构建，未叠加。以下数据对应默认无 IRQ 版，SocDsp=0、TimerBits=32、BoundsCheck=0、DspOutputReg=1、ExplicitMux2=1。

## 实现

### 计时器低 16 位进位链和高四组 4 位计数

[计时器](../src/fazy/scala/MuraxCompactTimer.scala)的低 16 位保留 Gowin ALU_MODE=6。高 16 位拆成四组，各组并行计算本组加一后的四个新位。每组只在低 16 位产生进位且其下各组都为 15 时更新，启动清零仍优先于进位。没有新增寄存器，APB 读数与原版同拍，27 MHz 下仍约 159.073 秒回绕。

计时器综合子树从 4 LUT、32 ALU、33 FF 变为 27 LUT、16 ALU、33 FF。高位加一和分组使能一共多用 23 LUT。整机布线后少 15 ALU，多 22 LUT，Logic 多 7，CLS 多 5。最紧建立路径从下半乘法宏经过上半宏到 RF 的下降沿写口，半周期余量 1.060 ns。计时器自身不在这条最紧路径上。

### DSP 低半宏兼做 EX 加减，使用上半宏的 CREG

[操作数生成](../src/fazy/scala/FazyDatapath.scala)删除 EX 的 32 位加减链。[双宏乘移单元](../src/fazy/scala/ExMulShift.scala)将下半宏的 OUT_REG 关闭，取组合输出直接供 EX 访存与比较。PC 顺序取指和分支目标仍共用另外 11 个 ALU。

设 s 为减法标志，b' 为加法时的 b 或减法时逐位取反的 b。普通加减时下半宏乘数为 1，两个输入的最低位都放 s。

```text
T = (2a + s) × 1 + (2b' + s)
T[32:1] = (a + b' + s) mod 2^32
T[33] = carry
```

乘移时 C 清零，乘数恢复为实际低 16 位，两个部分积都按两倍权值计算。上半宏的 PIPE_REG 和 CREG 在同一边沿分别捕获高半乘积与 T 算术右移 16 位的结果。MEM 取上半宏输出的 [48:0] 和下半宏 T[15:1] 拼成 64 位。两个带入位相加后 T[0] 恒为零，保留 15 个外部 FF 即可。SLT/SLTU 用比较结果替换送到 CREG 的对应进位位。MEM 停顿时三处都受同一使能控制。

布线网表中，32 个 `execute_FazyMul_unit_addend_*` LUT 用于操作数取反和清零，16 个 `lower_A_*` LUT 在 Store 与算术操作时选择常数 1。Store 的 factor 仍携带写数据。仅这两处就用 48 LUT，计入其余逻辑重映射后整机净增 52 LUT。CPU 的 32 位加减链确实消失，整机按布线口径少 34 ALU，Logic 多 18，CLS 多 29。

最紧建立路径从 FazyPipeline_saved 出发，经乘数选择、lower/A[1]、lower/DOUT[33]、分支判断和 PC 选择到指令 RAM，余量 1.428 ns。该路径的布线延迟为 24.522 ns。与原版相比，比较结果现在需要等 DSP 的组合输出。

## 测量

Gowin Education 1.9.11.03，GW1NSR-LV4CQN48PC6/I5。三套 CST、SDC、顶层、构建 Tcl 与初始化文件一致。布局和布线选项均为 2。CPU 取综合 XML，整机取布局布线报告。三套都使用 8 BSRAM、2 个 MULTALU36X18，约束于 DSP_R19[3] A/B。三套布线网表均含 162 个 MUX2_LUT5 和 24 个 MUX2_LUT6。

| 配置 | CPU LUT / ALU / FF | 整机 LUT / ALU / FF | Logic | CLS | Fmax MHz | 27 MHz Setup / Hold ns |
|---|---:|---:|---:|---:|---:|---:|
| [默认](fazy_reports/v5033.json) | 280 / 43 / 66 | 477 / 79 / 196 | 556 | 419 | 30.407 | 4.150 / 0.411 |
| 分段计时器 | 281 / 43 / 66 | 499 / 64 / 196 | 563 | 424 | 28.638 | 1.060 / 0.408 |
| DSP 加减复用 | 334 / 11 / 81 | 529 / 45 / 211 | 574 | 448 | 28.082 | 1.428 / 0.411 |

综合及仿真网表的 ALU 原语数分别为 75、59、43。整机布线资源报告分别为 79、64、45，差额不能直接按 RTL 位数分配。分段版生成的 CPU 模块与默认版一致，综合子树多计 1 LUT。DSP 版普通计时器只把整字赋值展开成 [31:0] 赋值，计时器资源与默认版一致。

## 验证

两套工程分别通过 18 项 Icarus 定向回归，退出码均为 0。每套覆盖 107520 次 DSP 时钟与使能检查、2048 次乘法边界与停顿检查、14336 次分支与 ALU 译码检查、65549 次计时器检查和 32 次计时器回绕及重启检查。

[计时器专项](../tests/fazy/timer_split_tb.v)遍历每种 16 位高半字，在低半字为 0xFFFE 时注入初值，检查进位前、进位当拍和随后一拍，共通过 196608 次检查。[DSP 加减专项](../tests/fazy/shared_add_tb.v)覆盖组合加减、捕获结果、停顿期间的 EX 和 MEM 数据、有符号及无符号关系分支、正负偏移加载和存储地址，共通过 18496 次检查。

两套 Verilator 仿真的 results.json 均与基线逐字节一致。CoreMark 345058 周期、退休 250881 条指令、RAW 停顿 62563 周期。Dhrystone 100 次 47816 周期、退休 36213 条指令、RAW 停顿 6501 周期。以下为仿真短测折算，CoreMark 未达到正式计分的 10 秒要求。

| 配置 | CoreMark/MHz | 27 MHz CoreMark | Fmax CoreMark | DMIPS/MHz | 27 MHz DMIPS | Fmax DMIPS |
|---|---:|---:|---:|---:|---:|---:|
| 默认 | 2.898064 | 78.25 | 88.12 | 1.190296 | 32.14 | 36.19 |
| 分段计时器 | 2.898064 | 78.25 | 82.99 | 1.190296 | 32.14 | 34.09 |
| DSP 加减复用 | 2.898064 | 78.25 | 81.38 | 1.190296 | 32.14 | 33.43 |

## 复现

在本实验提交的空构建目录下运行，工具链参见[环境记录](environment.md)。两套 test_dsp.py 的临时仿真输出目录相同，应顺序执行。

```powershell
$env:OSS_CAD_SUITE="$env:LOCALAPPDATA/oss-cad-suite"
$env:GOWIN_IDE='C:/Gowin/Gowin_V1.9.11.03_Education_x64/IDE'

$env:FAZY_DSP_ADD='0'
$env:FAZY_TIMER_LOW='16'
./script/release_fazy/build.ps1 -Version 5.0.33
$env:FAZY_TIMER_LOW=$null
$env:FAZY_DSP_ADD='1'
$env:JAVA_TOOL_OPTIONS='-XX:ActiveProcessorCount=2'
./script/release_fazy/build.ps1 -Version 5.0.33
$env:FAZY_DSP_ADD=$null
foreach ($name in 'low16','dspadd') {
    $dir = "build/v5033_socdsp0_${name}_soc"
    python -B script/release_fazy/test_dsp.py --version 5.0.33 --rtl "$dir/MuraxJtag.v"
    python -B script/release_fazy/benchmark.py $dir
}

$env:PATH="$env:OSS_CAD_SUITE/bin;$env:OSS_CAD_SUITE/lib;$env:PATH"
iverilog.exe -g2012 -DSYNTHESIS -s timer_split_tb -o build/split.vvp build/v5033_socdsp0_low16_soc/MuraxJtag.v "$env:GOWIN_IDE/simlib/gw1n/prim_sim.v" tests/fazy/timer_split_tb.v
if ($LASTEXITCODE){ throw 'iverilog' }
vvp.exe build/split.vvp | Tee-Object build/split.log
if ($LASTEXITCODE){ throw 'vvp' }
$design='build/v5033_socdsp0_dspadd_soc'
iverilog.exe -g2012 -DSYNTHESIS -s shared_add_tb -o build/shared.vvp "$design/MuraxJtag.v" "$env:GOWIN_IDE/simlib/gw1n/prim_sim.v" tests/fazy/shared_add_tb.v
if ($LASTEXITCODE){ throw 'iverilog' }
Push-Location $design
try {
  vvp.exe ../shared.vvp | Tee-Object ../shared.log
  if ($LASTEXITCODE){ throw 'vvp' }
} finally { Pop-Location }
```

## 结论与归档

若目标是缩小整机，建议保留 V5.0.33。两套实验均把部分 ALU 功能转移到了 LUT，DSP 版还需要额外 FF。两者均达到 27 MHz，Fmax 为单次布线静态时序结果。未做多种子布线、SDF 回标或实板测试。其他分段宽度、两种改动叠加、IRQ 及外部写回均未验证。

实验提交由本地标签 `exp/fazy-v5033-alu2` 标识。保留两个实验工程、时序报告、仿真日志和位流于工作树 build/ 下。未合入正式分支，未推送。

| 目录 | 位流 SHA-256 |
|---|---|
| v5033_socdsp0_low16_soc | `eedcf951ce44495a849beebb32895a0e1c84b1a2c7168b08dcf8f76915edd22a` |
| v5033_socdsp0_dspadd_soc | `ddf2adf4d9ee1a110bec5e3cccdc4df590e6e5718698559570270e9147bf45c2` |
