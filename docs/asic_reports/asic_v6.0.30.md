# AsicNano V6.0.30 简化指令译码和减法控制

2026-12-29，正式分支从 `9c204353` 快进到 `801c4e3b`。与 [V6.0.29](asic_v6.0.29.md) 相比，CPU 从 **189 降至 188 CLS**，整机从 **338 降至 335 CLS**。25 MHz 分阶段约束下，布局 2、布线 1 通过建立和保持检查，跑分周期不变。

## 设计改动

[FazyPipeline](../../src/fazy/scala/FazyPipeline.scala) 直接判断访存、整数、跳转和乘法指令，省去两级重编码。减法条件在译码阶段合并，[FazySrc](../../src/fazy/scala/FazyDatapath.scala) 保留乘法与 PC 时隙的加减选择。流水级数、寄存器堆和指令周期不变。

两版组合控制的 SAT 检查表明，访存、寄存器写使能、分支与乘移控制均一致。加减选择仅在本配置不支持的编码上有差异。扩展 SYSTEM 指令时须重新核对掩码。详见[实验对比和验证范围](asic6029-cls.md)。

## FPGA 资源与时序

Gowin Education 1.9.11.03，GW1NSR-LV4CQN48PC6/I5，PC13、IRQ 关闭、32 位计时器、RV32I + Zmmul。统一使用[25 MHz 分阶段约束](../../script/asic/iram_yrx_25.sdc)，布局 2、布线 1。

| 资源，CPU / 整机 | V6.0.29 | V6.0.30 | 变化 |
|---|---:|---:|---:|
| CLS | 189 / 338 | 188 / 335 | −1 / −3 |
| CPU 独占 + 共享 | 167 + 22 | 164 + 24 | −3 独占，+2 共享 |
| LUT | 281 / 508 | 281 / 510 | 0 / +2 |
| FF | 52 / 180 | 52 / 180 | 0 / 0 |
| ALU | 32 / 67 | 32 / 67 | 0 / 0 |
| 专用 MUX | 98 / 122 | 98 / 122 | 0 / 0 |
| LUT+ALU+MUX | 411 / 697 | 411 / 699 | 0 / +2 |
| DSP Core | 0 / 0 | 0 / 0 | 0 / 0 |
| BSRAM | 2 / 8 | 2 / 8 | 0 / 0 |

CPU 综合资源取整机层级 `system_cpu`，专用 MUX 按布线网表统计，整机 CLS 取 Gowin 布线报告。CPU CLS 按[物理位置审计](../../script/asic/cls_audit.py)估算，含共享位置。基线定位 333 / 338，本版定位 330 / 335，均有 5 个位置未分摊。本版与时序报告交叉核对了 172 个实例，其中 CPU 有 120 个。

| 布局 / 布线 | V6.0.29 Fmax MHz | V6.0.30 Fmax MHz | V6.0.30 建立违例数 / TNS ns | V6.0.30 保持余量 ns |
|---|---:|---:|---:|---:|
| 2 / 1 | 25.451 | 25.458 | 0 / 0 | +0.709 |
| 2 / 2 | 25.552 | 25.111 | 1 / −0.029 | +0.708 |

正式工程复测布局 2、布线 1，最紧的建立路径从 `system_source_1_s0/Q` 到指令 RAM 的 `AD[10]`，建立余量 +0.360 ns。布线 2 沿用实验结果，虽报告 Fmax 超过 25 MHz，仍有一条建立违例。其余布局与约束覆盖范围见[时序边界](asic6029-cls.md#时序边界)。

**板级默认 27 MHz 约束未通过。** 保留原 PLL 和板级约束单独构建，CPU / 整机为 195 / 346 CLS，Fmax 17.052 MHz，建立违例 161 条，最差余量 −10.803 ns。该约束将指令 RAM 到执行结果的路径按半周期检查。25 MHz 分阶段约束只用于时序分析，不改变板级时钟。未上板。

## 回归与跑分

正式工作树重新生成的 RTL、寄存器堆初始化文件及 25 MHz 工程输入与实验版逐字节一致。布线网表去掉生成头并统一换行后相同。正式版复测 PC13、布线后 JALR、共享 PC、延迟 Load、10,240 项分支检查和 40,960 项比较与逻辑运算。延迟 Load 覆盖 20 次读、80 个等待周期、22 次写回。

同一份 RTL 的[实验回归](asic6029-cls.md#回归与跑分)记录 21 条 PASS，含 5 项布线后功能仿真。40,716 个随机事件与基线逐行一致。PC22 和 IRQ 配置另做了 RTL 验证。下表沿用实验版的 Verilator 结果。

| Verilator 短测 | V6.0.29 | V6.0.30 |
|---|---:|---:|
| CoreMark Zmmul -O3 周期 / 退休指令 | 916607 / 250881 | 916607 / 250881 |
| CoreMark/MHz | 1.090980 | 1.090980 |
| Dhrystone 100 次周期 / 退休指令 | 73827 / 36213 | 73827 / 36213 |
| DMIPS/MHz | 0.770927 | 0.770927 |
| 25 MHz 折算 CoreMark / DMIPS | 27.27 / 19.27 | 27.27 / 19.27 |
| 布线 1 Fmax 折算 CoreMark / DMIPS | 27.77 / 19.62 | 27.77 / 19.63 |

跑分 JSON 与基线逐字节一致。总分按仿真周期折算。

## ASIC 等效门数

沿用实验版相同 RTL 的映射结果。Yosys 0.71+50 和 ABC 映射，[Nangate45](../asic_nangate45.md) 按 NAND2_X1、[SAED32/28 RVT SS](../asic_saed32.md) 按 NAND2X0_RVT 折算。单列时排除寄存器堆及同步读端口，展开时将其映射为标准单元。两者均排除 6 个 SP、PLLVR、GW_JTAG。未做 ASIC 物理实现。

| GE，CPU / 整机 | V6.0.29 | V6.0.30 | 按整数相减 |
|---|---:|---:|---:|
| Nangate45 单列 | 1667 / 3282 | 1645 / 3259 | −22 / −23 |
| Nangate45 展开 | 15252 / 16867 | 15219 / 16834 | −33 / −33 |
| SAED32/28 单列 | 1557 / 3047 | 1553 / 3043 | −4 / −4 |
| SAED32/28 展开 | 12384 / 13874 | 11640 / 13131 | −744 / −743 |

SAED32/28 展开后 CPU 时序单元仍为 4945 GE。组合映射中 OA21X1_RVT 从 623 降至 55，MUX21X1_RVT 从 1398 增至 1722，MUX41X1_RVT 从 267 增至 471。寄存器堆容量与端口未变。展开口径的大幅变化取决于 ABC 映射，单列结果更能反映此次控制逻辑改动的量级。

## 复现

新建独立的 25 MHz 工程副本，保留构建模板的布局 2、布线 1。默认板级工程和分阶段约束工程分开保存。

~~~powershell
./script/asic/build.ps1 -SkipArea
$b = 'build/asic_v6030_soc'
$d = 'build/asic_v6030_25_soc'
New-Item -ItemType Directory -Path $d -ErrorAction Stop
Copy-Item -Path "$b/MuraxJtag.v*","$b/gw_jtag.v","$b/MuraxV4.8.44.gprj","$b/rtl","$b/firmware" -Destination $d -Recurse
Copy-Item script/asic/iram_yrx_25.sdc "$d/rtl/murax_tangnano4k_jtag.sdc" -Force
$t = [IO.File]::ReadAllText("$pwd/$b/build_gowin.tcl")
[IO.File]::WriteAllText("$pwd/$d/sta.tcl",$t.Replace('run all',"set_option -gen_text_timing_rpt 1`nset_option -gen_sdf 1`nrun all"))
Push-Location $d
try {
  & 'C:/Gowin/Gowin_V1.9.11.03_Education_x64/IDE/bin/gw_sh.exe' sta.tcl
} finally { Pop-Location }
python -B script/asic/cls_audit.py "$d/impl/pnr" "$d/cls_review.csv"
./script/asic/test_pc_width.ps1 -PcWidth 13 -Design $d
~~~

跑分与两套标准单元库映射命令见[构建与测试](../../README.zh.md#构建与测试)。正式版 `MuraxJtag.v` 的 SHA256 为 `32c56a049239e25c1a0c54fb6d44b4f0df4c7a70ea1ebecbf7a96ab0cd972380`。布线网表从首个 `module ` 之后按 LF 规范化的 SHA256 为 `86da41cbce2c88aff7432496526273fd7038ac808ca4553f62bc66e668778203`。
