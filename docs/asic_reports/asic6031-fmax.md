# AsicNano V6.0.31 关键路径核查与 27 MHz 实验

2026-12-29。基线为 [asic-v6.0.31](asic_v6.0.31.md)（`c69ff35d`），实验分支 `exp/asic6031-fmax`。保留六种移位加速、Zmmul、PC13、IRQ 关闭、32 位计时器和板级 PLL。Gowin Education 1.9.11.03，GW1NSR-LV4CQN48PC6/I5。**分阶段 27 MHz 约束下两种布线通过，未上板。**

## 原始路径能否传播

原版布局 2、布线 1 的 25 MHz 报告中，建立违例端点共 14 个。建立路径表列出的 25 条中有 10 条余量为负，全部经过 `wideMux_54/I1`。5 条从取指响应有效位出发，5 条从数据读请求标志出发。最差一条数据延迟 25.365 ns，半周期预算 20 ns，建立余量 −5.784 ns。

~~~text
instructionRspValid/Q（下降沿）
  → memory_FazyDBus_bottom_0_s2 → selectUpper
  → gowinLut_2（写回位 10）→ wideMux_54/I1
  → wideMux_56 → ALU[9..30] → 分支判零
  → FazyPipeline_topOrRedirect/D（上升沿）
~~~

原网表的 `wideMux_33_S0_s0` 是 INIT 为 0x4 的 LUT2，I1 为 running。running 为 0 时选择信号必为 0，`wideMux_54` 只传 I0。这个选择信号随指令和周期变化。

| 时刻 | 处理器状态 | 反馈通路 |
|---|---|---|
| 下降沿接受取指 | EX 空闲，响应有效位置 1，IRAM 输出更新 | running=0 |
| 随后上升沿 | 新指令可以进入 EX，尚未执行串行首拍 | running=0 |
| 下一下降沿 | 响应有效位清零，EX 有效时不取下一条指令 | running=0 |
| 再下一上升沿及后续迭代 | 若乘移还需继续，running 才置 1 | 取指响应已为 0，IRAM 保持 |
| 完成、重定向或取指重试 | 反馈退出后才可重启取指 | running=0 |

例如，Load 后接长右移，接受新指令的下降沿同时提交 Load。右移进入 EX 后还需首拍初始化，直到后续迭代才选择反馈。若 Load 等待响应，取指会被禁止。分支或 JALR 目标取指被拒时，IRAM 也不会换字。

另一组路径为 `readPending/Q → APB 读选择 → 字节与符号扩展 → wideMux_54/I1 → ALU → IRAM 地址`。板级 readPending 在接受读命令后的一个周期有效。Load 与串行迭代不能同时占用 EX，且下一条指令不能跳过首拍。该标志的翻转不能经右移反馈改变采样地址。实际的 Load 数据到寄存器堆写口、取指响应到译码等检查必须保留。

[控制状态枚举](../../tests/asic/feedback_guard.py)从复位出发，将访存等待、串行继续、取指许可和冲刷作为可变条件，检查 10 个可达抽象状态、29 种转换。[RTL 轨迹检查](../../tests/asic/iram_trace_tb.v)在 104,957 拍中记录响应置位 18,001 次、清零 18,000 次、串行运行 42,693 拍，以及按板级协议推导的 readPending 翻转 12,974 次，没有触发互斥断言。

**结论限于已展开的这 10 条路径及同步采样模型。** 另外 4 个违例端点没有在这张表中展开，不能据此判为假路径。高扇出表中原版 sys_clk 最差余量为 −7.804 ns，比路径表首行更差。本次没有按起点或终点批量排除路径，也没有新增时序例外。

## RTL 改动

1. [写回与停顿](../../src/fazy/scala/FazyPipeline.scala)拆开。下降沿写回按保持的指令选择 Load 数据，MEM 停顿仍使用 `isLoad && !committed`，避免新取指反过来阻塞旧指令退休。
2. [PC13 的移位反馈](../../src/fazy/scala/FazyDatapath.scala)在加法器低 13 位直取累加器相邻位。高位保留写回 LUT 复用。原 `wideMux_54/I1` 现在连接 `FazyPipeline_upper[8]`，对应累加器位 10。Load 符号扩展不再通过这条路径进入取指地址。
3. 乘法选位方向仍取乘法类型。移位只有在反向执行时才消费选位结果，这时索引方向由指令位 14 直接决定，省去等待 RS2 移位量比较的时间。
4. 移位 16 位时两种方向都用 16 次迭代，改为 16 至 31 位走反向。方向由移位量最高位判定。反向计数从 30 到 N−1，N=16 时必须在 count=15 结束，因此继续条件同时检查 count[4]。六条移位的 EX 周期仍为 1 + min(N, 32−N)。

## 同条件时序对比

Fmax 取 Gowin HTML 报告，余量列为建立和保持路径表的首行。是否通过还核对总违例端点数。27 MHz 分阶段约束只将[25 MHz 模板](../../script/asic/iram_yrx_25.sdc)的两个 40 ns 主时钟周期改成 37.037 ns，未改变 PLL、JTAG 和例外规则。下表均为布局 2。

| 版本 / 目录 | 约束 MHz | 布线 | Fmax MHz | 建立 / 保持余量 ns | 建立 / 保持违例数 | CPU / 整机 CLS |
|---|---:|---:|---:|---:|---:|---:|
| V6.0.31 Cmerge21 | 25 | 1 | 19.391 | −5.784 / +0.709 | 14 / 0 | 201 / 348 |
| 优化 tie21 | 25 | 1 | 25.771 | +0.599 / +0.708 | 0 / 0 | 203 / 357 |
| V6.0.31 orig27 | 27 | 1 | 19.463 | −7.171 / +0.565 | 41 / 0 | 199 / 345 |
| 优化 tie27 | 27 | 1 | **27.049** | +0.034 / +0.709 | **0 / 0** | 201 / 354 |
| 优化 tie27r2 | 27 | 2 | **27.191** | +0.130 / +0.708 | **0 / 0** | 201 / 354 |

27 MHz 两次布线的高扇出表 sys_clk 最差余量分别为 +0.028 和 +0.118 ns。布线 1 目前最紧的已列路径从 EX 有效位经 RS2 门控、偏移选择和 ALU 到 IRAM 的 AD[12]，数据延迟 18.460 ns。PC 计算确有半周期要求。具体路径中 `gowinLut_67` 计算 `upperFill && !pcAdd`，下游 `wideMux_53` 在 pcAdd=1 时才选偏移，稳态下互斥。EX 切换同时改变 pcAdd，仍按半周期检查，未对这条路径放宽约束。

在中间方案 opt27 中，移位 16 位仍按原方向执行。Gowin 虽报告 29.026 MHz，仍有 3 个建立违例端点，不能用作达标频率。另一方案 pc15 将 PC 偏移与 B[15..23] 配对，布线 1 达 27.355 MHz，布线 2 有 6 个建立违例，保留原 B[14..22] 配对。

原有约束按 SDF 核查。32 个 IRAM 输出可达 186 个上升沿端点，多周期覆盖 144 个，10 个寄存器堆地址和 32 个加载器端点仍按半周期检查。64 个寄存器堆输出可达 55 个地址和 PC 引脚。两种 27 MHz 布线中，6 个乘移状态输出经 rs 节点到这些引脚的路径均经过 rs_s0/F。EX 无效时 rs_s3（0x8）输出 0，rs_s0（0x0B00）随之输出 0。该检查限当前网表。旧的 SP 到 IRAM 地址最大延迟规则已无匹配路径。

**板级默认 SDC 单独复测。** 不使用分阶段约束时，优化版为 208 / 359 CLS，Fmax 14.028 MHz，建立违例 162 个，最差 −17.124 ns。此时 IRAM DO 到执行结果按半周期检查。默认构建入口保持原配置。以上为静态时序分析及功能仿真，未验证实板频率。

## FPGA 资源

同为 27 MHz 分阶段约束、布局 2 布线 1。CPU 原语取整机综合层级 system_cpu，专用 MUX 来自布线网表。CPU CLS 按[物理位置](../../script/asic/cls_audit.py)估算，包含共享。整机 CLS 取 Gowin 报告。两版各有 5 个位置未分摊。

| CPU / 整机 | V6.0.31 | 优化版 | 变化 |
|---|---:|---:|---:|
| CLS | 199 / 345 | 201 / 354 | +2 / +9 |
| CPU 独占 + 共享 | 175 + 24 | 180 + 21 | +5 独占，−3 共享 |
| LUT | 292 / 517 | 294 / 521 | +2 / +4 |
| FF | 52 / 180 | 52 / 180 | 0 / 0 |
| ALU | 32 / 67 | 32 / 67 | 0 / 0 |
| 专用 MUX | 98 / 122 | 98 / 122 | 0 / 0 |
| LUT+ALU+MUX | 422 / 706 | 424 / 710 | +2 / +4 |
| DSP Core | 0 / 0 | 0 / 0 | 0 / 0 |
| BSRAM | 2 / 8 | 2 / 8 | 0 / 0 |

## 回归与跑分

完整回归 21 条 PASS，包括 198 项移位周期、916 个乘积、20 次延迟读取和 1,094 次布线后反馈与写回检查。两种布线均通过 PC13 和布线后 JALR。随机程序退休 18,000 条指令，40,716 个事件及总周期与基线相同。

| Verilator 短测 | V6.0.31 | 优化版 |
|---|---:|---:|
| CoreMark Zmmul -O3 周期 / 退休 | 700599 / 250881 | 700599 / 250881 |
| CoreMark/MHz | 1.427350 | 1.427350 |
| Dhrystone 100 次周期 / 退休 | 73827 / 36213 | 73827 / 36213 |
| DMIPS/MHz | 0.770927 | 0.770927 |
| 按各自 27 MHz 约束布线 1 的报告 Fmax 折算 CoreMark / DMIPS | 27.78 / 15.00 | 38.61 / 20.85 |
| 按通过的 27 MHz 折算 CoreMark / DMIPS | 未通过 | 38.54 / 20.82 |

跑分 JSON 逐字节相同，总分为仿真周期折算。原版存在建立违例，其 Fmax 折算只供参考。

## ASIC 等效门数

两版按相同 Yosys + ABC 流程映射。Nangate45 以 NAND2_X1 为基准，SAED32/28 RVT SS 以 NAND2X0_RVT 为基准。RF 单列排除寄存器堆及同步读端口，展开时按标准单元计入。均排除 6 个 SP、PLLVR、GW_JTAG。未做 ASIC 物理时序验证。

| GE，CPU / 整机 | V6.0.31 | 优化版 |
|---|---:|---:|
| Nangate45 单列 RF | 1683 / 3298 | 1686 / 3300 |
| Nangate45 展开 RF | 15296 / 16910 | 15252 / 16866 |
| SAED32/28 单列 RF | 1570 / 3060 | 1585 / 3076 |
| SAED32/28 展开 RF | 12044 / 13535 | 12250 / 13741 |

## 复现

在新的构建目录运行下列命令。`-Phased27` 仅用于 PC13、IRQ 关闭的配置，单独生成工程，检查主时钟和建立、保持违例总数。固件使用基线相同的 `firmware_o3` 文件。

~~~powershell
./script/asic/build.ps1 -Phased27 -SkipArea
$d = 'build/asic_v6031_27_soc'
python -B script/asic/cls_audit.py "$d/impl/pnr" "$d/cls_review.csv"
python -B tests/asic/feedback_guard.py
./script/asic/test_pc_width.ps1 -PcWidth 13 -Design $d
./script/asic/firmware.ps1 -CoreMarkO3
Copy-Item 'build/asic_v6031_soc/firmware_o3' -Destination $d -Recurse -Force
python -B script/asic/benchmark.py $d --coremark-o3
./script/asic/test_shift.ps1 -Design $d
python -B script/asic/nangate45.py $d --tech nangate45
python -B script/asic/nangate45.py $d --tech saed32
~~~

在工程目录运行 Icarus 时可加入 `-DCHECK_FEEDBACK`，使用 `-g2012 -DSYNTHESIS -s iram_trace_tb` 编译 `MuraxJtag.v`、Gowin 的 `simlib/gw1n/prim_sim.v` 和 `tests/asic/iram_trace_tb.v`。优化版 RTL SHA256 为 `bd76289501d2638a74eac3f9ae78ec0217013abdc75dfa8d97bace3cfd884b0b`。
