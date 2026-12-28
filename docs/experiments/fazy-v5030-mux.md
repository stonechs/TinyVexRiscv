# V5.0.30 资源实验　复用 DSP 半字选择和 USER1 扫描逻辑

2026-12-27，基线为 `fazy-v5.0.30`（`4b339f802a58ef9cecc41f8e257f934c08c5fd72`），实验分支 `exp/fazy-v5030-mux`。目标是降低默认配置的 LUT、ALU 和 FF，保留指令拍数、IRQ 选项、32 位计时器及 27 MHz 时序。构建和测试保留在 `D:/CodexWork/Vex/experiments/fazy-v5030-mux/build/`。未合入正式分支，未上板。

## 结果

CPU 读 Gowin 综合报告 `MuraxV4_syn_rsc.xml` 中的 `system_cpu` 子树。整机读布局布线报告 `MuraxV4.rpt.txt`，频率和余量读 `MuraxV4_tr_content.html`。工具为 Gowin Education 1.9.11.03，器件 GW1NSR-LV4CQN48PC6/I5，布局和布线选项均为 2。基线见 [V5.0.30](../fazy_reports/fazy_v5.0.30.md)，实验详见[测量数据和位流校验值](fazy-v5030-mux.json)。

| 配置 | CPU LUT / ALU / FF | 整机 LUT / ALU / FF | CLS | Fmax MHz | Setup / Hold ns |
|---|---:|---:|---:|---:|---:|
| 默认基线 | 272 / 32 / 59 | 474 / 67 / 189 | 414 | 29.615 | 1.635 / 0.558 |
| 默认实验 | 254 / 32 / 59 | 450 / 67 / 189 | 433 | 28.084 | 0.715 / 0.558 |
| IRQ 基线 | 302 / 32 / 74 | 511 / 67 / 206 | 440 | 27.415 | 0.281 / 0.708 |
| IRQ 实验 | 283 / 32 / 74 | 490 / 67 / 206 | 460 | 27.668 | 0.447 / 0.709 |
| 外部写回基线 | 369 / 32 / 89 | 572 / 67 / 219 | 398 | 33.874 | 7.516 / 0.411 |
| 外部写回实验 | 369 / 32 / 89 | 573 / 67 / 219 | 412 | 35.147 | 4.293 / 0.558 |

- 默认 CPU 少 18 LUT（6.62%），整机少 24 LUT（5.06%）。IRQ CPU 少 19 LUT，整机少 21 LUT。ALU、FF 和 BSRAM（8 块）均不变。默认和 IRQ 仍各用一个 MULTALU36X18，内含两颗 18×18 乘法单元。外部写回保留两块 DSP，生成的 MuraxJtag.v 与基线逐字节一致，板级加载器变化后整机多 1 LUT。
- 默认和 IRQ 的布线网表中 MUX2_LUT5 从 164 增至 180，MUX2_LUT6 保持 24。专用选择器有局部连接要求，节省 LUT 的同时实际占用的 CLS 分别增加 19 和 20。按 LUT 优先推荐本方案，如以 CLS 为首要指标则保留基线。
- 两版的最紧建立路径均从数据 RAM `gowinSp16_1/DO[7]` 到下降沿 RF 写口，默认落在 DI[20]，IRQ 落在 DI[18]。三套构建均生成位流。默认和 IRQ 再用原脚本独立生成的位流，去除时间戳后与筛选构建一致。没有多种子统计、SDF 回标或实板验证。

## 取舍与连接约束

1. EX 保留原移位索引与双拍控制，将 16 位因子按 4 行 × 4 列译码。每位 LUT4 实现 `(行命中 & 列命中) | (数据 & passLo)`。SB 用已经选好的低字节填充第二字节。高半字通过 16 个 MUX2_LUT5 在低半字结果和 RS2[31:16] 之间选择，供乘法器和存储共用。没有新增寄存器、指令等待或因子表。
2. 只改 CPU 时，下一级 RAM 写入选择器的输入来自 MUX2_LUT5 和扫描 FF，Gowin 报 CK3001。将 USER1 捕获和右移的输入选择提取为 `scan_next`，复用其 [30:15] 驱动加载器上半字。任意 `o_wb_cyc` 都会置位 `token_busy`，阻止 `load_read_data`，故整个有效请求期间这 16 位恒等于原寄存器 [31:16]。空闲捕获时写数据允许变化。替换板级加载器时须给 RAM 高半字选择器保留直接 LUT 输入。该连接已从布线网表核对。
3. 对照各版的板级 RTL、约束、工程、构建 TCL、固件和 RF 初始化共 15 个文件，只有 `jtag_user1_word_loader_sync_ip.v` 发生变化。未关闭现有功能，默认越界检查仍关闭。

| 默认版筛选方案 | CPU LUT | 整机 LUT | CLS | Fmax MHz |
|---|---:|---:|---:|---:|
| 原移位译码，复用扫描高半字 | 254 | 452 | 430 | 27.812 |
| 4×4 译码，复用扫描高半字（采用） | 254 | 450 | 433 | 28.084 |
| 4×4 译码，复用扫描位 31 至 1 | 254 | 450 | 434 | 28.470 |
| EX 同时展开 SB 和 SH 的完整写数据 | 255 | 451 | 434 | 29.197 |

同为 450 LUT 的两个方案中，保留低 16 位原连接可以少用 1 CLS，改动也较小。筛选输出目录依次以 `_scan_soc`、`_row_soc`、`_allscan_soc` 和 `_merged_soc` 结尾。仅采用方案进行了完整回归。

## 仿真与性能

| 配置 | CoreMark 周期 | CM/MHz | CM @27 | CM @Fmax | Dhrystone 100 次周期 | DMIPS/MHz | DMIPS @27 | DMIPS @Fmax |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 默认 | 549195 | 1.820847 | 49.16 | 51.14 | 77528 | 0.734124 | 19.82 | 20.62 |
| IRQ | 549195 | 1.820847 | 49.16 | 50.38 | 77528 | 0.734124 | 19.82 | 20.31 |
| 外部写回 | 533376 | 1.874850 | 50.62 | 65.90 | 77528 | 0.734124 | 19.82 | 25.80 |

三套配置的 Verilator 短测与各自基线的 cycles、retired、ex_valid_cycles 和每 MHz 得分逐项一致。CoreMark 退休 250881 条指令，Dhrystone 退休 36213 条。IRQ 跑分时中断输入为低。分数按时钟折算，未达到正式 CoreMark 的 10 秒要求。

- Icarus 定向回归分别通过 17、18 和 15 项。默认和 IRQ 各检查 3840 组因子及 DBus 数据、112640 次双乘法单元 RF 写回，额外 EX 周期均为 36736，和基线相同。
- 三套配置均在真实 USER1 RTL 上跑了程序装载、恢复执行、再暂停读出结果，以及 RAM 首末地址、延迟 ACK 和拒绝帧期间到达 ACK 的测试。新增断言逐拍检查有效写请求上的全部 32 位数据。原测试台使用 32 位 GPIO 端口，与 Fazy 的 1 位端口连接时 Icarus 给出截断或补零提示，输入固定为 0。
- IRQ 额外验证 level、held、edge、fetch_stall。沿用基线的本地混合用例，电平和边沿加取指停顿各通过 200 次中断，其中 61 / 25 次落在第二拍，14 / 3 次覆盖大幅左移写回。日志和补充测试台留在实验 build 目录。
- Yosys 0.71+50 对两套生成的 CPU RTL 分别做了组合等价验证。以 EX 指令、RS2、SHAMT 和 dual18Second 为任意输入，只保留 32 位 `execute_FazyMul_factor` 的组合逻辑，按 LUT4 的 INIT 和 MUX2_LUT5 选择语义建模。`check -assert` 均无问题，`sat -verify -prove trigger 0` 均通过。该检查仅覆盖因子逻辑。
- 同一工具比对基线与实验 USER1 加载器，使用板级默认参数，在 `o_wb_cyc=0` 时屏蔽无效的写数据，其余输出均保留。503 个等价检查点全部通过。验证输入、脚本与日志保留在本地 `build/equiv/`。可在实验根目录执行 `yosys -s build/equiv/loader.ys`、`yosys -s build/equiv/socdsp0.ys` 和 `yosys -s build/equiv/socdsp0_irq.ys` 复查。

## 复现

在本实验提交的空构建目录按 [V5.0.30 构建与回归命令](../fazy_reports/fazy_v5.0.30.md#复现) 执行。沿用版本参数仅用于选择构建目录和测试选项，实际源码由检出的提交决定。JTAG 补充验证使用相同工具链，在工作树根目录执行以下命令。

```powershell
$env:OSS_CAD_SUITE = "$env:LOCALAPPDATA/oss-cad-suite"
$env:GOWIN_IDE = 'C:/Gowin/Gowin_V1.9.11.03_Education_x64/IDE'
$env:PATH = "$env:OSS_CAD_SUITE/bin;$env:OSS_CAD_SUITE/lib;$env:PATH"
$top = 'jtag_user1_word_loader_sync_tb'
$tb = (Resolve-Path tests/jtag/murax_jtag_status8_tb.v).Path
foreach ($config in 'socdsp0', 'socdsp0_irq', 'ext_socdsp0') {
    Push-Location "build/v5030_${config}_soc"
    try {
        foreach ($results in 0,1) {
            & "$env:OSS_CAD_SUITE/bin/iverilog.exe" -g2012 -DSYNTHESIS -DAREA_DSP_REG `
                -DFAZY_NO_BOUNDS -DJTAG_ACK_DURING_DROP -s $top -P "$top.USER2_SCAN_WIDTH=8" `
                -P "$top.USER2_SYS_SYNC=1" -P "$top.RAM_RESULTS=$results" -o "jtag$results.vvp" `
                MuraxJtag.v "$env:GOWIN_IDE/simlib/gw1n/prim_sim.v" `
                rtl/jtag_user1_word_loader_ram.v rtl/jtag_user1_word_loader_sync_ip.v $tb
            if ($LASTEXITCODE) { throw 'JTAG compile failed' }
            & "$env:OSS_CAD_SUITE/bin/vvp.exe" "jtag$results.vvp"
            if ($LASTEXITCODE) { throw 'JTAG simulation failed' }
        }
    } finally { Pop-Location }
}
```
