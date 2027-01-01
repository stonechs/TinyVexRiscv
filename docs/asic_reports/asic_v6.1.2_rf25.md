# V6.1.2 RVC 译码 25 MHz 实验

2026-12-31。基于本地标签 `asic-v6.1.2`（`ca3c0dff`），实验分支 `exp/asic612-rf25`。Gowin Education 1.9.11.03，GW1NSR-4C，PC13，RVC 开启，IRQ 关闭。CPU / 整机均保持 **276 / 427 CLS**。

## 测量口径

只考察指令 RAM 下降沿取指到两组寄存器堆上升沿读取的地址路径，包括 PC[1] 对半字的选择。四组对照均在原版 16 MHz 分阶段 SDC 上追加同一条 20 ns 最大延迟约束，保持 place 2、route 2。未使用上一轮按网表引脚编写的额外假路径例外。Gowin 重新布线，不能把约束引起的布线收益算成 RTL 收益。

~~~tcl
set_max_delay -from [get_pins {murax/system_instructionRam/ram_ram_*/DO* murax/system_cpu/FazyFetch_base_1_s0/Q}] -to [get_pins {murax/system_cpu/RegFilePlugin_regFile*/ADB*}] 20.000
~~~

两组 ADB[9:5] 共 10 位。从 Gowin `MuraxV4.tr` 的 setup 例外表读取该规则下的最差裕量。半周期所需时间为 20 ns 减裕量，译码等效 MHz 为 500 除以所需时间。整机 Fmax 取 HTML 报告。未给其他路径添加豁免。

| 方案 | 所需时间 ns | 20 ns 裕量 ns | 译码等效 MHz | 相对定向基线减少 ns | 整机 Fmax MHz |
|---|---:|---:|---:|---:|---:|
| V6.1.2 原版，未加定向约束 | 25.292 | −5.292 | 19.769 | — | 17.239 |
| 原 RTL、原位置，增加定向约束 | 19.615 | +0.385 | 25.491 | 0 | 16.498 |
| A，原 RTL 调布局 | 19.080 | +0.920 | 26.205 | 0.535 | 16.672 |
| B+C，改译码及必要的等容量打包 | 16.521 | +3.479 | 30.265 | 3.094 | 18.366 |
| A+B+C，新译码再调布局 | **16.142** | **+3.858** | **30.975** | **3.473** | **18.382** |

原版按 31.250 ns 减原始裕量 5.958 ns 折算。单独给译码设 20 ns 预算已达标。A 使旧译码再省 0.535 ns，在新译码上再省 0.379 ns。因 B+C 改变逻辑映射，无法沿用同一组物理实例，两组 A 分别针对各自最长路径交换两对 LUT。四组定向方案均独立重建，逐组核对 RTL、布局 DB、二进制位流与初次实验完全相同。

## 实现与资源

- A 在原版移动半字选择 `inst_7_s17` 和寄存器读地址逻辑 `inst_15_s3`。新译码移动 `inst_28_s4` 和 `inst_17_s3`。均与现有独立 LUT 交换位置。
- B 直接判断 CR 类指令何时用 bits[11:7] 作为 RS1。C.MV 读 x0，C.EBREAK 本身的该字段即为零。
- C 在两个半字上并行判断 bits[6:2] 是否为零，按 PC[1] 选择。JR、MV 分类和 RS1 共用判断。只对 RS1 增加并行判断的首版为 291 / 437 CLS，未采用。
- 共用后常规压紧得到 CPU 279 CLS。再把 6 个 CPU 和 loader 混用的 CLS 两两配对，将同控制信号的 loader FF 连同其源 LUT 放在一起，空出的半个位置供 CPU LUT 配对。CPU 减至 276 CLS，整机仍为 427 CLS。最终 CPU 独占 257，共享 19，布局数据库定位整机 422，PNR 另计 5 个位置。

| 指标（CPU / 整机） | 基线与 A | B+C 与 A+B+C |
|---|---:|---:|
| LUT | 476 / 715 | 480 / 717 |
| FF | 50 / 178 | 50 / 178 |
| ALU | 32 / 67 | 32 / 67 |
| MUX | 99 / 123 | 99 / 123 |
| LUT + ALU + MUX | 607 / 905 | 611 / 907 |
| DSP Core | 0 / 0 | 0 / 0 |
| BSRAM | 2 / 8 | 2 / 8 |
| CLS | 276 / 427 | 276 / 427 |

最终最长译码路径从 RAM 1 的 DO[6] 到 RS1 的 ADB[7]，经 6 级 LUT。Clock-to-Q 3.460 ns，组合逻辑 4.620 ns，布线 8.000 ns。计入时钟与建立时间后需 16.142 ns。整机 16 MHz 下 setup / hold 违例为 0 / 0。板级 PLL 仍为 27 MHz，整机未达 25 MHz，未上板或做 SDF 反标仿真。

## 验证和复现

默认不启用实验，关闭后生成的 Verilog 与原版 SHA-256 一致。Yosys 对任意 32 位 RAM 数据和两种半字位置的译码等价检查通过，27 项局部 EX 到 MEM 形式化检查通过。布线网表功能仿真覆盖 PC+2、PC+4、乘法、移位和 27 次跨字取指。A 和 B+C 实测 CoreMark Zmmul -O3 为 700598 周期、1.427352 CoreMark/MHz，Dhrystone 100 次为 73826 周期、0.770937 DMIPS/MHz。A+B+C 与 B+C 的 RTL 相同，按整机 18.382 MHz 折算为 26.238 CoreMark、14.171 DMIPS。

在工作树根目录使用空输出目录。对照第一步可使用原有 V6.1.2 构建。形式化检查沿用项目本地 riscv-formal 指令模型，固件使用同一组 V6.1.2 RVC 镜像。

~~~powershell
./script/fpga/build.ps1 -CompressedEnable -SkipArea
./script/fpga/build.ps1 -CompressedEnable -RvcRf25 -SkipArea
$orig = 'build/asic_v612_rvc_d_phase16'
$fast = 'build/asic_v612_rf25_rvc_d_phase16'
$final = 'build/asic_v612_rf25_rvc_e_soc'
python -B script/fpga/rvc_compact.py $orig build/replay_base --rf25 base
python -B script/fpga/rvc_compact.py $orig build/replay_a --rf25 a
python -B script/fpga/rvc_compact.py $fast build/replay_bc --rf25 bc
python -B tests/asic/isa/rvc_decode.py build/asic_v612_rvc_e_soc $final
python -B tests/asic/isa/formal.py $final
~~~

最终 `MuraxV4.bin` SHA-256 为 `8736343e4177866d38d6bc7e11ce80b7eb8f4d3ccb4f2c1d060e2dea107f367a`。布局仅对当前映射验证。更换工具或修改 RTL 后需重新核对引脚、位置、时序和回归结果。
