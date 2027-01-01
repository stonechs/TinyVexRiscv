# ASIC V6.0.4 乘法复用整数加减法器

2026-12-27，基于 [V6.0.3](asic_v6.0.3.md)（`43dddaa5`）。移除乘法专用的 33 位加减链。四条乘法指令仍各占用 32 个未受外部阻塞的 EX 周期。CPU 比上版少 33 个 ALU，多 9 个 LUT。整机少 22 个 CLS，27 MHz 下 setup 余量为 0.722 ns。

## 共享通路

[FazySrc 和 FazyShift](../../src/fazy/scala/FazyDatapath.scala) 在 EX 共用一条 32 位进位链。乘法执行期间 EX 保留当前指令，下一条整数指令不会同时使用加法器。

- A 端在原整数操作数和乘法累加值之间选择。累加值首拍为零，之后来自 EX→MEM 写回寄存器。MUL 在加法前左移一位，三条取高位的乘法直接使用累加值。
- B 端沿用原来的寄存器、立即数和 PC 选择电路。当前 rs1 位为零时，乘法将 B 端清零，否则选 rs2。乘数位索引只依赖计数、运行标志和指令类型，避免从 B 端反馈到其选择信号。
- MUL 直接用普通 ADD 写回。高位乘法每拍右移一位，写入结果的位 32 至 1。减法进位表示无借位，所以扩展位先取进位与减法控制的异或。仅 MULH 需要再异或两个输入的符号位。MULH 和 MULHSU 处理 rs1 的符号位时执行减法。

沿布线仿真网表 `MuraxV4.vo` 的 CIN/COUT 连接检查，CPU 原有 11 位取指地址链、32 位整数链和 33 位乘法链。V6.0.4 仅保留前两条。CPU 与无乘法的 [V6.0.1](asic_v6.0.1.md) 相比多 140 个 LUT，FF、ALU、BSRAM、DSP 数量均相同。

## 资源与时序

默认配置关闭 IRQ 和越界检查，保留 32 位定时器。目标 Tang Nano 4K，GW1NSR-LV4CQN48PC6/I5。Gowin Education 1.9.11.03，布局与布线选项均为 2，约束 27 MHz。

| 指标 | V6.0.1 无乘法 | V6.0.3 | V6.0.4 | 较 V6.0.3 |
|---|---:|---:|---:|---:|
| CPU LUT | 432 | 563 | 572 | +9 |
| CPU FF | 103 | 103 | 103 | 0 |
| CPU ALU | 43 | 76 | 43 | −33 |
| CPU BSRAM / DSP | 2 / 0 | 2 / 0 | 2 / 0 | 0 / 0 |
| 整机 LUT | 695 | 830 | 840 | +10 |
| 整机 FF | 233 | 233 | 233 | 0 |
| 整机 ALU | 79 | 113 | 79 | −34 |
| 整机 BSRAM / DSP | 8 / 0 | 8 / 0 | 8 / 0 | 0 / 0 |
| 整机 CLS | 466 | 559 | 537 | −22 |
| 全局 Fmax（MHz） | 30.233 | 30.643 | 27.536 | −3.107 |
| Setup 最小余量（ns） | 3.961 | 4.404 | 0.722 | −3.682 |
| Hold 最小余量（ns） | 0.558 | 0.414 | 0.411 | −0.003 |

CPU 取综合报告 `MuraxV4_syn_rsc.xml` 的 `system_cpu`，整机取布线报告 `MuraxV4.rpt.txt`。整机综合 ALU 为 108 → 75，减少 33 个，另有 32 个定时器 ALU 保持不变。整机布线资源计数为 113 → 79，减少 34 个。两种口径相差的 1 个增量未归入乘法 RTL。

本次 sys_clk 的 setup 和 hold 违例均为 0。最紧 setup 路径从 `FazyPipeline_saved_11_s0/Q` 出发，经 `FazySrc_rs`、`upperFill`、共享加法器 `addSubBit_24` 至 `addSubBit_42`、分支判断，最终到指令 RAM `ram_ram_3/AD[12]`。两版 Fmax 均为单次整机布线结果。

## 同固件 RTL 跑分

两版六个固件镜像及三份结果 JSON 的 SHA-256 逐一相同。CoreMark 用 Clang 23.1.5、ILP32、LTO，单次迭代。Dhrystone 用 GCC 15.2.0、`-O3 -fno-inline`，100 次。Verilator 5.055 整机仿真通过状态和 APB 计时回读检查。

| 测试 | 周期 | 退休指令 | 乘法次数 | 每 MHz | @27 MHz | V6.0.3 @30.643 MHz | V6.0.4 @27.536 MHz |
|---|---:|---:|---:|---:|---:|---:|---:|
| CoreMark RV32I -Os | 1,786,342 | 763,274 | 0 | 0.559803 | 15.11 | 17.15 | 15.41 |
| CoreMark Zmmul -Os | 1,512,106 | 355,852 | 9,468 | 0.661329 | 17.86 | 20.27 | 18.21 |
| CoreMark Zmmul -O3 | 952,992 | 250,881 | 9,468 | 1.049327 | 28.33 | 32.15 | 28.89 |
| Dhrystone（DMIPS） | 48,216 | 36,213 | 0 | 1.180421 | 31.87 | 36.17 | 32.50 |

同频性能保持不变，按各版 Fmax 折算的总分下降 10.14%。板上默认时钟仍为 27 MHz。总分为仿真折算值，CoreMark 短测未满足正式计分的 10 秒要求。

## 验证与复现

- [乘法专项](../../tests/asic/serial_mul_tb.v) 保留连续乘法测试，并在一半输入组内插入 ADD、SUB、SLT 和 SLTU。共 224 对输入、900 次乘法、1,800 次写回，检查每条乘法的执行拍数和结果。独立补测另通过 1,152 次乘法和普通整数、立即数指令交错测试，共 3,600 次写回。
- 逐位移位通过 384 次比较。[反馈测试](../../tests/asic/shift_feedback_tb.v) 通过 2 次延迟加载、8 次写回和 91 个中间步骤检查。[RAW 互锁](../../tests/area_datapath/raw_interlock_tb.v) 单独通过，记录 8 次停顿、1 次加载和 1 次存储。
- 已生成默认版 FPGA 位流，未上板，未验证 IRQ 版。`build/asic_v604_soc/impl/pnr/MuraxV4.fs` 的 SHA-256 为 `0de0224dd7e4ba7a6e6272ed18cd3d5eb2ede8ebd47fe45c334359c0b57544ed`。

按 [README](../../README.md) 运行默认构建、固件、跑分和专项测试。已有布线结果时跳过构建。另两套固件及 FF 统计可运行以下命令。

```powershell
./script/fpga/firmware.ps1 -Rv32i
python -B script/fpga/benchmark.py build/asic_v604_soc --rv32i
./script/fpga/firmware.ps1 -CoreMarkO3
python -B script/fpga/benchmark.py build/asic_v604_soc --coremark-o3
python -B script/fpga/ff_inventory.py build/asic_v604_soc/impl/pnr/MuraxV4.vo
```
