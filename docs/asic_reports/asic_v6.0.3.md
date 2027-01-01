# ASIC V6.0.3 乘法、移位和写回共用一个 32 位寄存器

2026-12-27，基于 [V6.0.2](asic_v6.0.2.md)（`39d04fdd`）。四条乘法仍各需 32 个未被外部阻塞的 EX 周期。与上版相比，整机省下 32 个 FF，增加 33 个 LUT 和 10 个 CLS。三套固件的运行周期均未改变。

## 数据通路

[FazyShift](../../src/fazy/scala/FazyDatapath.scala) 直接使用 EX 保持期间寄存器堆读出的 rs1 和 rs2。计数器从 31 递减到 0。首拍累加值为零，之后每拍从 EX→MEM 写回寄存器取上一步结果。通过计数器选择 rs1 的一位，置位时取 rs2 为本拍部分积，清零时取零。

| 指令 | rs1 位序 | 每拍运算 | 写回寄存器保存的值 |
|---|---|---|---|
| MUL | 31 → 0 | 累加值左移一位后加部分积 | 和的位 31 至 0 |
| MULHU | 0 → 31 | 无符号累加 | 和的位 32 至 1 |
| MULH | 0 → 31 | 有符号累加，最后一拍改为减法 | 和或差的位 32 至 1 |
| MULHSU | 0 → 31 | rs2 零扩展，最后一拍改为减法 | 和或差的位 32 至 1 |

MUL 的溢出位不会再影响低字。其余三条指令每拍丢弃一个已确定的低位，保留 33 位加减结果的高 32 位。MULH 对累加值与 rs2 做符号扩展。MULH 和 MULHSU 的 rs1 最高位权重为负，因此最后一拍减去该位对应的部分积。

乘法和移位仍共用 5 位计数器、运行标志与 EX 暂停控制。MEM 受阻时写回寄存器和计数器保持，中间结果不会作为有效指令提交。布线网表中，V6.0.2 的 `execute_FazyShift_upper` 组已消失，其余 CPU 寄存器组及数量与 [V6.0.1](asic_v6.0.1.md) 全部一致。位选择和累加方向的选择增加了组合逻辑。

## 资源与时序

默认关闭 IRQ 和越界检查，保留 32 位定时器。Tang Nano 4K，GW1NSR-LV4CQN48PC6/I5，Gowin Education 1.9.11.03，布局与布线选项均为 2，约束 27 MHz。

| 指标 | V6.0.1 无乘法 | V6.0.2 | V6.0.3 | 较 V6.0.2 |
|---|---:|---:|---:|---:|
| CPU LUT | 432 | 531 | 563 | +32 |
| CPU FF | 103 | 135 | 103 | −32 |
| CPU ALU | 43 | 76 | 76 | 0 |
| CPU BSRAM / DSP | 2 / 0 | 2 / 0 | 2 / 0 | 0 / 0 |
| 整机 LUT | 695 | 797 | 830 | +33 |
| 整机 FF | 233 | 265 | 233 | −32 |
| 整机 ALU | 79 | 113 | 113 | 0 |
| 整机 BSRAM / DSP | 8 / 0 | 8 / 0 | 8 / 0 | 0 / 0 |
| 整机 CLS | 466 | 549 | 559 | +10 |
| 全局 Fmax（MHz） | 30.233 | 27.303 | 30.643 | +3.340 |
| Setup 最小余量（ns） | 3.961 | 0.206 | 4.404 | +4.198 |
| Hold 最小余量（ns） | 0.558 | 0.411 | 0.414 | +0.003 |

CPU 数据来自综合报告 `MuraxV4_syn_rsc.xml` 的 `system_cpu`，整机数据来自布线报告 `MuraxV4.rpt.txt`。本次 sys_clk 的 setup 和 hold 违例均为 0。最紧 setup 路径从 CPU 寄存器堆 `DO[2]` 到指令 RAM `ram_ram_0/AD[10]`。Fmax 来自各版本单次布线，不能据此确定乘法器本身提速了多少。

## 同固件 RTL 跑分

V6.0.2 与 V6.0.3 的六个固件镜像和三份跑分 JSON 逐一比较 SHA-256，全部相同。CoreMark 使用 Clang 23.1.5、ILP32、LTO，单次迭代。Dhrystone 使用 GCC 15.2.0、`-O3 -fno-inline`，100 次。Verilator 5.055 整机仿真通过状态和 APB 计时回读检查。

| 测试 | 周期 | 退休指令 | 乘法次数 | 每 MHz | @27 MHz | V6.0.2 @27.303 MHz | V6.0.3 @30.643 MHz |
|---|---:|---:|---:|---:|---:|---:|---:|
| CoreMark RV32I -Os | 1,786,342 | 763,274 | 0 | 0.559803 | 15.11 | 15.28 | 17.15 |
| CoreMark Zmmul -Os | 1,512,106 | 355,852 | 9,468 | 0.661329 | 17.86 | 18.06 | 20.27 |
| CoreMark Zmmul -O3 | 952,992 | 250,881 | 9,468 | 1.049327 | 28.33 | 28.65 | 32.15 |
| Dhrystone（DMIPS） | 48,216 | 36,213 | 0 | 1.180421 | 31.87 | 32.23 | 36.17 |

默认 Zmmul `-Os` 与 V6.0.1 的 RV32I `-Os` 相比，CoreMark/MHz 提升 18.14%。V6.0.2 与 V6.0.3 同频成绩一致，按两次布线 Fmax 折算的总分相差 12.23%。板上默认时钟仍为 27 MHz。总分为仿真折算，CoreMark 短测未满足正式计分的 10 秒要求。

## 验证和复现

- [乘法专项](../../tests/asic/serial_mul_tb.v) 覆盖 64 组边界值、32 组逐位独热输入、128 组固定种子随机数，以及乘移连续执行和寄存器重叠。共检查 900 条乘法、每条 32 拍和 1,352 次写回。独立补测另通过 32 条含 x0 和寄存器重叠的乘法。
- 逐位移位通过 384 次比较。[反馈测试](../../tests/asic/shift_feedback_tb.v) 通过 2 次延迟加载、8 次写回和 91 个中间步骤检查。[RAW 互锁测试](../../tests/area_datapath/raw_interlock_tb.v) 单独通过，记录 8 次停顿、1 次加载和 1 次存储。
- 已生成默认版 FPGA 位流，未上板，未验证 IRQ 版。资源与时序文件均在 `build/asic_v603_soc/impl` 下，`pnr/MuraxV4.fs` 的 SHA-256 为 `3cea09c1e4322999d55b9cbc7d43aafdf218461f79cb2098e0a8435f98c39b9a`。

按 [README](../../README.md) 运行默认构建、固件、跑分和专项测试。已有布线结果时跳过构建。另两套固件和 FF 统计可运行以下命令。

```powershell
./script/fpga/firmware.ps1 -Rv32i
python -B script/fpga/benchmark.py build/asic_v603_soc --rv32i
./script/fpga/firmware.ps1 -CoreMarkO3
python -B script/fpga/benchmark.py build/asic_v603_soc --coremark-o3
python -B script/fpga/ff_inventory.py build/asic_v602_soc/impl/pnr/MuraxV4.vo
python -B script/fpga/ff_inventory.py build/asic_v603_soc/impl/pnr/MuraxV4.vo
```
