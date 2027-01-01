# AsicNano V6.0.31 六种反向移位

2026-12-29。基于 [V6.0.30](asic_v6.0.30.md) 的 `21425bd7` 合入[方案 C](asic6030-rev.md)。SLL、SRL、SRA 及对应的立即数指令均在移位量超过 16 时反向执行。**功能回归通过，25 MHz 时序未通过。**

## 数据通路

[移位器](../../src/fazy/scala/FazyDatapath.scala)在首拍复用乘法器的 RS1 选位器和 5 位计数器，随后从相反方向移入需要保留的 32−N 位。[流水控制](../../src/fazy/scala/FazyPipeline.scala)复用原有最高位暂存寄存器。算术右移负数时，通过 ALU 的反相输入将累加器初始化为全 1，并在 PC 计算阶段禁止该控制，以保护复位后的第一次取指。

无外部停顿时，EX 周期为 1 + min(N, 32−N)，另有 1 拍 MEM。移位 16 位用 17 拍 EX，移位 31 位用 2 拍 EX。乘法仍为 8、16、32 或 33 拍 EX。正式版移除了 A、B 的实验选择开关。

## FPGA 资源与时序

Gowin Education 1.9.11.03，GW1NSR-LV4CQN48PC6/I5，PC13、IRQ 关闭、32 位计时器，沿用 [25 MHz 分阶段约束](../../script/fpga/iram_yrx_25.sdc)。CPU 统计取整机层级和布线后的物理位置，CLS 估算包含共享位置。整机 CLS 取 Gowin 报告。

| 资源，CPU / 整机 | V6.0.30 | V6.0.31 | 变化 |
|---|---:|---:|---:|
| CLS | 188 / 335 | 201 / 348 | +13 / +13 |
| CPU 独占 + 共享 | 164 + 24 | 171 + 30 | +7 / +6 |
| LUT | 281 / 510 | 292 / 517 | +11 / +7 |
| FF | 52 / 180 | 52 / 180 | 0 / 0 |
| ALU | 32 / 67 | 32 / 67 | 0 / 0 |
| 专用 MUX | 98 / 122 | 98 / 122 | 0 / 0 |
| LUT+ALU+MUX | 411 / 699 | 422 / 706 | +11 / +7 |
| DSP Core | 0 / 0 | 0 / 0 | 0 / 0 |
| BSRAM | 2 / 8 | 2 / 8 | 0 / 0 |

| 布局 / 布线 | V6.0.30 Fmax MHz | V6.0.31 Fmax MHz | 建立违例数 | 最差建立 / 保持余量 ns |
|---|---:|---:|---:|---:|
| 2 / 1 | 25.458 | 19.391 | 14 | −5.784 / +0.709 |
| 2 / 2 | 25.111 | 18.516 | 52 | −7.003 / +0.709 |

布线 1 最长路径从 instructionRspValid 下降沿寄存器经 Load 写回、移位反馈、ALU 和分支判零，到 topOrRedirect 上升沿寄存器，数据延迟 25.365 ns。稳定指令编码下 Load 和条件分支互斥。尚未证明所有取指切换和停顿下都可安全排除，未增加假路径约束。两次布线的保持检查均通过。没有更改板级 27 MHz 时钟，未做实板验证。

## 功能回归和跑分

Yosys 结构检查、PC13 和布线后 JALR 通过。完整回归包含移位时长、916 个乘法结果、延迟访存、PC 和 1,094 次布线后反馈及写回检查。随机程序运行 104,957 拍，退休 18,000 条指令。40,716 条退休、访存和寄存器写回事件与基线一致。

| Verilator 短测 | V6.0.30 | V6.0.31 |
|---|---:|---:|
| CoreMark Zmmul -O3 周期 / 退休 | 916607 / 250881 | 700599 / 250881 |
| CoreMark/MHz | 1.090980 | 1.427350 |
| Dhrystone 100 次周期 / 退休 | 73827 / 36213 | 73827 / 36213 |
| DMIPS/MHz | 0.770927 | 0.770927 |
| 按各自布线 1 Fmax 折算 CoreMark / DMIPS | 27.77 / 19.63 | 27.68 / 14.95 |

相同固件下每 MHz 的 CoreMark 提升 30.83%。按各自报告频率折算后，整机 CoreMark 略低于前版。折算值未经硬件确认。

## ASIC 等效门数

| GE，CPU / 整机 | V6.0.30 | V6.0.31 |
|---|---:|---:|
| Nangate45 单列 RF | 1645 / 3259 | 1683 / 3298 |
| Nangate45 展开 RF | 15219 / 16834 | 15296 / 16910 |
| SAED32/28 RVT SS 单列 RF | 1553 / 3043 | 1570 / 3060 |
| SAED32/28 RVT SS 展开 RF | 11640 / 13131 | 12044 / 13535 |

Yosys 0.71+50 与 ABC 映射。两库分别按 NAND2_X1 和 NAND2X0_RVT 归一化。单列 RF 排除 32×32 寄存器堆，展开 RF 将其映射为标准单元。两种口径均排除 6 个 SP、GW_JTAG 和 PLLVR。

## 复现

新建独立的 25 MHz 工程副本，保留构建模板的布局 2、布线 1。默认板级工程和分阶段约束工程分开保存。

~~~powershell
./script/fpga/build.ps1 -SkipArea
./script/fpga/firmware.ps1 -CoreMarkO3
$b = 'build/asic_v6031_soc'
$d = 'build/asic_v6031_25_soc'
New-Item -ItemType Directory -Path $d -ErrorAction Stop
Copy-Item -Path "$b/MuraxJtag.v*","$b/gw_jtag.v","$b/MuraxV4.8.44.gprj","$b/rtl","$b/firmware","$b/firmware_o3" -Destination $d -Recurse
Copy-Item script/fpga/iram_yrx_25.sdc "$d/rtl/murax_tangnano4k_jtag.sdc" -Force
$t = [IO.File]::ReadAllText("$pwd/$b/build_gowin.tcl")
[IO.File]::WriteAllText("$pwd/$d/sta.tcl",$t.Replace('run all',"set_option -gen_text_timing_rpt 1`nset_option -gen_sdf 1`nrun all"))
Push-Location $d
try {
  & 'C:/Gowin/Gowin_V1.9.11.03_Education_x64/IDE/bin/gw_sh.exe' sta.tcl
} finally { Pop-Location }
python -B script/fpga/cls_audit.py "$d/impl/pnr" "$d/cls_review.csv"
./script/fpga/test_pc_width.ps1 -PcWidth 13 -Design $d
python -B script/fpga/benchmark.py $d --coremark-o3
./script/fpga/test_shift.ps1 -Design $d
python -B script/asic/nangate45.py $d --tech nangate45
python -B script/asic/nangate45.py $d --tech saed32
~~~

合入前在独立工作树的 `build/Cmerge21` 中使用相同的 25 MHz 模板和基线固件复测。生成的 `MuraxJtag.v` SHA256 为 `754a57305c06f5690078f0f09446e12615c3701629a923c316b4f935e52d80b1`。与实验版 C 相比，生成 RTL 及去头的布线功能网表仅有两条由 Scala 行号生成的信号改名。
