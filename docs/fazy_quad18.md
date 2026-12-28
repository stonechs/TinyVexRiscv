# Fazy V5.0.31 四个 18×18 乘法器实验

2026-12-27，实验分支 `exp/fazy-quad18`，基线为 `fazy` 的 `fcfc6ed6`，代码与 `fazy-v5.0.31` 一致。目标是在保持 EX/MEM 重叠和单拍乘法的条件下，消除 RF 写回前的乘积高低字选择，检查整机能否省资源。

## 实现

原版的 MULT36X36 使用 DSP 输出寄存器保存乘积，另存 1 位 lowReg。低 8 位选择乘积高低字，高 24 位的 LUT 还用于窄加载扩展。实验将操作数按 16 位拆分，低半零扩展，高半按指令扩展到 18 位，SLT 仍在 A 的第 32 位注入比较结果。两个 MULT18X18 计算 LL 和 HH，另两个 18×18 单元在 MULTADDALU18X18 内形成 S。下列右移对 S 按有符号数处理。

```text
LL = AL * BL
HH = AH * BH
S  = AH * BL + AL * BH + (LL >> 16)
P  = LL[15:0] + (S << 16) + (HH << 32)
```

EX 按指令对齐两个加数。低字使用 LL[15:0] 和 S[15:0] 左移 16 位，高字使用 HH 和 S 右移 16 位。统一相加后只锁存 32 位，停顿时保持。MEM 仍处理加载和扩展，写 RF 前没有乘积高低字选择。EX 的部分积对齐仍需选择逻辑。独立 32 位寄存器替代原来的 1 位选择寄存器，增加 31 FF。低 8 位通过 LUT 接专用加载选择器，高 24 位保留扩展逻辑。

## 测量

默认配置，GW1NSR-LV4CQN48PC6/I5，Gowin Education 1.9.11.03。基线取[原报告](fazy_v5.0.31.md)及本机原始构建。两次板级 RTL、约束、固件、RF 初始化和构建 Tcl 逐文件一致。CPU 取综合报告 system_cpu 子树，整机取布线报告。

| 指标 | V5.0.31 | 四个 18×18 |
|---|---:|---:|
| 乘移单元 LUT / ALU / FF | 44 / 0 / 1 | 105 / 32 / 32 |
| CPU LUT / ALU / FF | 280 / 43 / 66 | 346 / 75 / 97 |
| 整机 LUT / ALU / FF | 483 / 79 / 196 | 551 / 112 / 227 |
| DSP / BSRAM | 2 / 8 | 2 / 8 |
| MUX2_LUT5 / MUX2_LUT6 | 152 / 24 | 152 / 24 |
| CLS | 414 | 464 |
| Fmax MHz | 29.048 | 30.991 |
| 27 MHz setup / hold ns | 2.612 / 0.563 | 4.770 / 0.709 |
| CoreMark/MHz | 2.8981 | 2.8981 |
| CoreMark 折算 27 MHz / Fmax | 78.25 / 84.18 | 78.25 / 89.81 |

两次最紧建立路径都从 FazyPipeline_saved 到指令 RAM。实验中到 word[31] 的报告路径有 5.929 ns 建立余量。单次布线结果无法证明频率增益稳定。额外的部分积对齐、加法器和外部寄存器使整机增加 68 LUT、33 ALU 和 31 FF。以面积为目标建议保留原版。

## 复现与验证

在实验工作树运行，版本号只选择基线配置和输出目录。工具链见[环境说明](environment.md)。

```powershell
$env:OSS_CAD_SUITE="$env:LOCALAPPDATA/oss-cad-suite"
$env:GOWIN_IDE='C:/Gowin/Gowin_V1.9.11.03_Education_x64/IDE'
./script/release_fazy/build.ps1 -Version 5.0.31
python -B script/release_fazy/test_dsp.py --version 5.0.31
python -B script/release_fazy/benchmark.py build/v5031_socdsp0_soc
$env:PATH="$env:OSS_CAD_SUITE/bin;$env:OSS_CAD_SUITE/lib;$env:PATH"
iverilog.exe -g2012 -DSYNTHESIS -s quad18_edges_tb -o build/edges.vvp build/v5031_socdsp0_soc/MuraxJtag.v "$env:GOWIN_IDE/simlib/gw1n/prim_sim.v" tests/fazy/quad18_edges_tb.v
if ($LASTEXITCODE) { throw 'compile' }
vvp.exe build/edges.vvp
```

- 16 项 Icarus 测试通过，含 107520 次乘移时钟和使能检查、208 次加载检查。补充测试对 16 个边界值两两配对，覆盖四种乘法及随后停顿，共 2048 次检查通过。
- Verilator 仿真与基线的周期、退休指令、RAW 和 DSP RAW 计数逐项一致。CoreMark 为 345058 / 250881 / 62563 / 8181，Dhrystone 100 次为 47816 / 36213 / 6501 / 200，折算 1.1903 DMIPS/MHz。均为短测。
- 输出保留在实验树 `build/v5031_socdsp0_soc/`，位流 SHA-256 为 `9ac913bf7b5457d3fc588ba2d804482c4b93a4b0acf529404ff9d0c787f7b32a`。仅验证默认配置，未上板，未做 SDF 回标或多种子统计。

## 第二版　用 DSP 完成末级加法和寄存

首版为 `35d4d624`。第二版同样以 V5.0.31 默认配置为对照。首版的 `base + delta` 用 32 位进位链兼顾高低字，低字两个加数的有效位互不重叠，可以直接拼接。高字需要计算 `AH × BH + (S >>> 16)` 的低 32 位。这里的修正量包含交叉乘积的高位及低位进位，不能只加一位进位。

第二版将 HH 的独立 MULT18X18 改成 MULTALU18X18，模式 0，ACCLOAD 为零。输出固定取 DOUT[31:0]，OUT_REG=1，CE=advance。低字运算时令 B 为零，C 为 `{S[15:0], LL[15:0]}`。高字运算时 B 为 BH，C 为 S[47:16]。低 32 位的模加法允许将该切片零扩展到 54 位。没有新增流水拍。低字拼接和高字补偿均为固定布线，B 的门控及 C 的 32 位选择仍在 EX，MEM 不再选字。

| 指标 | V5.0.31 | 首版 | 第二版 |
|---|---:|---:|---:|
| 乘移单元 LUT / ALU / FF | 44 / 0 / 1 | 105 / 32 / 32 | 90 / 0 / 0 |
| CPU LUT / ALU / FF | 280 / 43 / 66 | 346 / 75 / 97 | 330 / 43 / 65 |
| 整机 LUT / ALU / FF | 483 / 79 / 196 | 551 / 112 / 227 | 534 / 79 / 195 |
| DSP / BSRAM | 2 / 8 | 2 / 8 | 2.5 / 8 |
| MUX2_LUT5 / MUX2_LUT6 | 152 / 24 | 152 / 24 | 152 / 24 |
| CLS | 414 | 464 | 452 |
| Fmax MHz | 29.048 | 30.991 | 32.540 |
| 27 MHz setup / hold ns | 2.612 / 0.563 | 4.770 / 0.709 | 6.306 / 0.411 |

布线报告列出 MULT18X18、MULTADDALU18X18、MULTALU18X18 各一个，共四个 18×18 乘法单元，按 Gowin 的资源口径占 2.5 个 DSP。最紧建立路径从 FazyPipeline_saved_0 到指令 RAM。单次布线通过 27 MHz，未上板。相对原版省 1 FF，多 51 LUT、38 CLS、0.5 DSP，仍不推荐按面积目标合入。

### 第二版复现

在本实验提交的干净工作树可直接运行前述标准构建、回归和基准命令。第二版没有普通输出 FF，SpinalHDL 生成的 ExMulShift 不再包含 resetCtrl_systemReset。两个直接实例化该子模块的测试已去掉该端口连接，激励及断言不变。为保留首版产物，本机使用相同的环境变量及以下独立目录命令。

```powershell
$ErrorActionPreference='Stop'
$root=(Get-Location).Path
$out=Join-Path $root 'build/quad-mac'
if(Test-Path $out) {throw 'exists'}
New-Item -ItemType Directory -Path $out | Out-Null
$base='build/v5031_socdsp0_soc'
foreach($item in @('rtl','firmware','gw_jtag.v','MuraxV4.8.44.gprj','build_gowin.tcl')){Copy-Item -LiteralPath (Join-Path $base $item) -Destination $out -Recurse}
./script/release_v4844/generate.ps1 -Java "$env:JAVA_HOME/bin/java.exe" -Launcher "$env:SBT_HOME/bin/sbt-launch.jar" -OutputDirectory $out -DspOutputReg 1 -SocDsp 0 -BoundsCheck 0 -InterruptEnable 0 -TimerBits 32 *> "$out/gen.log"
Push-Location $out
try { & "$env:GOWIN_IDE/bin/gw_sh.exe" build_gowin.tcl *> gowin.log
Get-Content gowin.log -Tail 6 } finally {Pop-Location}
python -B script/release_fazy/test_dsp.py --version 5.0.31 --rtl build/quad-mac/MuraxJtag.v
python -B script/release_fazy/benchmark.py build/quad-mac
$env:PATH="$env:OSS_CAD_SUITE/bin;$env:OSS_CAD_SUITE/lib;$env:PATH"
iverilog.exe -g2012 -DSYNTHESIS -s quad18_edges_tb -o build/quad-mac/edges.vvp build/quad-mac/MuraxJtag.v "$env:GOWIN_IDE/simlib/gw1n/prim_sim.v" tests/fazy/quad18_edges_tb.v
if ($LASTEXITCODE) { throw 'compile' }
vvp.exe build/quad-mac/edges.vvp
```

第二版位流 SHA-256 为 `bf4d76d65391d86f83248b5517659ac69d85dd983976b7566eacd0ccef8cc004`。

第二版 Verilator 的两组计数器与基线逐项一致，CoreMark 2.8981/MHz，27 MHz 折算 78.25，按单次布线 Fmax 折算 94.30。Dhrystone 100 次为 1.1903 DMIPS/MHz。板级输入、固件、RF 初始化、约束和 Tcl 已与首版核对。

### 关于固定对齐

另一个数学等价的分解是令 T = A × BL，U = A × BH + (T >>> 16)。低字为 {U[15:0], T[15:0]}，高字为 U[47:16]。拆分时 BL 按无符号数，A 和 BH 按指令扩展，T 的右移保留符号。这样部分积连线固定，但仍有两个不同的输出窗口。该公式只作分析，没有单独综合。

## 第二版仿真结果

16 项定向回归全部通过，含 107520 次 DSP 时钟及使能检查和 208 次延迟加载检查。独立乘法边界与停顿测试 2048 次通过。
