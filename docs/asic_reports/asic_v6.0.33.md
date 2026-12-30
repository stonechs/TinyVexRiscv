# AsicNano V6.0.33 紧凑布局与 25 MHz 验收

2026-12-29。基于 [V6.0.32](asic_v6.0.32.md)（`fb3b7e9b`）合入[布局优化](asic6032-cls190.md)（`8eb935ea`）。**CPU 196 → 188 CLS，整机 344 → 337 CLS**。25 MHz 建立和保持均通过，未上板验证。

配置为 PC13、IRQ 关闭、32 位计时器和 Zmmul。使用 Gowin Education 1.9.11.03，目标器件 GW1NSR-LV4CQN48PC6/I5。

## 实际节省的位置

CPU 按整机布线后的 [CLS 审计](../../script/asic/cls_audit.py)统计，含任何 CPU 实例的位置计一次。整机取 Gowin 官方报告。两次都还有 5 个 CLS 未能从实例归属还原。

| 位置 | V6.0.32 | V6.0.33 | 变化 |
|---|---:|---:|---:|
| CPU 独占 | 169 | 171 | +2 |
| CPU 和外设共享 | 27 | 17 | −10 |
| CPU 合计 | 196 | 188 | −8 |
| 外设独占 | 143 | 144 | +1 |
| 整机含未归属 | 344 | 337 | −7 |

[位置清单](../../script/asic/reuse25.py)将 PC[5]、立即数选择、写使能和移位控制等逻辑放入已有 CLS 的空位，同时调整部分外设逻辑。757 个位置中改变 15 个 LUT 和 2 个 FF，保留 740 个位置，保留专用 MUX 配对及 ALU 进位链。未改 RTL、SDC 或 PLL。

- 腾空的 7 个位置为 `R7C14[2]`、`R8C11[0]`、`R8C16[2]`、`R8C19[0]`、`R9C16[3]`、`R12C22[2]`、`R13C13[2]`。没有启用新位置。
- `R9C20[0]` 由共享变成外设独占，仅减少 CPU 计数。CPU 涉及的单侧占用位置由 18 降到 12，其中独占单 LUT 且无 FF 的位置从 3 降到 0。

| 资源，CPU / 整机 | V6.0.32 | V6.0.33 |
|---|---:|---:|
| CLS | 196 / 344 | 188 / 337 |
| LUT | 294 / 521 | 294 / 521 |
| FF | 52 / 180 | 52 / 180 |
| ALU | 32 / 67 | 32 / 67 |
| 专用 MUX | 98 / 122 | 98 / 122 |
| LUT + ALU + MUX | 424 / 710 | 424 / 710 |
| DSP Core | 0 / 0 | 0 / 0 |
| BSRAM | 2 / 8 | 2 / 8 |

## 布线与时序

[布局实验](asic6032-cls190.md)中的 near3 成为正式版 `-Compact25` 配置。先按 27 MHz 生成位置参考，再调整 17 个实例，固定逻辑位置并按 25 MHz 重新布线。使用原版分阶段约束及反馈例外。参考工程有 4 个建立违例，只用于生成位置。

| 验收构建 | CPU / 整机 CLS | 报告 Fmax MHz | sys_clk 最差建立 ns | 建立 / 保持违例 |
|---|---:|---:|---:|---:|
| V6.0.32 | 196 / 344 | 27.440 | +0.056 | 0 / 0 |
| V6.0.33 | 188 / 337 | 26.354 | +0.450 | 0 / 0 |

最差建立余量取 sys_clk 高扇出表，Fmax 取 Gowin 摘要。详细路径表首条建立余量从 +1.779 变为 +1.028 ns，首条保持余量均为 +0.709 ns。

实验中另按最终位置在 27 MHz 重新布线，报告 Fmax 25.704 MHz，最差建立余量 −1.046 ns，有 20 个建立违例和 0 个保持违例。**27 MHz 未通过。** 25 MHz 是验收时钟模型，直接下载位流仍由板上 27 MHz PLL 驱动。

## 验证与跑分

正式版从头生成的 MuraxJtag.v SHA256 为 `e808e344cd8d1f293e728087d5632d6de0f3ad937da3fd9e7ca540543d257689`，与 V6.0.32 相同。通过乘移、访存、PC13、布线后 JALR、1094 次布线后反馈检查及反馈门控模型（10 个状态，29 个转换）。Verilator 短测使用重新构建的固件，CoreMark 只跑一次迭代，未达到正式计分时长。

| 短测 | V6.0.32 | V6.0.33 |
|---|---:|---:|
| CoreMark Zmmul -O3 周期 / 退休 | 700599 / 250881 | 700599 / 250881 |
| CoreMark/MHz | 1.427350 | 1.427350 |
| Dhrystone 100 次周期 / 退休 | 73827 / 36213 | 73827 / 36213 |
| DMIPS/MHz | 0.770927 | 0.770927 |
| 按 25 MHz 折算 CoreMark / DMIPS | 35.68 / 19.27 | 35.68 / 19.27 |
| 按各自报告 Fmax 折算 CoreMark / DMIPS | 39.17 / 21.15 | 37.62 / 20.32 |

## ASIC 等效门数

两套库的 6 份输入文件分别与基线 SHA256 一致。重新运行 Yosys + ABC，Nangate45 以 NAND2_X1 为基准，SAED32/28 RVT SS 以 NAND2X0_RVT 为基准。单列 RF 时不计寄存器堆及其同步读端口，展开 RF 时映射为标准单元。均排除 6 个 SP、GW_JTAG 和 PLLVR。

| GE，CPU / 整机 | V6.0.32 | V6.0.33 |
|---|---:|---:|
| Nangate45 单列 RF | 1688 / 3302 | 1688 / 3302 |
| Nangate45 展开 RF | 15277 / 16892 | 15277 / 16892 |
| SAED32/28 单列 RF | 1576 / 3067 | 1576 / 3067 |
| SAED32/28 展开 RF | 12057 / 13548 | 12057 / 13548 |

## 复现

使用全新输出目录。新增的 `-Compact25` 只适用于上述 PC13 映射。参考布局指纹改变、逻辑位置未生效或 CPU 超出 190 CLS 时脚本会停止。原 `-Reuse25` 仍构建基线。

~~~powershell
./script/asic/build.ps1 -Compact25 -SkipArea
$d = 'build/asic_v6033_compact25_soc'
./script/asic/firmware.ps1 -CoreMarkO3
Copy-Item build/asic_v6033_soc/firmware_o3 $d -Recurse -Force
$env:MAKEFLAGS='VM_PARALLEL_BUILDS=0'
python -B script/asic/benchmark.py $d --coremark-o3
./script/asic/test_shift.ps1 -Design $d
./script/asic/test_pc_width.ps1 -PcWidth 13 -Design $d
python -B tests/asic/feedback_guard.py
python -B script/asic/nangate45.py $d --tech nangate45
python -B script/asic/nangate45.py $d --tech saed32
~~~
