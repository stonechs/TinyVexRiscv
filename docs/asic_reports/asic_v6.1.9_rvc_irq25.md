# AsicNano V6.1.9 RVC + IRQ 取指与中断返回时序

2027-01-02 · Tang Nano 4K · GW1NSR-LV4CQN48PC6/I5 · Gowin Education 1.9.11.03

**RVC + IRQ 在 25 MHz 约束下通过建立和保持检查。** 布线报告 Fmax 为 25.014 MHz，最差建立裕量只有 12 ps。板上 PLL 仍输出 20 MHz，固件计时未改。未下载位流，未验证实板 25 MHz。

实验分支 `exp/asic619-rvcirq25` 从 `1d7fd22f` 创建。该提交包括无中断 RVC 的 25 MHz 分析入口。这里单独使用 V6.1.9 的 PC13、state6、RVC D、IRQ 工程，不能套用无中断的 S36 布局。正式树的板级 20 MHz 配置尚未随基线提交。实验保留构建输入和报告，未改动正式分支。

## 修改与验证边界

原来的 `irqLeave` 先解压再比较 `decode_INSTRUCTION == 32'h30200073`。这使部分解压逻辑进入寄存器堆读使能路径。现在直接看指令 RAM 的两个半字。PC[1] 为 0 时比较 `0x30200073`，为 1 时比较 `0x00733020`。原有中断状态及执行条件保留，乘移状态、ALU、访存、半字进位和流水周期不变。

选择 `-AutoStaRvcIrqMHz` 才会对工程副本中的一个比较式做替换。Yosys SAT 以原始 CPU 中的实际解压逻辑为参照，放开 PC 输入和指令响应，证明新旧返回判断的异或恒为 0。两种半字顺序和压缩输入均覆盖。这是局部组合等价证明。没有修改 Scala、普通构建、ASIC 路径或其他时序配置。

重新综合副本后，沿用 RVI 的 `auto_proof.py` 生成阶段、PC 和译码证明。取指选择了 87 个经过引脚，保留 1,270 个候选。译码选择 17 个，保留 550 个。这些数字是引脚数，不能当作路径数。只对证明覆盖的取指组合排除建立检查，译码按证明设置配对的建立和保持多周期约束。14 条时序命令都生效。没有手工添加假路径，也没有沿用原工程的 34.5 ns 放宽。

布局把 ALU 低位、PC 选择与低半字进位靠近，两个 RF 块放在 4、3，指令 RAM 依次放在 6、5、7、8，数据 RAM 放在 1、2。最终交换 `lowRow_7_s4` 和 `lowRow_10_s3` 在 R9C21 内的位置。保留原进位表达式，试验的分组进位没有进入选定版本。固定 1,005 个显式位置，重建后检查全部 1,139 个位置和网表。器件、映射或实例发生变化时必须重新核查布局。

## 25 MHz 布线对照

各行采用自动 SAT、place 2、route 1。首条建立路径和系统时钟网的最差裕量有时不同，验收同时要求两者非负且全部端点无违例。

| 方案 | Fmax MHz | sys_clk 最差 ns | 首条建立 ns | 首条保持 ns | 建立 / 保持违例 |
|---|---:|---:|---:|---:|---:|
| 原始 RVC + IRQ | 19.804 | −5.373 | −5.246 | +0.558 | 29 / 0 |
| 原始逻辑，仅调整布局 | 23.754 | −0.960 | −1.049 | +0.561 | 22 / 0 |
| 直接判断 MRET，调整 ALU 和取指位置 | 25.209 | −0.122 | +0.166 | +0.563 | 1 / 0 |
| 调整低半字起始进位位置 | 24.945 | −0.044 | −0.044 | +0.563 | 2 / 0 |
| **最终布局，完整重建** | **25.014** | **+0.012** | **+0.012** | **+0.563** | **0 / 0** |

最终首条建立路径从 `execute_FazyShift_state_5_s1/Q` 经 PC 加法控制、`useA`、`wideMux_35`、加法器低位、PC[3]、低半字进位，到指令 RAM bank 0 的 `AD[13]`。上升沿至下降沿仍按 20 ns 检查。报告没有证明这条路径可豁免。复验的布线网表与新逻辑参考工程一致，去注释后的位流和最终布局初筛一致。

## FPGA 资源

| 版本与层级 | LUT | FF | ALU | 专用 MUX | LUT+ALU+MUX | CLS | BSRAM | DSP |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 原 CPU | 550 | 66 | 32 | 99 | 681 | 362 | 2 | 0 |
| 新 CPU | 502 | 66 | 32 | 99 | 633 | 327 | 2 | 0 |
| 原整机 | 802 | 193 | 67 | 123 | 992 | 501 | 8 | 0 |
| 新整机 | 748 | 193 | 67 | 123 | 938 | 469 | 8 | 0 |

CPU 取自整机内的 CPU 层级，CLS 含共用部分。CPU 独占 / 共用由 295 / 67 变成 274 / 53。整机采用 Gowin 汇总，优化前后各有 4 / 2 个 CLS 无法从实例直接归属。FF 为逻辑 FF，另有 1 个 I/O FF。LUT+ALU+MUX 为分类计数之和，不能换算成物理 CLS。

## 功能与跑分

Icarus `irq_state6_tb` 验证移位、MULH、高位 EPC、GPIO 和跨字 MRET，两次进入中断并返回。Verilator 用相同的 RVC Zmmul 固件运行，跑分时 IRQ 未触发。两项周期数均与无中断 RVC 相同，20 MHz 数值为按频率折算。

| 固件 | 周期 | 退休指令 | 其中压缩指令 | 每 MHz | 20 MHz 折算 |
|---|---:|---:|---:|---:|---:|
| CoreMark -O3 | 700,598 | 250,881 | 111,187 | 1.427352 | 28.55 |
| Dhrystone 100 次 | 73,826 | 36,213 | 23,044 | 0.770937 DMIPS | 15.42 DMIPS |

## 复现

本轮使用的正式工作树构建目录在复验期间已不可用。用 `../asic619-autosta/build/base/asic_v619_rvc_d_irq_soc` 保留的工程恢复系统周期至 50 ns，并补入与原工程一致的 RF 初始化文件。重新运行 `gw_sh.exe build_gowin.tcl` 后的原始布线逻辑与既有自动时序基线一致。原始 MuraxJtag.v 的 SHA-256 为 `604ea76d5240a4cd34afb637152dcace10907e5552b6ef0b5cc7037fb36da70c`。历史 25 MHz 对照使用 [自动时序实验](asic_v6.1.9_autosta.md) 中的结果。新报告的 `original` 字段记录源工程 20 MHz、原始约束，不用于上表的同频对比。

从本实验工作树运行，输出目录必须是新目录。保留的验收工程位于 `build/verified/asic_v619_rvc_d_irq_soc`。

```powershell
$root = 'build/reference'
$name = 'asic_v619_rvc_d_irq_soc'
$out = "build/recheck/$name"
./script/fpga/build.ps1 -AutoStaSource "$root/$name" -AutoStaOutput $out -AutoStaRvcIrqMHz 25
python -B tests/asic/auto_sta_test.py $root $out
python -B script/fpga/cls_audit.py "$out/impl/pnr" "$out/cls.csv"
$tb = (Resolve-Path tests/asic/irq_state6_tb.v).Path
$prim = 'C:/Gowin/Gowin_V1.9.11.03_Education_x64/IDE/simlib/gw1n/prim_sim.v'
Push-Location $out
iverilog -g2012 -DSYNTHESIS -DRVC_TEST -s irq_state6_tb -o irq.vvp MuraxJtag.v $prim $tb
vvp irq.vvp
Pop-Location
```

测试需要 OSS CAD Suite 的 Yosys、Z3、Icarus 和 Gowin。跑分使用 `benchmark_ram_tb.v`、`-DSYNTHESIS -DASIC_PROFILE -DASIC_FIXED_PHASE` 和 `prepare_split4k.py`，另加压缩指令和 IRQ 计数。布局和自动约束只供分析。TA1123 是 25 MHz 分析时钟与 20 MHz PLL 输出不同的提示。
