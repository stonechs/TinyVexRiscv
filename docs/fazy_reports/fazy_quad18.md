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

在实验工作树运行，版本号只选择基线配置和输出目录。工具链见[环境说明](../environment.md)。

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

## 第三版　两个 MULTALU36X18 放进一个 DSP Block

2026-12-27，在 `exp/fazy-quad18` 上接续第二版 `5477bac2`，资源基线仍为 `fazy` 的 V5.0.31 默认配置（代码 `4d569bea`）。目标是用两个完整 Macro 做一次有符号或无符号乘法，并实测能否放入同一 Block。仅验证默认配置，未上板。

### 计算与寄存器

把 B 分成 BL（无符号低 16 位）和 BH（按指令扩展的高 16 位）。A 保持 36 位，保留 SLT 的第 32 位。两个 Macro 同时计算乘积。

```text
T = A × BL
U = A × BH + (T >>> 16)
低字 = {U[15:0], T[15:0]}
高字 = U[47:16]
```

低 Macro 的 C 固定为零，OUT_REG=1。高 Macro 的 PIPE_REG=1，CREG=0，OUT_REG=0。两个乘积在同一上升沿捕获，均由 advance 控制。MEM 前半拍由高 Macro 的 ALU 从 C 口加上已寄存的 T 算术右移 16 位的结果，下降沿写 RF。两次乘法并行，移位是固定布线。布线网表已核对寄存器配置。DSP 输出寄存器和流水寄存器均未计入普通 FF。

与第二版相比不再动态对齐部分积，恢复 1 位 lowReg 和写回高低字选择。此处复用原版窄加载扩展和写回 LUT。第二版的固定输出窗口没有保留。MULTADDALU18X18 把两路乘积按相同位权相加，无法直接替换这里内部已按位权组合的 36×18 乘法。没有单独综合双 MULTADDALU18X18。

### 资源与放置验证

本机 Gowin UG287-1.3.3E 第 3 章图 3-1 及第 4.2 节说明一个 Block 包含两个 Macro，原版 MULT36X36 本身也占一个 Block。Gowin Education 1.9.11.03 在 GW1NSR-LV4CQN48PC6/I5 上将两个 MULTALU36X18 合计为 DSP 2/8。依据 SUG935-1.4.4E 的 INS_LOC 格式另做四次构建，分别锁定同一个 Block 的 A 和 B。自动布局的 2/8 本身无法证明同址。

| 版本 | 乘移单元 LUT / ALU / FF | CPU LUT / ALU / FF | 整机 LUT / ALU / FF | DSP | CLS | Fmax MHz |
|---|---:|---:|---:|---:|---:|---:|
| V5.0.31 | 44 / 0 / 1 | 280 / 43 / 66 | 483 / 79 / 196 | 2 | 414 | 29.048 |
| 第二版 | 90 / 0 / 0 | 330 / 43 / 65 | 534 / 79 / 195 | 2.5 | 452 | 32.540 |
| 第三版自动布局 | 44 / 0 / 1 | 280 / 43 / 66 | 483 / 79 / 196 | 2 | 413 | 31.156 |

| 第三版放置 | CLS | Fmax MHz | Setup / Hold ns | Fmax 折算 CoreMark | 位流 SHA-256 前 12 位 |
|---|---:|---:|---:|---:|---|
| 自动 | 413 | 31.156 | 4.941 / 0.709 | 90.29 | fa6673175c9d |
| DSP_R19[0] A+B | 415 | 29.185 | 2.774 / 0.558 | 84.58 | d5a90ec66ae9 |
| DSP_R19[1] A+B | 414 | 28.372 | 1.792 / 0.706 | 82.22 | 6fa9064e7806 |
| DSP_R19[2] A+B | 418 | 29.993 | 3.697 / 0.709 | 86.92 | d6c108aded38 |
| DSP_R19[3] A+B | 416 | 30.904 | 4.679 / 0.411 | 89.56 | 48aadd7487e5 |

CPU 取综合 system_cpu 子树，整机取布线报告。五个工程使用相同的生成 RTL、27 MHz 约束和布局布线选项 2，均为 483 LUT、79 ALU、196 FF、8 BSRAM、152 MUX2_LUT5 和 24 MUX2_LUT6。四组约束均通过解析和布线。自动布局最紧建立路径仍从 FazyPipeline_saved 到指令 RAM。各位置单次布线，频率变化受布局影响，不能推断稳定提频。与 V5.0.31 相比没有节省 LUT、ALU、FF 或 DSP。

### 第三版复现

独立工作树运行本报告首版的标准命令即可生成第三版，两个子模块测试恢复了复位端口连接。以下为本机独立输出目录的复现步骤，沿用首版工具环境和已存在的默认板级工程。与正式版默认构建逐文件核对了板级 RTL、约束、固件、RF 初始化和工程脚本。

```powershell
$ErrorActionPreference='Stop'
$root=(Get-Location).Path
$out=Join-Path $root 'build/dual36'
if(Test-Path $out) {throw 'exists'}
New-Item -ItemType Directory -Path $out | Out-Null
$base='build/v5031_socdsp0_soc'
foreach($item in @('rtl','firmware','gw_jtag.v','MuraxV4.8.44.gprj','build_gowin.tcl')){Copy-Item -LiteralPath (Join-Path $base $item) -Destination $out -Recurse}
./script/release_v4844/generate.ps1 -Java "$env:JAVA_HOME/bin/java.exe" -Launcher "$env:SBT_HOME/bin/sbt-launch.jar" -OutputDirectory $out -DspOutputReg 1 -SocDsp 0 -BoundsCheck 0 -InterruptEnable 0 -TimerBits 32 *> "$out/gen.log"
Push-Location $out
try { & "$env:GOWIN_IDE/bin/gw_sh.exe" build_gowin.tcl *> gowin.log
Get-Content gowin.log -Tail 6 } finally {Pop-Location}
python -B script/release_fazy/test_dsp.py --version 5.0.31 --rtl build/dual36/MuraxJtag.v
python -B script/release_fazy/benchmark.py build/dual36
$env:PATH="$env:OSS_CAD_SUITE/bin;$env:OSS_CAD_SUITE/lib;$env:PATH"
iverilog.exe -g2012 -DSYNTHESIS -s quad18_edges_tb -o build/dual36/edges.vvp build/dual36/MuraxJtag.v "$env:GOWIN_IDE/simlib/gw1n/prim_sim.v" tests/fazy/quad18_edges_tb.v
if ($LASTEXITCODE) { throw 'compile' }
vvp.exe build/dual36/edges.vvp
```

同址验证从 `build/dual36` 复制上面列出的板级输入、生成的 MuraxJtag.v 和 RF 初始化镜像到独立目录 `build/dual36-packed{0,2,3}`，索引 1 的目录为 `build/dual36-packed`。分别在各自的 rtl/murax_tangnano4k_jtag.cst 末尾加入以下两行，方括号中的第一个索引同步取 0、1、2、3。进入对应目录执行 `& "$env:GOWIN_IDE/bin/gw_sh.exe" build_gowin.tcl`。

```text
INS_LOC "murax/system_cpu/execute_FazyMul_unit/lower" DSP_R19[3][A];
INS_LOC "murax/system_cpu/execute_FazyMul_unit/upper" DSP_R19[3][B];
```

16 项 RTL 回归通过，含 107520 次 DSP 检查。额外 2048 次边界及停顿检查通过。Verilator 的周期、退休指令和两类 RAW 计数均与 V5.0.31 一致。CoreMark 用 345058 周期，2.8981/MHz，27 MHz 下折算 78.25。Dhrystone 100 次用 47816 周期，1.1903 DMIPS/MHz。以上均为短测，未做 SDF 回标。
