# AsicNano V6.0.23 下降沿取指实验 · 让 Gowin 自动映射乘法选位

2026-12-28，实验分支 `exp/asic6023-auto-mux`，从 `f10d6f0a` 分出，原 RTL 为 [30d17263](asic6023-iram.md)。本次只改 [FazyDatapath.scala](../../src/fazy/scala/FazyDatapath.scala) 的乘法 RS1 选位。正式分支保持原状。

## 结果与建议

取消人工指定的选择树后，16 个选择端接 VCC 的叶节点全部消失。按原始约束，整机 Fmax 提高 17.94%，整机减少 12 个 CLS。相对[手工指定并排除 16 个 I0 的实现](asic6023-iram-sta.md)，低 0.463 MHz，少 21 个 CLS。建议以自动映射版继续排查时序，避免维护依赖实例编号的例外。27 MHz 仍未收敛。

原设计用 16 个 MUX2_LUT5 将 RS1 的低半部接入专用树，I0 借用写回 LUT，I1 接 RS1，S0 接 VCC。本次移除这些叶节点和上层手工指定的 MUX，改用以下表达式。索引、乘法提前结束、最后一拍处理、移位、Load 写回和取指边沿均保留。

```scala
insert(MUL_BIT) := !drain && input(RS1)(index)
```

布线网表中 `n4376` 这棵树由 16 个 LUT3 和 8、4、2、1 个 MUX2_LUT5 到 MUX2_LUT8 构成。16 个 LUT3 覆盖 RS1[0..31]，由 index[0] 选相邻两位，上层由 index[1..4] 选择。整机 202 个专用 MUX 中没有 S0 接 VCC 或 GND 的实例。旧的写回至乘法选位连接已经消失，无需运行旧版 `iram_sta.py`。

## 布线与时序

Gowin Education 1.9.11.03，GW1NSR-LV4CQN48PC6/I5，布局 2、布线 1。原版与自动版的构建 Tcl、顶层、CST 和 SDC 逐文件 SHA-256 一致。两者均保留原有 JTAG 跨域约束。中间列为上轮重做布局布线的结果，差值包含布局布线影响。

| 整机指标 | 手工，原约束 | 手工，排除 16 个 I0 | 自动，原约束 |
|---|---:|---:|---:|
| Fmax，Gowin HTML，MHz | 14.272 | 17.295 | **16.832** |
| 最差建立余量，ns | −16.514 | −10.391 | −11.186 |
| 建立总负余量，ns | −1937.066 | −1026.462 | −1049.666 |
| 建立违例端点 | 165 | 165 | 165 |
| 最小保持余量，ns | +0.558 | +0.558 | +0.558 |
| 保持违例端点 | 0 | 0 | 0 |
| 前 25 条建立路径经过常选叶节点 I0 | 25 | 0 | 0 |
| 可定位 CPU CLS，含共用 | 255 | 257 | 245 |
| 整机 CLS | 402 | 411 | 390 |

自动版前 25 条建立路径都从指令 RAM bank 1 DO[5]（指令 bit 13）出发，经 `execute_FazyShift_index_0_s3`、RS1[30:31] 对应的 `n4376_s123/I2`、四级动态 MUX 和 `execute_FazySrc_rs`。其中 4 条到 CPU 的 pending 或流水有效位，21 条到计时器。首条经过逻辑运算和分支判断到 `FazyFetch_pending_s1/D`，数据延迟 29.286 ns，下降沿到上升沿的预算为 18.518 ns。

[操作数选择](../../src/fazy/scala/FazyDatapath.scala)中，只有 IS_MUL 有效时 MUL_BIT 才能影响 zeroTerm。[执行译码](../../src/fazy/scala/FazyPipeline.scala)和[分支控制](../../src/fazy/scala/FazyFetch.scala)显示，乘法指令不会同时要求分支比较或发出访存。用 Icarus 在生成的 VexRiscv 中固定 decode_INSTRUCTION，遍历指令 [31:25]、[14:12]、[6:2] 共 32,768 种组合，其余字段为零、低两位为 11。8 种组合使 IS_MUL 有效，与 BRANCH_CTRL 非 INC 或 MEMORY_ENABLE 同时有效的次数为零。这里包含保留编码，仅检查译码互斥。

这支持继续研究特定起终点的功能假路径。静态译码互斥无法证明指令切换期间的所有传播行为。乘法本身也使用这棵树，不能对 index 或整棵树加全局例外。本次未排除这些路径。

## FPGA 资源

CPU 取综合层级 system_cpu，整机取 PNR，专用 MUX 按布线网表实例统计。两列基线均用原约束。

| 资源 | CPU 手工 | CPU 自动 | 变化 | 整机手工 | 整机自动 | 变化 |
|---|---:|---:|---:|---:|---:|---:|
| LUT | 261 | 266 | +5 | 494 | 495 | +1 |
| FF | 55 | 55 | 0 | 182 | 182 | 0 |
| ALU | 32 | 32 | 0 | 67 | 67 | 0 |
| MUX | 200 | 178 | −22 | 224 | 202 | −22 |
| **LUT+ALU+MUX** | **493** | **476** | **−17** | **785** | **764** | **−21** |
| BSRAM | 2 | 2 | 0 | 8 | 8 | 0 |
| DSP | 0 | 0 | 0 | 0 | 0 | 0 |
| CLS | 255 | 245 | −10 | 402 | 390 | −12 |

CPU 专用 MUX2_LUT5/6/7/8 从 150/35/13/2 变为 138/29/10/1。LUT+ALU+MUX 仅为实例数合计。整机 CLS 和 Fmax 由 Gowin 报告。CPU CLS 用 .db 和 .vo 按位置去重，自动版 207 个独占、38 个与外围共用，另有 4 个整机 CLS 无法归属。位置与时序报告交叉核对 127 个实例，含 72 个 CPU 实例。

## 跑分

两版固件和 Verilator 输出 o3_results.json 的 SHA-256 分别一致。CoreMark 仅一次迭代，Dhrystone 仅 100 次。分数按整机 Fmax 折算，未上板，未达到正式计分时长。

| 短测 | 两版周期 | 退休指令 | 每 MHz | 手工 14.272 MHz | 手工加例外 17.295 MHz | 自动 16.832 MHz |
|---|---:|---:|---:|---:|---:|---:|
| CoreMark Zmmul -O3 -flto | 916,607 | 250,881 | 1.090980 | 15.57 | 18.87 | 18.36 |
| Dhrystone，DMIPS | 73,827 | 36,213 | 0.770927 | 11.00 | 13.33 | 12.98 |

## ASIC 等效门数

使用同一份生成 RTL 做 Yosys 0.71+50 和 ABC 映射。Nangate45 以 NAND2_X1、SAED32/28 RVT SS 以 NAND2X0_RVT 归一，四舍五入到整数 GE。两种口径均排除 6 个 SP、GW_JTAG 和 PLLVR，单列另排除 32×32 寄存器堆。未做 ASIC 时序或物理实现。

| 库 | 寄存器堆 | CPU 手工 → 自动 | 整机手工 → 自动 |
|---|---|---:|---:|
| Nangate45 | 单列 | 1842 → 1834 | 3442 → 3435 |
| Nangate45 | 展开 | 15421 → 15473 | 17030 → 17082 |
| SAED32/28 RVT SS | 单列 | 1632 → 1613 | 3081 → 3061 |
| SAED32/28 RVT SS | 展开 | 12577 → 12555 | 14032 → 14010 |

两套库单列均有小幅收益。展开寄存器堆后 Nangate45 增加 52 GE，SAED32/28 减少 22 GE。

## 复现与回归

在本实验根目录执行，固件目录取自同机原实验。生成物保留在 build/asic_v6023_soc，独立回归日志在 build/independent_regression.log。

```powershell
./script/fpga/build.ps1 -SkipArea
$b = 'build/asic_v6023_soc'
Copy-Item -LiteralPath ../asic6023-iram/build/second/firmware_o3 -Destination "$b/" -Recurse
$env:MAKEFLAGS = 'VM_PARALLEL_BUILDS=0'
python -B script/fpga/benchmark.py $b --coremark-o3
./script/fpga/test_shift.ps1
python -B script/asic/nangate45.py $b --tech nangate45
python -B script/asic/nangate45.py $b --tech saed32
python -B ../asic6023-zero/build/cls_audit6023/cls_audit.py "$b/impl/pnr" build/auto_cls.csv
```

独立验证通过 Verilator 定向测试、10 项 RTL/互连/JTAG 测试和 5 项布线后功能仿真，包括 916 次乘法、198 次移位时长检查、902 次布线后反馈和 99 次真实 SP 取指。另用 Icarus 运行 tests/asic/iram_trace_tb.v，对照原版 test.trace 与自动版 auto.trace，去除工具退出信息后 40,716 行完全一致。共 108,978 周期、18,000 条退休指令、6,487 次读、1,219 次写和 15,010 次寄存器写回。布线后功能仿真不验证 27 MHz 建立时间。
