# ASIC V6.0.5 移位与乘法共用数据通路

2026-12-27，基于 [V6.0.4](asic_v6.0.4.md)（`32872b32`）。CPU 减少 132 LUT（23.08%），整机减少 138 LUT（16.43%）和 75 CLS（13.97%）。保留 RV32I + Zmmul、每拍移一位、乘法 32 拍、0 DSP。两项跑分的周期数和退休指令数均不变。

## 省下的逻辑

[FazyDatapath.scala](../../src/fazy/scala/FazyDatapath.scala) 原来分别为移位和乘法选择反馈数据，移位器单独完成左右移、零位直通和结果选择。现在每位只在加法器前选择一次数据源，复用已有进位链和写回寄存器。

| 操作 | 加法器 A 端 | B 端 | 写回 |
|---|---|---|---|
| SLL、SLLI | 首拍取 rs1，后续取反馈，左移一位 | 0 | 直接取和 |
| SRL、SRLI、SRA、SRAI | 首拍取 rs1，后续取反馈 | 0 | 和右移一位，补零或补符号位 |
| 零位移位 | rs1 | 0 | 当拍直接取和 |
| MUL | 首拍为零，后续取反馈左移一位 | 部分积 | 直接取和 |
| MULH、MULHSU、MULHU | 首拍为零，后续取反馈 | 部分积 | 加减结果右移一位，带扩展位 |

移位量直接读 rs2 或指令中的低 5 位。移位时屏蔽 B 端的寄存器和立即数来源，避免 SRAI 的编码位进入加法器，见[失败复现](../known_failures.md)。计数器、暂停条件及 MEM 受阻时的保持行为沿用上版。

按布线网表 `MuraxV4.vo` 的 CPU 实例名分组，`FazyPipeline_data` 和 `FazyPipeline_lane` 开头的 LUT 合计从 208 降到 74。按实例名分组只能定位主要变化，综合器可能重新命名或合并逻辑。全 CPU 的 LUT2、LUT3、LUT4 分别从 24、236、311 变为 27、160、252，合计减少 132 个。两版另各有一个 INV。

## 资源与时序

默认关闭 IRQ 和越界检查，保留 32 位定时器。目标为 Tang Nano 4K 的 GW1NSR-LV4CQN48PC6/I5，Gowin Education 1.9.11.03，时钟约束 27 MHz。CPU 取综合报告 `MuraxV4_syn_rsc.xml` 中的 `system_cpu`，整机取布线报告 `MuraxV4.rpt.txt`。

| 指标 | [V6.0.1 无乘法](asic_v6.0.1.md) | V6.0.4 | V6.0.5 | 较 V6.0.4 |
|---|---:|---:|---:|---:|
| CPU LUT | 432 | 572 | 440 | −132 |
| CPU FF | 103 | 103 | 103 | 0 |
| CPU ALU | 43 | 43 | 43 | 0 |
| CPU BSRAM / DSP | 2 / 0 | 2 / 0 | 2 / 0 | 0 / 0 |
| 整机 LUT | 695 | 840 | 702 | −138 |
| 整机 FF | 233 | 233 | 233 | 0 |
| 整机 ALU | 79 | 79 | 79 | 0 |
| 整机 BSRAM / DSP | 8 / 0 | 8 / 0 | 8 / 0 | 0 / 0 |
| 整机 CLS | 466 | 537 | 462 | −75 |
| 全局 Fmax（MHz） | 30.233 | 27.536 | 27.159 | −0.377 |
| Setup 最小余量（ns） | 3.961 | 0.722 | 0.217 | −0.505 |
| Hold 最小余量（ns） | 0.558 | 0.411 | 0.441 | +0.030 |

V6.0.4 使用布局 2、布线 2。V6.0.5 用相同选项也得到 440 CPU LUT、702 整机 LUT 和 462 CLS，但 Fmax 为 26.833 MHz，setup 余量为 −0.229 ns。保持布局 2，采用工程模板的布线选项 1 后，资源数相同，Fmax 为 27.159 MHz。正式版从源码重建复现了该结果。未放宽约束或增加时序例外。

sys_clk 的 setup 和 hold 违例均为 0。最紧 setup 路径从 CPU 寄存器堆 `DO[24]` 到指令 RAM `ram_ram_2/AD[3]`。余量只有 0.217 ns，后续改动需重新布线验证。不同布线选项下的 Fmax 差值不能完全归因于 RTL。

## 同固件 RTL 跑分

CoreMark 仅报告 Zmmul、Clang 23.1.5、`-O3 -flto`、ILP32、单次迭代。Dhrystone 为 GCC 15.2.0、`-O3 -fno-inline`、100 次。Verilator 5.055 整机仿真通过状态和计时回读检查。两版的两个固件镜像和 `bench/o3_results.json` 逐一比较 SHA-256，全部相同。

| 指标 | V6.0.4 | V6.0.5 |
|---|---:|---:|
| CoreMark 周期 / 退休指令 | 952,992 / 250,881 | 952,992 / 250,881 |
| CoreMark 乘法次数 | 9,468 | 9,468 |
| CoreMark/MHz | 1.049327 | 1.049327 |
| CoreMark @27 MHz | 28.33 | 28.33 |
| CoreMark @各版 Fmax | 28.89 | 28.50 |
| Dhrystone 周期 / 退休指令 | 48,216 / 36,213 | 48,216 / 36,213 |
| DMIPS/MHz | 1.180421 | 1.180421 |
| DMIPS @27 MHz | 31.87 | 31.87 |
| DMIPS @各版 Fmax | 32.50 | 32.06 |

总分由仿真周期折算。CoreMark 短测未达到正式计分的 10 秒要求。

## 验证与复现

按 [README](../../README.md) 运行构建、固件、跑分和专项测试。已有布线目录时跳过构建。CPU 寄存器分组可用 `python -B script/fpga/ff_inventory.py build/asic_v605_soc/impl/pnr/MuraxV4.vo` 检查。

- 汇编移位测试通过 384 次比较。[乘移测试](../../tests/asic/serial_mul_tb.v) 通过 900 次乘法及 2,088 次写回，包含新增的 192 个寄存器和立即数移位用例，覆盖所有移位量及移位后的 ADD。
- [反馈测试](../../tests/asic/shift_feedback_tb.v) 通过 2 次延迟加载、8 次写回和 91 个中间步骤检查。[分支测试](../../tests/asic/branch_shared_tb.v) 通过 10,240 次判断，覆盖六种条件分支、两种跳转和两种不跳转的运算指令。
- 独立回归另通过 3,072 个移位场景、1,152 次乘法与普通 ALU 指令交错测试，以及 [RAW 互锁测试](../../tests/area_datapath/raw_interlock_tb.v)。独立测试输出保存在本机构建目录 `build/tester_v605/final_route1`。
- 默认版位流 `build/asic_v605_soc/impl/pnr/MuraxV4.fs` 的 SHA-256 为 `14c570298f53e7d6fc8d2ff4d38d8b67d61b2b67520478bf237a49c5c5af7f98`。未上板，未验证 IRQ 版。
