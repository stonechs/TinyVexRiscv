# AsicNano V6.0.25 可配置 PC 位宽

2026-12-29。基于 V6.0.24 的正式分支 `29ec6c2f`。构建时可选择 6 至 32 位的字节地址，默认 13 位。默认配置生成的 Verilog 与上一版逐字节相同。22 位配置通过 25 MHz 分阶段时序检查，CPU 增加 21 CLS 和 9 FF，整机增加 26 CLS 和 9 FF。

## 构建与验证

在仓库根目录运行。构建脚本保留原有的 27 MHz 板级约束。下方的 25 MHz 结果来自独立的评估工程。

~~~powershell
./script/fpga/build.ps1 -SkipArea
./script/fpga/test_pc_width.ps1

./script/fpga/build.ps1 -PcWidth 22 -SkipArea
./script/fpga/test_pc_width.ps1 -PcWidth 22
./script/fpga/firmware.ps1 -PcWidth 22 -CoreMarkO3
$b = 'build/asic_v6025_pc22_soc'
$env:MAKEFLAGS = 'VM_PARALLEL_BUILDS=0'
python -B script/fpga/benchmark.py $b --coremark-o3
python -B script/asic/nangate45.py $b --tech nangate45
python -B script/asic/nangate45.py $b --tech saed32
~~~

默认输出仍为 `build/asic_v6025_soc`。非默认配置在版本号后加入位宽，22 位且开启中断时为 `build/asic_v6025_pc22_irq_soc`。每个目录只构建一次。可用 `test_pc_width.ps1 -PcWidth 22 -Design <目录>` 单独验证已生成的 RTL。

| PC 位宽 | 可区分的字节地址范围 | 对齐后的 PC 寄存器 |
|---:|---:|---:|
| 12 | 4 KiB | 10 FF |
| 13 | 8 KiB | 11 FF |
| 16 | 64 KiB | 14 FF |
| 22 | 4 MiB | 20 FF |
| 32 | 4 GiB | 30 FF |

PC 按 4 字节对齐。RV32 数据通路、数据地址和寄存器写回仍为 32 位。板上指令 RAM 固定为 8 KiB，使用地址位 12..2。默认关闭越界检查，PC 超过 8 KiB 时重复访问同一物理窗口。若通过底层生成脚本启用 `-BoundsCheck 1`，现在按指令 RAM 容量比较完整地址，越界时返回零和错误标志。小于 13 位时只能直接取到 RAM 的低地址部分，固件须适配可用空间。

## 实现

- [操作数选择器](../../src/fazy/scala/FazyDatapath.scala)按位处理 PC 和 U 型立即数的重叠区域。旧版仅接入第 12 位，22 位时会丢失立即数的 13..21 位。现在 LUI 和 AUIPC 覆盖所有重叠位。取指地址在加法后截断，链接寄存器保留完整的 32 位加法结果。
- 在 Scala 生成时选择可复用的 B 操作数 LUT。13 位时仍用 B[15..23] 给偏移位 3..11 提供零输入。22 位时选择 B[22,23,24,31,0,1]，优先复用分支与 JAL 共用的偏移位 5..10。没有可用配对的位置走普通 PC_DELTA 路径。
- PC 超过 16 位时，右移反馈的源位 1、2、4 直接读取累加器。高半字中与 PC 输入选择重叠的位置也直接读取累加器，缩短写回数据经加法器到取指端的路径。这是生成时的布线选择，无新增流水级或运行时配置寄存器。

## FPGA 资源与时序

Gowin Education 1.9.11.03，GW1NSR-LV4CQN48PC6/I5，IRQ 关闭，32 位计时器，RV32I + Zmmul，布局 2、布线 1。使用相同的 [25 MHz 分阶段约束](../../script/fpga/iram_yrx_25.sdc)。CPU 逻辑取综合层级 system_cpu，专用 MUX 按网表计数，CPU CLS 按[物理位置审计](../../script/fpga/cls_audit.py)估算并包含共享位置。整机 CLS 取布线报告，已经包含 CPU。

| CPU / 整机 | V6.0.24 和 V6.0.25 默认 13 位 | V6.0.25 22 位 | 增量 |
|---|---:|---:|---:|
| **CLS** | **211 / 353** | **232 / 379** | **+21 / +26** |
| LUT | 270 / 497 | 300 / 531 | +30 / +34 |
| FF | 55 / 182 | 64 / 191 | +9 / +9 |
| ALU | 32 / 67 | 32 / 67 | 0 / 0 |
| MUX | 137 / 161 | 131 / 155 | −6 / −6 |
| LUT+ALU+MUX | 439 / 725 | 463 / 753 | +24 / +28 |
| DSP | 0 / 0 | 0 / 0 | 0 / 0 |
| BSRAM | 2 / 8 | 2 / 8 | 0 / 0 |

| 整机，25 MHz 分阶段约束 | 默认 13 位 | 22 位 |
|---|---:|---:|
| Fmax，MHz | 25.028 | 25.096 |
| 建立 / 保持余量，ns | +0.023 / +0.708 | +0.077 / +0.708 |
| 建立 / 保持违例数 | 0 / 0 | 0 / 0 |

仅修正 U 型立即数的 22 位实验版为 234 / 379 CLS、23.545 MHz。最终版少用 2 个 CPU CLS，整机相同。两种最终位宽的 SDF 均追踪到 221 个从指令 RAM 出发的上升沿端点，其中 179 个匹配多周期约束，42 个保留半周期检查。未新增时序例外。

按[时序复现步骤](asic6023-yrx.md#复现)为各位宽分别创建副本，将构建目录替换为本版对应目录，保留模板的 place_option 2、route_option 1。原板级 27 MHz 工程没有使用该分阶段约束，13 位为 213 / 362 CLS、16.756 MHz，22 位为 239 / 386 CLS、17.988 MHz，均有建立违例。PLL 未修改，未做实板验证。

## 仿真与跑分

[参数化测试](../../tests/asic/pc_width_tb.v)覆盖 6 至 32 位全部 27 种配置。每种运行 240 条指令，检查 200 次写回和 120 次重试，覆盖 LUI、AUIPC、JAL、JALR、BEQ、地址截断和链接地址。构建脚本拒绝 5 位和 33 位。默认 13 位通过原有 20 项检查。22 位另通过 916 个乘积、198 项移位时长、4096 组 LUI、4096 组 AUIPC、各 4096 组 BEQ 和 JAL 及 5 项布线后功能仿真。22 位中断测试从 0x00300004 正确返回，开启越界检查时逐位检查了 PC[21:13]。

两版采用相同固件。Verilator 跑分 JSON 逐字节一致。CoreMark 为 Zmmul -O3 短测，Dhrystone 运行 100 次。总分由仿真周期与整机时序频率折算。

| 指标 | 默认 13 位 | 22 位 |
|---|---:|---:|
| CoreMark 周期 / 每 MHz | 916607 / 1.090980 | 916607 / 1.090980 |
| Dhrystone 周期 / DMIPS/MHz | 73827 / 0.770927 | 73827 / 0.770927 |
| 25 MHz CoreMark / DMIPS | 27.27 / 19.27 | 27.27 / 19.27 |
| 各自 Fmax 下 CoreMark / DMIPS | 27.31 / 19.29 | 27.38 / 19.35 |

## ASIC 等效门数

Yosys 和 ABC 使用相同的 Liberty 文件，按 NAND2 单元折算并四舍五入取整数。单列时排除寄存器堆，展开时以标准单元实现。两种口径均排除 6 个 SP、PLLVR 和 GW_JTAG，未进行 ASIC 物理实现。默认版复用已核对 RTL 一致的[第五轮数据](asic6023-cls5.md)，22 位以本次布线对应的 RTL 重新综合。

| GE，CPU / 整机 | 默认 13 位 | 22 位 |
|---|---:|---:|
| Nangate45 单列 | 1788 / 3394 | 1904 / 3530 |
| Nangate45 展开 | 15381 / 16987 | 15557 / 17189 |
| SAED32/28 RVT SS 单列 | 1673 / 3157 | 1762 / 3236 |
| SAED32/28 RVT SS 展开 | 12247 / 13733 | 12653 / 14126 |
