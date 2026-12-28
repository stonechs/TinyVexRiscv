# Atto V7.0.3 默认版 PC 反推

2026-12-28，基于 V7.0.2 `05ccc65c`。从 `exp/atto-v702-asic-pc` 的 `35d0028f` 选取 PC 反推和相关测试。正式生成的 MuraxJtag.v 与实验目录 `build/split` 下的 PC 单项版本逐字节相同。乘移 DSP 与寄存器堆保持原设计，RF 初始化文件和 V7.0.2 相同。

## 设计取舍

- 顺序取指寄存器保留 11 位字地址。执行 PC 只另存 PC[12:11]，由顺序地址的 PC[10:2] 按模 512 减一恢复低 9 位。跨 2 KiB 边界时仍使用发射前保存的高两位。布线网表中执行 PC 的 11 个 FF 减为 2 个，保存指令仍用 29 个 FF。
- 顺序取指与执行共用 B 端低 9 位选择器，+4 进入 A 端。原 32 位 ALU 继续承担取指与算术运算。EX 提前跳转被拒时保留顺序基址，保证 MEM 重试使用原指令的 PC。
- 同时暂存立即数的实验可再省 5 个 FF，但整机需 437 CLS，最小建立余量仅 0.078 ns。本次选择 PC 单项方案，保留 436 CLS。

## 资源与短测

Gowin Education 1.9.11.03，GW1NSR-LV4CQN48PC6/I5，布局及布线选项均为 2。CPU 取综合报告 `MuraxV4_syn_rsc.xml` 的 system_cpu 子树，整机取 `MuraxV4.rpt.txt`，时序取 `MuraxV4_tr_content.html`。两版 CPU 均为 2 BSRAM，整机 8 BSRAM，乘移共用 1 个 DSP。

| 默认版 | CPU LUT / FF / ALU | 整机 LUT / FF / ALU | CLS | Fmax MHz | 27 MHz 最小 Setup / Hold ns |
|---|---:|---:|---:|---:|---:|
| V7.0.2 | 264 / 58 / 32 | 452 / 188 / 67 | 436 | 29.210 | 1.496 / 0.704 |
| V7.0.3 | 278 / 49 / 32 | 471 / 179 / 67 | 436 | 28.896 | 1.675 / 0.558 |

| Verilator 短测 | 周期 | 退休指令 | EX 有效拍 | 每 MHz | 27 MHz 折算 | Fmax 折算 |
|---|---:|---:|---:|---:|---:|---:|
| CoreMark | 523099 | 250881 | 266701 | 1.911684 | 51.62 | 55.24 |
| Dhrystone 100 次，DMIPS | 74228 | 36213 | 36214 | 0.766762 | 20.70 | 22.16 |

两项周期与 V7.0.2 相同。未上板，未做 SDF 回标。

## 验证与交付

使用 [README 的默认命令](README.md#构建与测试)，构建目录为 `build/v703_socdsp0_soc`。

- Icarus 与 Gowin 原语模型的 18 项定向测试全部通过。17 项与 dual18 长测分开运行，后者完成 112640 次写回检查和 36736 个额外 EX 拍。
- PC 扫描遍历全部 2048 个字地址，两轮检查 4096 次 AUIPC，第二轮逐次拒绝后继取指。另验证 EX 跳转被拒、MEM 重试、回绕与 JALR 别名。
- Yosys SAT 验证低 9 位反推、顺序取指、EX 跳转选择、链接和重试的组合逻辑。跨拍行为用仿真验证。
- 按 [JTAG 复现命令](docs/experiments/fazy-v5030-mux.md#复现) 在上述目录运行 RAM_RESULTS=0 和 1，USER2 状态、USER1 地址边界和 HOLD 后结果回读均通过。
- `dist/V7.0.3/` 默认工程 22 项与 `release/` 下 2 项 SHA256 校验通过。解压 `AttoV7.0.3.zip` 后在解压目录执行 `gw_sh.exe build_gowin.tcl`。重建结果 `impl/pnr/AttoV7.fs` 与随包 `AttoV7.0.3.fs` 仅生成时间注释不同，27 MHz 建立及保持违例均为零。

# Atto 默认版 EX 提前跳转

2026-12-27（本地）。在 `D:/CodexWork/Vex/experiments/atto-ex-redirect` 创建长期分支 `exp/atto-ex-redirect`，基于 `D:/2026work/Vex/atto_worktree` 的 `atto` 提交 `98a6b733b13b2db9243c58b97f9d1807095bc197`。下方保留上轮面积实验的原始记录。

## 目标与实现

验证能否在不增加进位链的情况下，每次命中的 BEQ、BNE、JAL x0、JALR x0 少用一拍。BEQ/BNE 的 XOR 从 PC 选择之前取两个寄存器操作数，原 32 位加法器同时计算目标。无链接跳转复用写使能判定，JALR 仍从第二读口取基址，保留低位进位，最后按 13 位 PC 对齐截断。

EX 有效时仍阻止 Decode 和寄存器文件前进。只有跳转成立并且 EX 前进才允许提前替换同步指令 RAM 的输出。取指成功则抑制原 MEM 重定向，下一拍 MEM 退休的同时 Decode 接收目标指令。拒绝请求时仍在 MEM 重定向。需要写链接的跳转和大小比较留在 MEM 计算目标。不改变普通指令的串行间隔。

## 实测

Gowin Education 1.9.11.03，GW1NSR-LV4CQN48PC6/I5，布局和布线选项均为 2。对照用上轮 `build/runs/r2` 默认版。CPU 取综合报告 `MuraxV4_syn_rsc.xml` 的 `system_cpu` 子树，整机取布线报告 `MuraxV4.rpt.txt`，时序取 `MuraxV4_tr_content.html`。

| 默认版 | CPU LUT / FF / ALU | 整机 LUT / FF / ALU | CLS | Fmax MHz | 27 MHz 最小 Setup / Hold ns |
|---|---:|---:|---:|---:|---:|
| 基线 | 249 / 58 / 32 | 440 / 188 / 67 | 433 | 28.982 | 1.267 / 0.703 |
| 首版，单独判断 rd | 267 / 58 / 32 | 460 / 188 / 67 | 445 | 29.507 | 1.574 / 0.558 |
| 最终版，复用写使能 | 264 / 58 / 32 | 452 / 188 / 67 | 436 | 29.210 | 1.496 / 0.704 |

CPU 增加 15 LUT，整机增加 12 LUT、3 CLS。CPU 保持 2 BSRAM、1 DSP，整机保持 8 BSRAM、1 DSP。最终版系统时钟建立和保持违例均为零。试筛控制表达式后重新由 Scala 生成最终 RTL，未使用手改 Verilog 交付。单次布线的 Fmax 差值不能代表多种子平均提升。

| Verilator 短测 | 基线周期 | 最终周期 | 退休指令 | 每 MHz | 27 MHz 折算 | Fmax 折算 | 同频提升 |
|---|---:|---:|---:|---:|---:|---:|---:|
| CoreMark | 549195 | 523099 | 250881 | 1.911684 | 51.62 | 55.84 | 4.99% |
| Dhrystone 100 次（DMIPS） | 77528 | 74228 | 36213 | 0.766762 | 20.70 | 22.40 | 4.45% |

退休数和 EX 有效周期分别保持不变，Dhrystone 恰好减少 3300 拍。CoreMark 未做正式长测。未上板，未做 SDF 回标。

## 验证与复现

```powershell
$env:OSS_CAD_SUITE = "$env:LOCALAPPDATA/oss-cad-suite"
$env:GOWIN_IDE = 'C:/Gowin/Gowin_V1.9.11.03_Education_x64/IDE'
$env:PATH = "$env:OSS_CAD_SUITE/bin;$env:OSS_CAD_SUITE/lib;$env:PATH"
./script/release_fazy/build.ps1 -Version 7.0.0
$d = 'build/v700_socdsp0_soc'
python -B script/release_fazy/test_dsp.py --version 7.0.0 --rtl "$d/MuraxJtag.v"
python -B tests/fazy/atto_ex_redirect.py $d
python -B script/release_fazy/benchmark.py $d
```

以上用于干净工作树，版本号仅选择目录。本次首版占用 `build/v700_socdsp0_soc`。最终版在 `build/final` 复用相同的板级输入、固件、工程和约束，执行以下命令后按上面三条 Python 命令验证。JTAG 按[现有命令](docs/experiments/fazy-v5030-mux.md#复现)仅在最终目录运行 RAM_RESULTS=0、1。

```powershell
$d = 'build/final'
./script/release_v4844/generate.ps1 -Java "$env:JAVA_HOME/bin/java.exe" -Launcher "$env:SBT_HOME/bin/sbt-launch.jar" -OutputDirectory $d
Push-Location $d
& "$env:GOWIN_IDE/bin/gw_sh.exe" build_gowin.tcl
Pop-Location
```

Yosys 0.71+50 在有效 EX、取指器运行、Decode 暂停、13 位对齐 PC 和实际 RF 端口约定下验证分支条件、目标地址、链接和任意取指 ready 下的重试决定。仅证明组合逻辑。临时取消取指握手判定后得到 ready 为零的反例。将目标地址位 2 固定为零或反转跳转条件也分别得到反例。两组 JTAG 通过。Icarus 定向回归 17/17 通过，覆盖提前跳转、拒绝后重试和 112640 次乘移写回检查。

## 归档

本地分支 `exp/atto-ex-redirect`。本次输出保留于 `build/final/`，包括日志、综合与布线报告和位流。位流 `impl/pnr/MuraxV4.fs` 的 SHA-256 为 `4b950badafb92485bfdce3355236e4527225610a189194fd7156d15c235ba019`。未改正式交付目录或标签。

---

# Atto V7.0.0 默认版 CPU 面积实验

2026-12-27 19:39（本地）。从 D:/2026work/Vex/atto_worktree 的 atto 分支提交 `634a8b1b4e34f495b5909a323393a3d89d5ab77c` 创建实验分支 `exp/atto-v700-area`。目标是优先减少 CPU 的 LUT 和 FF，保持指令拍数、32 位计时器和 27 MHz 时序，同时减少整机占用。

## 测量

Gowin Education 1.9.11.03，GW1NSR-LV4CQN48PC6/I5，布局和布线选项均为 2。CPU 统计综合报告 `MuraxV4_syn_rsc.xml` 的 `system_cpu` 子树，整机统计布线报告 `MuraxV4.rpt.txt`。时序取 `MuraxV4_tr_content.html`。

| 目录和改动 | CPU LUT / FF / ALU | 整机 LUT / FF / ALU | CLS | Fmax MHz | Setup / Hold ns |
|---|---:|---:|---:|---:|---:|
| ref 基线复建 | 254 / 59 / 32 | 450 / 189 / 67 | 433 | 28.084 | 0.715 / 0.558 |
| runs/r1-cpu 操作数和译码初版 | 253 / 59 / 32 | 450 / 189 / 67 | 436 | 30.096 | 3.810 / 0.411 |
| runs/r2-cpu 仅改 CPU | 249 / 58 / 32 | 446 / 188 / 67 | 433 | 28.945 | 2.489 / 0.561 |
| runs/r2 同时改加载器，采用 | 249 / 58 / 32 | 440 / 188 / 67 | 433 | 28.982 | 1.267 / 0.703 |
| runs/r3 再合并 DSP 窗口标志，淘汰 | 252 / 57 / 32 | 442 / 187 / 67 | 434 | 26.601 | -0.278 / 0.408 |

CPU 节省 5 LUT（1.97%）和 1 FF（1.69%），整机节省 10 LUT（2.22%）和 1 FF。CPU 仍用 2 BSRAM、1 DSP，整机仍用 8 BSRAM、1 DSP。专用 MUX2_LUT5 从 180 增至 192，MUX2_LUT6 保持 24。实际 CLS 数持平。采用版最紧建立路径从数据 RAM gowinSp16_1/DO[7] 到下降沿 RF 写口 DI[26]。

仅改 CPU 的构建与基线输入只差 MuraxJtag.v。加入加载器后，CPU 总 LUT 不变，直接层和乘移子模块从 208 + 41 变为 207 + 42。加载器子树从 106 降到 99 LUT，整机布线另省 6 LUT。综合层级的变化不能直接相加作为整机布线差值。

## 设计和取舍

- 原 EX/MEM 持有 25 位指令上部和 5 位规范化操作码。新方案保存原始 [31:6]、[5] XOR [3]、[4]、[2] 共 29 位。由保持的 4 个低位组合还原 5 位操作码。捕获使能和停顿期间的数据寿命不变，整个流水只省 1 FF。
- EX 与重定向分别选择 RS2 和 PC。JALR 保留位 0 对进位的影响，B 偏移位 11 复用低立即数选择。直接从规范化指令识别条件分支。移位只向 ALU 和乘移单元传递有效标志，方向与算术模式仍取自指令。后续若有插件需要方向枚举，应恢复完整 SHIFT_CTRL。乘法和移位按指令类别选择 DSP 高窗口。
- 12 位 USER1 地址各位由低位全 1 条件产生进位，专用 MUX2_LUT5 在递增值和现有扫描 LUT 输出间选择。有效命令或等待总线时禁止加载读数据，scan_next[12:1] 等于扫描寄存器 [13:2]。写数据低位直接来自原寄存器。未改扫描协议和读捕获时刻。普通加法器候选虽然整机为 432 LUT，却使用 79 ALU，未采用。
- r3 试图让第二拍状态同时编码写回窗口。EX 写回测试在 198000 ps 报 MEM changed before rising edge，且未达到 27 MHz。保留 r2 的独立窗口寄存器。初筛另有直接级联专用选择器的方案报 CK3001，未采用。

## 构建与验证

在实验工作树根目录使用本机 Java 17.0.21.1+2、sbt 1.6.0、SpinalHDL 1.13.0、OSS CAD Suite 和 Gowin 仿真库。构建脚本只接受空的 impl 路径。下面的版本参数选择目录，源码由当前实验提交决定。`build/baseline` 为正式默认构建的工程输入副本。复查时可用基线工作树的默认构建目录替代。

```powershell
$env:OSS_CAD_SUITE = "$env:LOCALAPPDATA/oss-cad-suite"
$env:GOWIN_IDE = 'C:/Gowin/Gowin_V1.9.11.03_Education_x64/IDE'
$env:PATH = "$env:OSS_CAD_SUITE/bin;$env:OSS_CAD_SUITE/lib;$env:PATH"
./script/release_fazy/build.ps1 -Version 7.0.0
python -X utf8 -B tests/fazy/atto_v700_equiv.py build/baseline build/v700_socdsp0_soc
python -B script/release_fazy/test_dsp.py --version 7.0.0 --rtl build/runs/r2/MuraxJtag.v
python -B script/release_fazy/benchmark.py build/runs/r2
```

本机对照由 `./build/run.ps1 r2` 调用 generate.ps1 生成一次，再分别用基线及修改后的板级 RTL 执行 `gw_sh.exe build_gowin.tcl`。独立脚本复建的 `build/v700_socdsp0_soc` 与 r2 的输入仅生成 Verilog 的换行符有差异，位流仅生成时间注释不同。新工作树可将上面仿真命令的 `build/runs/r2` 换成 `build/v700_socdsp0_soc`。JTAG 复现沿用[已有命令](docs/experiments/fazy-v5030-mux.md#复现)，仅在 r2 目录跑 RAM_RESULTS=0 和 1。

- Icarus 定向仿真通过 17/17，包含 24576 个跳转偏移、8192 个写使能、20480 个 RF 地址、3840 个移位及存储数据和 112640 次 RF 写回检查。额外 EX 拍 36736。两组 JTAG 仿真通过，包含延迟 ACK、丢帧、边界地址和 HOLD 后结果读回。
- Yosys 0.71+50 组合等价通过。将操作码捕获和高窗口寄存器的输入表达式展开，比较规范化指令、两个源操作数、逻辑结果、移位量、乘移因子和控制。重定向仅允许在指令位 6 为 1 时出现，与 FazyBranch 一致。未证明整颗 CPU 的时序等价。临时反转候选保存的奇偶位时得到反例。加载器隐藏四组仅在空闲期可能不同的内部 token 连线，保留全部外部输出及状态，424/424 个检查点通过。
- Verilator 短测与基线周期和退休数一致。CoreMark 549195 拍、250881 条，1.820847/MHz，27 MHz 折算 49.16，Fmax 折算 52.77。Dhrystone 100 次 77528 拍、36213 条，0.734124 DMIPS/MHz，27 MHz 折算 19.82，Fmax 折算 21.28。未做正式长测、实板验证、SDF 回标或多种子统计。

## 归档

实验工作树 `D:/CodexWork/Vex/experiments/atto-v700-area`。本地保留 `build/verified/` 的确认位流、报告和测试日志。确认位流 SHA-256 为 `c59bdaf42d8ecbc042e4057bc040b25919aabeef047c1fca741befeb8b973b91`。D 盘空间不足导致首次 sbt 复制依赖失败，实验临时输出通过目录联接放在 `%TEMP%/atto-v700-area-634a8b1b/`。清理临时目录会影响这些中间结果。正式 atto 工作树和交付目录保持原状。
