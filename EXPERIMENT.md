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
