# AsicNano V6.0.31 写回 LUT 复用与时序例外

2026-12-29。在 `exp/asic6031-reuse` 从[绕行版](asic6031-fmax.md) `387c8577` 恢复 `asic-v6.0.31` 的 [viaWriteback](../../src/fazy/scala/FazyDatapath.scala)，保留 Load 写回与停顿分离、提前选位和 16 位反向移位。Gowin Education 1.9.11.03，GW1NSR-LV4CQN48PC6/I5，PC13，IRQ 关闭，32 位计时器。本轮以 27 MHz 为目标，初步建议保留绕行版。后续改为按 25 MHz 验收，[V6.0.32](asic_v6.0.32.md) 固定布局后通过，采用复用方案。复用版在分阶段约束下能通过 25 MHz，测试的 27 MHz 方案均未通过。未修改公共 SDC，未上板。

## 例外边界

在本次布线网表中，`wideMux_54/I1` 连接 `gowinLut_2/F`，写回位 10 的普通结果输入连接 `FazyPipeline_upper[8]`。S0 由 `wideMux_33_S0_s0` 驱动，LUT2 的 INIT 为 0x8，I1 为 running。running 为 0 时 S0 必为 0。串行运行时当前指令保持，Load 和 SLT 均不成立，写回传递累加器。原版 INIT 为 0x4，此处有一输入极性改变，门控关系仍成立。

从 I1 反查 SDF 组合连接，保留译码优化后 `instructionRspValid` 已不在扇入中。仅对实际可达的 readPending 追加下列 setup 约束，保留 hold、寄存器堆写入和真实累加器反馈。Gowin 的时序例外表显示 Actived。

~~~tcl
set_false_path -setup -from [get_pins {murax/system_readPending_s0/Q}] -through [get_pins {murax/system_cpu/wideMux_54/I1}]
~~~

未追加规则时 27 MHz 详细表的 11 条负余量路径中，8 条由 readPending 经 `wideMux_51/I1`、ALU 位 8 起的进位链到 IRAM，3 条来自 EX_valid。只追加上述规则后，首条改由 `system_source_1_s0/Q` 经 tickRead、字节和符号扩展、同一个 `wideMux_51/I1` 到 IRAM。仅切断 bit10 未覆盖这个相邻的 bit9。不能直接将整个反馈输入排除。

## 布线结果

布局 2，布线 1。CLS 顺序为 CPU / 整机，CPU 按物理位置统计并计入共享。频率取 HTML，最差建立余量取高扇出表 sys_clk，违例取总端点数。所有行保持违例为 0。25 MHz 仅为 STA 目标，板上 PLL 仍为 27 MHz。

| 构建 | 约束 MHz | CLS | Fmax MHz | 最差建立 ns | 建立违例 |
|---|---:|---:|---:|---:|---:|
| 上轮绕行 tie27 | 27 | 201 / 354 | 27.049 | +0.028 | 0 |
| 复用，无新增例外 | 27 | 201 / 350 | 26.009 | −1.210 | 15 |
| bit10，仅上述规则 | 27 | 201 / 350 | 25.863 | −1.029 | 10 |
| bit9，仅 readPending 经 51/I1 | 27 | 201 / 350 | 25.807 | −0.919 | 10 |
| adFull21，扩展诊断 | 27 | 198 / 351 | 27.196 | −0.280 | 1 |
| adPcFive21，扩展诊断 | 27 | 196 / 344 | 27.352 | −0.837 | 4 |
| 上轮绕行 tie21 | 25 | 203 / 357 | 25.771 | +0.115 | 0 |
| 复用，无新增例外 | 25 | 201 / 350 | 25.050 | +0.040 | 0 |
| 复用，仅 bit10 | 25 | 201 / 350 | 25.050 | +0.040 | 0 |

扩展诊断仅用于定位瓶颈。起点限定 readPending、两个 source 位、计时器 counter 和数据 SP 输出。adFull21 经过 11 个写回反馈 I1（33、34、36、39、42、45、48、51、54、57、60），终点限 IRAM 地址。adPcFive21 只经后五个 I1，终点为 IRAM 地址和 PC 基址 D。二者均不含累加器起点。取指提交要求 EX 空闲且 running 为 0。未把这些实验例外作为发布约束。adFull21 的高扇出表中 useA 仍有 −0.280 ns，未放宽该路径。adPcFive21 换布线 0、2 后分别有 50、29 个建立违例。

每次重新布局布线，数字包含布线差异。29 组完成的对照中，生成的 RTL 及去掉文件头的逻辑网表均逐字相同，新增例外全部核对 Actived。另一个 ad2 扩展诊断在布线超过 220 秒，无结果，未计入。两组 25 MHz 复用版的 .db 文件 SHA256 相同。详见实验工作树 `build/reuse-results.csv`。

## 资源与验证

绕行与复用两版 CPU / 整机均为 294 / 521 LUT、52 / 180 FF、32 / 67 ALU、98 / 122 专用 MUX、424 / 710 LUT+ALU+MUX、0 / 0 DSP Core、2 / 8 BSRAM。恢复复用没有减少 LUT。原始 V6.0.31 为 292 / 517 LUT，不能将差额归因于绕行一项。

21 项仿真回归、PC13、布线后 JALR 和 1,094 次反馈检查通过。随机仿真 104,957 拍，40,716 个事件与原始版一致。控制枚举 10 状态、29 转换。Zmmul CoreMark -O3 700599 拍，1.427350/MHz。Dhrystone 100 次 73827 拍，0.770927 DMIPS/MHz。与绕行版相同。复用版按 25 MHz 折算 35.68 CoreMark、19.27 DMIPS，按 25.050 MHz 报告值折算 35.76、19.31。绕行版按通过的 27 MHz 折算 38.54、20.82。均为仿真短测。

Yosys + ABC，同一套 Liberty 与外围输入，GE 为 CPU / 整机。按 NAND2_X1 和 NAND2X0_RVT 归一化。两种口径都排除 6 SP、GW_JTAG、PLLVR，单列 RF 还排除寄存器堆。

| 工艺与口径 | 绕行 | 复用 |
|---|---:|---:|
| Nangate45 单列 RF | 1686 / 3300 | 1688 / 3302 |
| Nangate45 展开 RF | 15252 / 16866 | 15277 / 16892 |
| SAED32/28 RVT SS 单列 RF | 1585 / 3076 | 1576 / 3067 |
| SAED32/28 RVT SS 展开 RF | 12250 / 13741 | 12057 / 13548 |

## 复现

独立工作树运行 `./script/asic/build.ps1 -Phased27 -SkipArea`。生成 RTL SHA256 为 `e808e344cd8d1f293e728087d5632d6de0f3ad937da3fd9e7ca540543d257689`。原入口因 27 MHz 违例报错，保留生成工程。复制工程的输入文件到新目录，在副本 rtl/murax_tangnano4k_jtag.sdc 末尾追加上方单条命令，从副本运行 `gw_sh.exe build_gowin.tcl`。25 MHz 副本只将两个 37.037 ns 改为 40.000 ns。重新映射须再次确认实例编号、连线、控制条件与生效状态。
