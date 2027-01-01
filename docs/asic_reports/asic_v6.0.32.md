# AsicNano V6.0.32 写回复用与 25 MHz 验收

2026-12-29。基于 [V6.0.31](asic_v6.0.31.md)（`c69ff35d`）。**CPU 196 CLS，整机 344 CLS，25 MHz 分阶段检查通过**。27 MHz 用于生成布局，仍有 4 个建立违例。板级 PLL 保持 27 MHz，未做实板验证。这个结果只适用于下述 Gowin FPGA 实现，ASIC 部分只评估 GE。

## 设计与时序

[写回通路](../../src/fazy/scala/FazyDatapath.scala)保留 V6.0.31 的 LUT 复用。与[绕行实验](asic6031-fmax.md)相比，低位移位反馈重新使用写回 LUT。保留另三项修改。

- [流水控制](../../src/fazy/scala/FazyPipeline.scala)用保持的指令选择 Load 写回数据。取指响应只参与 MEM 停顿检查，避免其进入移位反馈。
- 反向移位的 RS1 选位方向由指令位 14 决定，无需等待 RS2 的移位量比较。
- 16 位移位改走反向通路，省去对低四位的归约。计数到 15 时结束。六种移位的 EX 周期仍为 1 + min(N, 32−N)。

[复用对照](asic6031-reuse.md)中的 adPcFive21 给出 196 / 344 CLS。直接以 25 MHz 重新布局得到 203 / 348 CLS 和 11 个建立违例。为保留面积收益，[构建脚本](../../script/fpga/reuse25.py)先在 27 MHz 分阶段约束下生成位置，再使用 Gowin 导出的 BSRAM 位置与 [CLS 审计](../../script/fpga/cls_audit.py)提取的 757 个 LUT、FF、ALU 位置，在 25 MHz 下重新布线。两个阶段均采用布局 2、布线 1。脚本逐项核对逻辑位置、去头网表指纹、例外生效状态及验收时钟的建立和保持违例总数。没有修改公共板级约束。

新增的例外只作用于从 readPending、读源选择位、计时器计数器、数据 RAM 输出出发，经过写回位 8 至 12 对应的 wideMux 48、51、54、57、60 的 I1，到 IRAM 地址或 PC 基址 D 的建立检查。PC 取指要求 EX 空闲，此时 running 为 0，I1 不会被选中。乘移迭代期间，指令保持且不是 Load，写回 LUT 传递累加器。保留累加器到移位反馈、选择信号、Load 到 RF 写口和全部保持检查。逻辑网表变动后需要重新验证实例与门控。

| 构建 | CPU / 整机 CLS | 报告 Fmax MHz | sys_clk 最差建立 ns | 建立 / 保持违例 |
|---|---:|---:|---:|---:|
| V6.0.31 原版 25 MHz | 201 / 348 | 19.391 | −7.804 | 14 / 0 |
| V6.0.32 布局参考 27 MHz | 196 / 344 | 27.352 | −0.837 | 4 / 0 |
| V6.0.32 验收 25 MHz | 196 / 344 | 27.440 | +0.056 | 0 / 0 |

最差建立余量取高扇出表的 sys_clk。25 MHz 详细路径表首条建立和保持余量分别为 +1.779 和 +0.709 ns。Fmax 取 Gowin HTML 摘要，不能据此认定 27 MHz 达标。第二阶段只把 sys_clk 模型改成 40 ns，输入时钟仍为 27 MHz。板上 PLL 实际输出 27 MHz，故有 TA1123 时钟不匹配警告。**两阶段生成物均未验证在 27 MHz 实板运行。**

## FPGA 资源

Gowin Education 1.9.11.03，GW1NSR-LV4CQN48PC6/I5。PC13，关闭 IRQ，32 位计时器。CPU CLS 是整机布线位置估算，包含共享位置。整机 CLS 取 Gowin 报告，两版各有 5 个未归属位置。

| CPU / 整机 | V6.0.31 | V6.0.32 | 变化 |
|---|---:|---:|---:|
| CLS | 201 / 348 | 196 / 344 | −5 / −4 |
| CPU 独占 + 共享 | 171 + 30 | 169 + 27 | −2 独占，−3 共享 |
| LUT | 292 / 517 | 294 / 521 | +2 / +4 |
| FF | 52 / 180 | 52 / 180 | 0 / 0 |
| ALU | 32 / 67 | 32 / 67 | 0 / 0 |
| 专用 MUX | 98 / 122 | 98 / 122 | 0 / 0 |
| LUT+ALU+MUX | 422 / 706 | 424 / 710 | +2 / +4 |
| DSP Core | 0 / 0 | 0 / 0 | 0 / 0 |
| BSRAM | 2 / 8 | 2 / 8 | 0 / 0 |

## 回归与跑分

两版随机程序均运行 104957 拍，退休 18000 条指令，40716 个架构事件相同。控制模型覆盖 10 个状态、29 个转换。PC13、布线后 JALR、1094 次布线后反馈检查及乘移、访存回归通过。

| Verilator 短测 | V6.0.31 | V6.0.32 |
|---|---:|---:|
| CoreMark Zmmul -O3 周期 / 退休 | 700599 / 250881 | 700599 / 250881 |
| CoreMark/MHz | 1.427350 | 1.427350 |
| Dhrystone 100 次周期 / 退休 | 73827 / 36213 | 73827 / 36213 |
| DMIPS/MHz | 0.770927 | 0.770927 |
| 按各自报告 Fmax 折算 CoreMark / DMIPS | 27.68 / 14.95 | 39.17 / 21.15 |
| 按通过的 25 MHz 折算 CoreMark / DMIPS | 未通过 | 35.68 / 19.27 |

## ASIC 等效门数

| GE，CPU / 整机 | V6.0.31 | V6.0.32 |
|---|---:|---:|
| Nangate45 单列 RF | 1683 / 3298 | 1688 / 3302 |
| Nangate45 展开 RF | 15296 / 16910 | 15277 / 16892 |
| SAED32/28 RVT SS 单列 RF | 1570 / 3060 | 1576 / 3067 |
| SAED32/28 RVT SS 展开 RF | 12044 / 13535 | 12057 / 13548 |

Yosys 0.71+50 与 ABC 按 NAND2_X1、NAND2X0_RVT 归一化。单列 RF 排除寄存器堆与同步读端口，展开时按标准单元映射。两种口径均排除 6 个 SP、PLLVR 和 GW_JTAG。

## 复现

使用全新的构建目录。布局参考目录为 `build/asic_v6032_25_soc_guide27`，验收工程为 `build/asic_v6032_25_soc`。生成的 MuraxJtag.v SHA256 为 `e808e344cd8d1f293e728087d5632d6de0f3ad937da3fd9e7ca540543d257689`。

~~~powershell
./script/fpga/build.ps1 -Reuse25 -SkipArea
$d = 'build/asic_v6032_25_soc'
./script/fpga/firmware.ps1 -CoreMarkO3
Copy-Item build/asic_v6032_soc/firmware_o3 $d -Recurse -Force
$env:MAKEFLAGS='VM_PARALLEL_BUILDS=0'
python -B script/fpga/benchmark.py $d --coremark-o3
./script/fpga/test_shift.ps1 -Design $d
./script/fpga/test_pc_width.ps1 -PcWidth 13 -Design $d
python -B tests/asic/feedback_guard.py
python -B script/asic/nangate45.py $d --tech nangate45
python -B script/asic/nangate45.py $d --tech saed32
~~~
