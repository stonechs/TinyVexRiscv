# AsicNano V6.0.34 布局与时序验证

2026-12-29。基于 [V6.0.33](asic_v6.0.33.md)（`e125693c`）合入[布局实验](asic6033-timing.md)（`d065372c`）的 x2 方案。CPU / 整机从 **188 / 337 降至 181 / 331 CLS**。使用原时序约束，未引入诊断例外。

**25 MHz 时序通过。板级 PLL 标称 27 MHz，该频率未通过静态时序验收。后续[实板功能验证](#实板验证)通过，位流仍仅供实验。** 下表中 V6.0.34 的 25 MHz 数据取自正式构建，27 MHz 及额外例外的对照来自相同布局的实验构建。

## 资源与位置

PC13、IRQ 关闭、Zmmul、32 位计时器，Gowin Education 1.9.11.03，GW1NSR-LV4CQN48PC6/I5。两版的 MuraxJtag.v、25 MHz SDC、布线选项和映射网表逻辑相同。整机 CLS 取 Gowin 报告。CPU 由[位置审计](../../script/asic/cls_audit.py)估算，共享计一次，各版均有 5 个整机位置未归属。

| 资源，CPU / 整机 | V6.0.33 | V6.0.34 |
|---|---:|---:|
| CLS | 188 / 337 | 181 / 331 |
| CPU 独占 + 共享 | 171 + 17 | 165 + 16 |
| LUT | 294 / 521 | 294 / 521 |
| FF | 52 / 180 | 52 / 180 |
| ALU | 32 / 67 | 32 / 67 |
| 专用 MUX | 98 / 122 | 98 / 122 |
| LUT + ALU + MUX | 424 / 710 | 424 / 710 |
| DSP Core | 0 / 0 | 0 / 0 |
| BSRAM | 2 / 8 | 2 / 8 |

相对 V6.0.33 调整 15 个 LUT、9 个 FF，另有 6 个专用 MUX 随配对 LUT 移动。将 PC[10:9]、PC[3:2] 两对 FF 分别放入已有双 LUT 的位置。合并散落的 PC 寄存器与控制 LUT，移动 running FF，为移位初值腾出空位。交换 Load 字节选择第 7 位和第 5 位的两组 LUT，把参与符号扩展的第 7 位从 R9C24 移到 R8C18。将 offsetFill 移至 R8C13，缩短其输入连线距离。

实际腾空 `R7C14[1]`、`R9C15[0]`、`R12C15[1]`、`R13C13[0]`、`R13C13[1]`、`R13C14[0]`，未新增占用位置。`R9C20[1]` 转为外设独占，仅影响 CPU 计数。

## 时序与假路径

验收沿用两阶段流程。27 MHz 先生成位置参考，再固定 757 个逻辑实例的位置，按 25 MHz 重新布线。另将最终位置按 27 MHz 重新布线做对照。Fmax 为整机 Gowin HTML 摘要，最差余量取高扇出表 sys_clk。详细建立路径表只列 25 条，无法覆盖全部违例。

| 构建 | MHz | Fmax MHz | 最差建立 ns | 详细首条建立 ns | 建立 / 保持违例 |
|---|---:|---:|---:|---:|---:|
| V6.0.33 | 25 | 26.354 | +0.450 | +1.028 | 0 / 0 |
| w0，未移动 offsetFill | 25 | 27.792 | +0.403 | +2.009 | 0 / 0 |
| **V6.0.34，原约束** | **25** | **27.635** | **+0.466** | **+1.907** | **0 / 0** |
| V6.0.33，最终位置重布线 | 27 | 25.704 | −1.046 | −0.933 | 20 / 0 |
| x2，最终位置重布线（y0） | 27 | 26.683 | −0.756 | −0.220 | 6 / 0 |
| x2，加 lane 例外重布线（y1） | 27 | 27.777 | −0.585 | +0.518 | 1 / 0 |

w0 的报告频率稍高，但最差建立余量低于基线。选用 x2 后，25 MHz 最差建立余量提高 0.016 ns，详细首条保持余量均为 +0.709 ns。原约束下，详细表中从 EX 有效位到 IRAM 地址的最小建立余量从 +1.048 增至 +1.932 ns。27 MHz 下 y0 的首条是 EX 有效位经立即数选择、偏移选择与加法器到 IRAM AD[7]，仍保留半周期检查。

### 如何区分写回反馈

以 Load 后进入取指槽为例，lane 保存访问地址的低两位。静态时序图可从 lane 经过字节选择、符号扩展、写回 LUT、反馈 MUX 的 I1 和 ALU 到达 IRAM 地址。正常同步采样时有以下互斥条件。

- CPU 取指和 PC 基址更新要求 EX 为空，running 为 0。此时 `wideMux_33_S0` 为 0，反馈 MUX 选择 I0。加载器占用 RAM 时地址来自加载器。
- 乘移迭代中，running 为 1，指令保持且不是 Load 或 SLT。此时写回位 8 至 12 传递累加器。右移选中 I1，累加器变化必须能传到 ALU。Load 到寄存器堆写口也必须保留检查。

[状态检查](../../tests/asic/feedback_guard.py)覆盖停顿、取消和取指切换的 10 个状态、29 个转换。[网表检查](../../tests/asic/lane_feedback_guard.py)读取五个 MUX 及写回 LUT 的端口和 INIT，枚举方向、符号、数据及累加器值。按该同步模型，25 MHz 详细表里符合上述 lane 反馈条件的路径，基线为 17/25，x2 为 14/25。x2 另有 6 条 EX 有效位路径、4 条数据 RAM 到寄存器堆写口路径、1 条读源经 wideMux_33 到 IRAM 的路径，均未新增例外。检查不涵盖异步毛刺或实板时序。

诊断时只在现有写回反馈建立例外中加入两个 lane FF 的 Q 起点，保持穿过 `wideMux_{48,51,54,57,60}/I1` 且终点为 IRAM 地址或 PC 基址 D 的限制。未取消任何保持检查。分别重布线后，25 MHz 下基线与 x2 报告 Fmax 为 27.957 / 27.175 MHz，最差余量 +0.413 / +0.465 ns。约束变化会改变布线，不能据此计算假路径的纯延迟收益。27 MHz 的 y1 仍有一个未在详细表展开的违例，没有依据将它判为假路径。**诊断例外未写入交付构建。**

## 回归与跑分

乘移、访存、PC13、布线后 JALR、1094 次反馈检查和 99 次布线后 IRAM 取指仿真通过。正式版重新构建并运行回归。RTL、去头网表、时序路径、去头位流和 SDC 均与 x2 相同。两版 Verilator 短测使用相同固件，CoreMark 为单次迭代。频率折算只作比较。

| 项目 | V6.0.33 | V6.0.34 |
|---|---:|---:|
| CoreMark Zmmul -O3 周期 / 退休 | 700599 / 250881 | 700599 / 250881 |
| CoreMark/MHz | 1.427350 | 1.427350 |
| Dhrystone 100 次周期 / 退休 | 73827 / 36213 | 73827 / 36213 |
| DMIPS/MHz | 0.770927 | 0.770927 |
| 25 MHz 折算 CoreMark / DMIPS | 35.68 / 19.27 | 35.68 / 19.27 |
| 报告 Fmax 折算 CoreMark / DMIPS | 37.62 / 20.32 | 39.44 / 21.30 |

## ASIC 等效门数

2026-12-30 补充 [SkyWater 130 nm 高密度库评估](../asic_sky130.md)。三套库均使用 Yosys + ABC，V6.0.33 和 V6.0.34 的六份输入文件哈希一致。分别以 `NAND2_X1`、`NAND2X0_RVT` 和 `sky130_fd_sc_hd__nand2_1` 归一化。单列时排除寄存器堆及其同步读端口，展开时映射为标准单元。两种口径均排除 6 个 SP、GW_JTAG 和 PLLVR。

| GE，CPU / 整机 | V6.0.33 | V6.0.34 |
|---|---:|---:|
| Nangate45 单列 RF | 1688 / 3302 | 1688 / 3302 |
| Nangate45 展开 RF | 15277 / 16892 | 15277 / 16892 |
| SAED32/28 RVT SS 单列 RF | 1576 / 3067 | 1576 / 3067 |
| SAED32/28 RVT SS 展开 RF | 12057 / 13548 | 12057 / 13548 |
| SKY130 HD TT 单列 RF | 1750 / 3355 | 1750 / 3355 |
| SKY130 HD TT 展开 RF | 15630 / 17240 | 15630 / 17240 |

## 实板验证

2026-12-30，Tang Nano 4K，GW1NSR-4C，IDCODE `0x0100981B`。基于发布提交 `9df2ee1e` 的 [V6.0.34 交付件](https://github.com/stonechs/TinyVexRiscv/releases/tag/asic-v6.0.34)。位流和两份跑分固件均与 SHA-256 清单及正式构建一致。位流 `AsicNano-v6.0.34.fs` 的 SHA-256 为 `307f63aef583b4356c686a3d8ae3f130aa33b4b4820f5f9a119081c755d549ae`。

Gowin Programmer 使用 USB Debugger A 通道 0 执行一次 `SRAM Program and Verify`，返回 `Verify success`，未写 Flash。随后用 [JTAG 加载器](../../script/jtag_port/host/murax_jtag_load.py)按 12,288 字节地址空间下载程序。13 次下载在启动前逐字节读回均一致。每次运行后用[结果读取脚本](../../script/jtag_port/host/murax_read_results.py)暂停 CPU，从数据 RAM 地址 `0x2000` 读取 8 个字。最后一次读回后 CPU 保持复位。

| 测试 | 实板结果 | RTL 周期 | 每 MHz | 标称 27 MHz 折算 |
|---|---:|---:|---:|---:|
| CoreMark Zmmul `-O3`，单次迭代 | 5/5 次均为 700,599 拍 | 700,599 | 1.427350 | 38.54 CoreMark |
| Dhrystone，100 次迭代 | 5/5 次均为 73,827 拍 | 73,827 | 0.770927 | 20.82 DMIPS |

两项短测状态字均为 `0x80000000`，周期字分别为 `0x000AB0B7`、`0x00012063`。CoreMark 未达到正式计分时长。与此前 V6.0.28 实板短测相比，CoreMark 从 916,607 拍降到 700,599 拍，同频得分提高 30.83%，Dhrystone 仍为 73,827 拍。

| 专项 | 覆盖 | 结果 |
|---|---|---|
| MUL、MULH、MULHSU、MULHU | 120 对操作数 × 4 | 480 次通过，完成计数 `0x1E0` |
| SLL、SRL、SRA | 4 个输入 × 32 种移位量 × 3 | 384 次通过，程序成功标志 `0x80000001` |
| SLLI、SRLI、SRAI | 相同向量，移位量 0 至 31 编入指令 | 384 次通过，完成计数 `0x180` |

乘法复用 V6.0.28 的独立测试固件。寄存器移位采用[移位向量](../../tests/v28_pipeline_shift/exhaustive.S)，立即数版展开三个操作各 32 个移位量。主机独立核对了向量中的期望值。寄存器移位程序的成功码与跑分不同，按程序约定判定。

本次沿用发布位流的标称 27 MHz PLL，未独立测频。结果只覆盖这块板和本次测试条件。27 MHz 对照布线的 6 个建立违例仍需保留，未修改时序约束。原始记录保存在本机 `build/asic_v6034_board_20261230_022902/`，包括 `program.log`、逐次加载和读回日志、`checks.jsonl` 与 `summary.txt`。

## 复现

使用全新的构建目录。[独立交付包](https://github.com/stonechs/TinyVexRiscv/releases/tag/asic-v6.0.34)包含生成的 Verilog、初始化文件、参考位置和最终约束，可直接用 Gowin 重建。以下命令从 Scala 源码开始构建。

~~~powershell
./script/asic/build.ps1 -Compact25 -SkipArea
$d = 'build/asic_v6034_compact25_soc'
./script/asic/firmware.ps1 -CoreMarkO3
Copy-Item build/asic_v6034_soc/firmware_o3 $d -Recurse -Force
$env:MAKEFLAGS='VM_PARALLEL_BUILDS=0'
python -B script/asic/benchmark.py $d --coremark-o3
./script/asic/test_shift.ps1 -Design $d
./script/asic/test_pc_width.ps1 -PcWidth 13 -Design $d
python -B tests/asic/feedback_guard.py
python -B tests/asic/lane_feedback_guard.py $d
python -B script/asic/nangate45.py $d --tech nangate45
python -B script/asic/nangate45.py $d --tech saed32
python -B script/asic/nangate45.py $d --tech sky130
~~~
