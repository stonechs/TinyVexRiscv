# ASIC V6.0.7 的 MUL 提前结束

2026-12-27，基于 [V6.0.6](asic_v6.0.6.md)（`9eda5af2`）。CPU 增加 10 LUT，整机增加 11 LUT，FF、ALU、BSRAM 和 DSP 数量均不变。CoreMark `-O3` 整机 RTL 短测节省 209,312 周期，每 MHz 得分提高 27.54%。Dhrystone 100 次没有执行乘法，周期数不变。

## 工作原理

[FazyShift](../src/fazy/scala/FazyDatapath.scala) 仍在首拍处理 rs1 的 bit 31。若高位全零，累加器此时为零，继续处理零位只会得到零。首拍直接把下一位索引设为 6、14 或 30，这三个索引的低三位均为 110，只覆盖原计数器的高两位即可。首拍选择、32 位加减法器和反馈寄存器保持原样。

| rs1 的无符号值 | 第二拍处理的位 | MUL 有效 EX 拍数 | CoreMark 次数 | 节省周期 |
|---|---:|---:|---:|---:|
| 0～127 | 6 | 8 | 8,236 | 197,664 |
| 128～32,767 | 14 | 16 | 728 | 11,648 |
| 32,768～0xffffffff | 30 | 32 | 504 | 0 |
| 合计 | | 平均 9.89 | 9,468 | 209,312 |

分档仅取决于 rs1。最高位为 1 的输入走 32 拍。MULH、MULHSU、MULHU 仍从最低位开始并在第 33 拍完成最后一次右移。移位量 N 仍用 N+1 拍。以上拍数不含外部阻塞，只有 EX 获准推进才更新计数器。

在本机 `build/asic_v607_mul_profile` 用附加跟踪的仿真测试台再次运行相同 RTL。按执行顺序核对 V6.0.6 和 V6.0.7 的操作类型、PC、rs1、rs2、结果，9,468 条记录全部一致，均为 MUL。逐条检查新拍数与低 32 位乘积，乘法总有效拍数从 302,976 降至 93,664。总节省与整机周期差一致。其他程序的收益取决于乘法占比及 rs1 分布。

## 资源与时序

默认关闭 IRQ 和越界检查，保留 32 位定时器。目标 Tang Nano 4K，GW1NSR-LV4CQN48PC6/I5，Gowin Education 1.9.11.03。两版均为布局 2、布线 1，时钟约束 27 MHz。CPU 取 `impl/gwsynthesis/MuraxV4_syn_rsc.xml` 的 system_cpu，整机取 `impl/pnr/MuraxV4.rpt.txt`。

| 指标 | V6.0.6 | V6.0.7 | 变化 |
|---|---:|---:|---:|
| CPU LUT | 350 | 360 | +10 |
| CPU FF / ALU | 103 / 43 | 103 / 43 | 0 / 0 |
| CPU BSRAM / DSP | 2 / 0 | 2 / 0 | 0 / 0 |
| 整机 LUT | 606 | 617 | +11 |
| 整机 FF / ALU | 233 / 79 | 233 / 79 | 0 / 0 |
| 整机 BSRAM / DSP | 8 / 0 | 8 / 0 | 0 / 0 |
| 整机 CLS | 455 | 454 | −1 |
| 全局 Fmax（MHz） | 27.119 | 27.059 | −0.060 |
| Setup 最小余量（ns） | 0.163 | 0.081 | −0.082 |
| Hold 最小余量（ns） | 0.558 | 0.558 | 0 |

CPU 布线网表中 LUT4、LUT3、LUT2 分别变化 +5、+6、−1。sys_clk 的 setup 和 hold 违例均为零，setup 余量较小。最长路径仍从 FazyPipeline_saved_10 经乘法选位、B 端、加减进位链、分支和 PC 逻辑到指令 RAM 的 ram_ram_3/AD[3]。相同 RTL 下，布局 1 和 2 在布线 1 均为 27.059 MHz，在布线 2 均为 27.061 MHz，保留原版参数以便直接比较。

## 同固件整机仿真

两版 CoreMark 和 Dhrystone 的二进制固件分别比对 SHA-256，均一致。CoreMark 使用 RV32I + Zmmul、Clang 23.1.5、ILP32、`-O3 -flto`，单次迭代。Dhrystone 使用 GCC 15.2.0、`-O3 -fno-inline`、100 次。Verilator 5.055 检查 RAM 状态及 APB 计时回读。频率总分按仿真周期折算，CoreMark 短测未达到正式计分所需的 10 秒。

| 指标 | V6.0.6 | V6.0.7 |
|---|---:|---:|
| CoreMark 周期 / 退休指令 | 969,214 / 250,881 | 759,902 / 250,881 |
| CoreMark 乘法次数 / RAW 停顿 | 9,468 / 62,563 | 9,468 / 62,563 |
| CoreMark/MHz | 1.031764 | 1.315959 |
| CoreMark @27 MHz | 27.86 | 35.53 |
| CoreMark @各版 Fmax | 27.98 | 35.61 |
| Dhrystone 周期 / 退休指令 | 49,216 / 36,213 | 49,216 / 36,213 |
| Dhrystone 乘法次数 / RAW 停顿 | 0 / 6,501 | 0 / 6,501 |
| DMIPS/MHz | 1.156437 | 1.156437 |
| DMIPS @27 MHz | 31.22 | 31.22 |
| DMIPS @各版 Fmax | 31.36 | 31.29 |

## 验证与复现

按 [README](../README.md) 运行，默认输出目录为 `build/asic_v607_soc`。本机编译仿真模型时采用[低空间构建方法](known_failures.md)。跑分结果为 `bench/o3_results.json`。

- [乘移测试](../tests/asic/serial_mul_tb.v) 在 127/128、32767/32768 边界、延迟加载、寄存器别名和 x0 条件下检查时长与结果。8、16、32、33 拍各覆盖 32、10、190、684 次，共 916 次乘法、2,131 次写回。
- 汇编移位、96 个反馈中间步骤、10,240 次分支判断、RAW 互锁通过。独立回归另通过 3,072 个移位场景与 1,152 次乘法交错测试，日志见本机 `build/tester_v607`。
- [布线后网表功能仿真](../tests/asic/routed_feedback_tb.v) 通过 902 次检查，包含分档边界和物理寄存器堆写使能。未加载 SDF，时序依据静态时序报告。
- 默认位流 `impl/pnr/MuraxV4.fs` 的 SHA-256 为 `c8bc45cce7e3820b2fab6fc3c7868f797aa68dbd1c8bbb8b25a0e6537c19fa00`。未上板，未构建 IRQ 版。
