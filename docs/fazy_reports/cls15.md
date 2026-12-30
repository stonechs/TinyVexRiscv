# Fazy V5.0.36 默认核 CLS 优化实验

2026-12-30，基于 `fazy` 的 `f7bc1bba676b842472d4b2e4900ce75c3f347475`，独立分支 `exp/fazy-cls15`。目标为 CPU 涉及的物理 CLS 数减少至少 15%，保持一拍一条独立指令、原有 RAW 互锁和访存协议。仅验证默认配置，未合入正式树，未上板。

## 结论与计数口径

CPU 涉及的 CLS 从 295 降至 245，少 50 个（16.95%），目标上限为 250。整机布线报告从 418 降至 389，实际少用 29 个（6.94%）。如果只计 CPU 独占的 CLS，则从 227 降至 210，减少 7.49%。这三种口径不能互换。

[布局统计脚本](../../script/release_fazy/cls_audit.py)从同一轮 PNR 的 `MuraxV4.vo` 读出实例层级，并按实例顺序关联 `MuraxV4.db` 的布局记录。逐项检查记录数、序号与类型，取 LUT、ALU、FF 和专用 MUX 所在的行、列和槽位对，按 CLS 去重。至少有一个 `murax/system_cpu/` 实例的位置计入 CPU，与其他层级共用时也只计一次。硬核 RAM 和 DSP 另计。软件版本为 Gowin Education 1.9.11.03，器件为 GW1NSR-LV4CQN48PC6/I5。该脚本依赖此版本的布局格式。

| 布线位置归属 | V5.0.36 | 实验 | 变化 |
|---|---:|---:|---:|
| 仅 CPU | 227 | 210 | −17 |
| CPU 与其他层级共享 | 68 | 35 | −33 |
| 仅其他层级 | 118 | 140 | +22 |
| 全部可定位 CLS | 413 | 385 | −28 |
| 整机报告中未能归属的差额 | 5 | 4 | −1 |
| 整机报告 CLS | 418 | 389 | −29 |

CPU 数是依据布局坐标的统计值。对时序报告可匹配的 96 / 106 个不同逻辑实例核对坐标，全部相符。未将整机差额分摊给 CPU。即使把实验的 4 个差额全部计给 CPU，按基线 295 比较也为 249，降幅 15.59%。重新构建的基线与正式树的布局数据库逐字节相同。顶层、约束、TCL、启动镜像、RF 初始化及两项跑分固件内容一致。

## 逻辑改动

- [取指](../../src/fazy/scala/FazyFetch.scala)在 PC[12:5] 将顺序地址与 JALR 基址先选，再与恢复的 EX PC 配对。PC[4:3] 保留原来的两组 LUT6，PC[2] 及低位进位不变。
- [寄存器堆](../../src/fazy/scala/FazyRegFile.scala)的第一口用使能与地址位相与，第二口使用两个有效地址 LUT 的专用 MUX。停顿重读和 x0 行为保持原样。
- [DSP](../../src/fazy/scala/ExMulShift.scala)上半乘加器 C[48:39] 直接选符号扩展或低位载荷。取消用乘数作无效输入的 10 组 LUT6。保留 DSP 内部寄存器、MEM 高低字选择及写回时刻。
- [数据通路](../../src/fazy/scala/FazyDatapath.scala)的加数位 2 至 10 先配对普通源和逻辑结果，再选 PC。Load 将对应字节与 DSP 结果配对，跨字节的选择单独完成，避免同一 RAM 返回位驱动多组专用选择器。
- [写存储器](../../src/fazy/scala/FazySoC.scala)的高半字直接取 RS2。每对高低位先用两个 LUT4 各选 CPU 或 JTAG 数据，再用一个 LUT5 复制窄写数据。加载器写入完整字时不复制。

在含 CPU MUX2_LUT5 的位置中，同时有两个可见 LUT 的位置从 39/147 增至 85/89。整机增加 91 LUT，但占用的 CLS 更少。CPU 与加载器等其他层级共用的位置也随之减少，故整机节省量小于 CPU 涉及位置的减少量。

## 综合与布线

CPU 的 LUT、ALU、FF 取综合 XML 的 system_cpu 子树，专用 MUX 取布线网表。整机资源取 PNR 报告。所有时序均使用原 27 MHz 约束，布局 2、布线 2。

| 指标 | 基线 | 实验 | 变化 |
|---|---:|---:|---:|
| CPU LUT / ALU / FF | 310 / 11 / 55 | 364 / 11 / 55 | +54 / 0 / 0 |
| CPU MUX2_LUT5 / LUT6 | 147 / 37 | 89 / 2 | −58 / −35 |
| 整机 LUT / ALU / FF | 503 / 45 / 185 | 594 / 45 / 185 | +91 / 0 / 0 |
| 整机 MUX2_LUT5 / LUT6 | 189 / 53 | 115 / 2 | −74 / −51 |
| 整机 BSRAM / DSP Block | 8 / 1 | 8 / 1 | 0 / 0 |
| Fmax（MHz） | 29.431 | 29.943 | +0.512 |
| Setup / Hold 最差余量（ns） | 3.060 / 0.411 | 3.641 / 0.710 | +0.581 / +0.299 |

两个 MULTALU36X18 均位于 DSP_R19[3]。两版 27 MHz 的建立和保持违例均为零。实验最差建立路径从寄存器堆读口经下半 DSP、分支控制、取指加法器到指令 RAM 地址口。

筛选阶段在生成的 Verilog 上比较组合，每组独立布线。普通选择器为主的 `daprsw` 得到 CPU 256、整机 407 CLS、630 LUT、27.437 MHz。重配 Load 和写存储器并保留原取指的 `dartxu` 得到 247、394 CLS、584 LUT、27.109 MHz。PC[12:3] 全部改配的 `daqrtxu` 得到 248、390 CLS、597 LUT、29.063 MHz。最终保留低位专用选择，所有改动归入 Scala 后重新生成、综合、布线和回归。筛选中两个全 PC 探针首次误用时钟名 clk，改为 io_mainClk 后重跑。工具拒绝布局选项 3 和 4，未纳入比较。

## 功能与性能

默认 21 项定向回归通过，包括延迟 Load、符号扩展、取指、RAW、DSP 和装载器。两项 JTAG 回归通过，含 32768 次地址递增。额外复用本地实验 `01f04ac7` 的独立测试台，基线与实验均连续发射和退休 256 条指令，共提交 272 条，8 次延迟读、20 拍 MEM 停顿、11 拍仅 EX 停顿、28 拍 RAW。未引入该实验的处理器改动。

Verilator 短测结果文件与正式 V5.0.36 逐字节相同。以下总分按仿真周期与时钟折算，非实板成绩。

| 固件 | 周期 | 退休指令 | RAW / DSP RAW | 每 MHz | 27 MHz | 基线 Fmax | 实验 Fmax |
|---|---:|---:|---:|---:|---:|---:|---:|
| CoreMark 单轮 | 345058 | 250881 | 62563 / 8181 | 2.898064 | 78.25 | 85.29 | 86.78 |
| Dhrystone 100（DMIPS） | 47816 | 36213 | 6501 / 200 | 1.190296 | 32.14 | 35.03 | 35.64 |

## 复现与归档

在基线和实验各自的全新工作树运行构建。以下命令从实验树执行，假定基线产物已单独保存在 `build/baseline`。本地保留 `build/cls-audit.txt`、`build/cls-*.log`、基线与最终构建目录。实验提交用 `git log -1 -- docs/fazy_reports/cls15.md` 查询。

```powershell
$env:OSS_CAD_SUITE="$env:LOCALAPPDATA/oss-cad-suite"
$env:GOWIN_IDE='C:/Gowin/Gowin_V1.9.11.03_Education_x64/IDE'
$env:JAVA_TOOL_OPTIONS='-XX:ActiveProcessorCount=2'
./script/release_fazy/build.ps1 -Version 5.0.36
$b='build/v5036_socdsp0_soc'
python -B script/release_fazy/cls_audit.py build/baseline $b
python -B script/release_fazy/test_dsp.py --version 5.0.36
python -B script/release_fazy/benchmark.py $b
python -B tests/jtag/test_sync_ack.py $b
$env:PATH="$env:OSS_CAD_SUITE/bin;$env:OSS_CAD_SUITE/lib;$env:PATH"
iverilog.exe -g2012 -s loader_increment_tb -o build/inc.vvp src/board/tangnano4k/rtl/jtag_user1_word_loader_ram.v tests/jtag/v5030_loader_increment_tb.v
vvp.exe build/inc.vvp
# 额外连续发射检查需要本地实验提交 01f04ac7
git show 01f04ac7:tests/fazy/dsp_fields_tb.v | Set-Content build/dsp_fields_tb.v -Encoding ascii
foreach ($dir in 'build/baseline',$b) {
    Push-Location $dir
    try {
        iverilog.exe -g2012 -DSYNTHESIS -s dsp_fields_tb -o issue.vvp MuraxJtag.v "$env:GOWIN_IDE/simlib/gw1n/prim_sim.v" ../dsp_fields_tb.v
        vvp.exe issue.vvp
    } finally { Pop-Location }
}
```
