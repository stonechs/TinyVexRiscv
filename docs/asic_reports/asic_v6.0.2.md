# ASIC V6.0.2 逐位乘法与移位复用

2026-12-27，基于 [V6.0.1](asic_v6.0.1.md)（`4587900f`）。默认关闭 IRQ 和越界检查，保留 32 位定时器。目标为 Tang Nano 4K 的 GW1NSR-LV4CQN48PC6/I5。Gowin Education 1.9.11.03，布局与布线选项均为 2，系统时钟约束 27 MHz。

## 乘法如何复用移位器

[FazyShift](../../src/fazy/scala/FazyDatapath.scala) 和 [流水线译码](../../src/fazy/scala/FazyPipeline.scala) 支持 RV32I + Zmmul 的四条乘法指令。DIV、DIVU、REM 和 REMU 仍不支持。每条乘法占用 32 个未受外部阻塞的 EX 周期。原有 SLL、SRL 和 SRA 仍每拍移一位。

- 首拍低 32 位来自 rs1，高 32 位从零开始。每拍按低字的最低位选择 rs2 或零，与高字相加，再将结果和低字一起右移一位。加法结果的最低位移入低字最高位。EX 保留源寄存器地址，直接使用稳定的 rs2。
- MUL 返回低字，MULHU 返回无符号高字。MULH 对高字和 rs2 做符号扩展。MULH 和 MULHSU 在处理 rs1 的符号位时减去相应部分积，MULHSU 的 rs2 按无符号处理。
- 低字复用 EX→MEM 的 32 位写回寄存器和逐位右移通路。乘法和移位共用 5 位计数器、运行标志与 EX 暂停控制。乘法首拍计数从 0 回绕至 31。MEM 被阻塞时反馈字、高字和计数均保持。中间结果的 MEM valid 为 0，最后一步才允许提交。
- 高字和低字在迭代期间同时有效，需要单独保存高字。对比两版布线网表，CPU 唯一新增的 FF 组为 `execute_FazyShift_upper`（32 位）。另有一条 33 位加减链，包含进位或符号扩展位。未增加独立乘数寄存器、低字寄存器或计数器。

## 资源和时序

| 指标 | V6.0.0 | V6.0.1 | V6.0.2 | 较 V6.0.1 |
|---|---:|---:|---:|---:|
| CPU LUT | 426 | 432 | 531 | +99 |
| CPU FF | 135 | 103 | 135 | +32 |
| CPU ALU | 43 | 43 | 76 | +33 |
| CPU BSRAM / DSP | 2 / 0 | 2 / 0 | 2 / 0 | 0 / 0 |
| 整机 LUT | 693 | 695 | 797 | +102 |
| 整机 FF | 265 | 233 | 265 | +32 |
| 整机 ALU | 79 | 79 | 113 | +34 |
| 整机 BSRAM / DSP | 8 / 0 | 8 / 0 | 8 / 0 | 0 / 0 |
| 整机 CLS | 483 | 466 | 549 | +83 |
| 全局 Fmax（MHz） | 30.342 | 30.233 | 27.303 | −2.930 |
| Setup 最小余量（ns） | 4.080 | 3.961 | 0.206 | −3.755 |
| Hold 最小余量（ns） | 0.596 | 0.558 | 0.411 | −0.147 |

CPU 来自综合报告 `MuraxV4_syn_rsc.xml` 的 `system_cpu` 子树，整机来自布局布线报告 `MuraxV4.rpt.txt`。V6.0.2 的 FF 数回到 [V6.0.0](../asic_baseline.md) 水平。V6.0.0 的独立移位暂存器已在 V6.0.1 去掉。

本次布线 sys_clk 的 setup 和 hold 违例均为 0。27 MHz 下 setup 余量仅 0.206 ns。最紧路径从数据 RAM `gowinSp16_1/DO[7]` 的上升沿到 CPU 寄存器堆 `DI[29]` 的下降沿。各版 Fmax 均为单次整机布线结果，无法单凭差值判断乘法器自身的时序。

## RTL 跑分

CoreMark 为 Clang 23.1.5、ILP32、LTO、单次迭代。默认沿用 `-Os`，仅把目标从 `rv32i` 改为 `rv32i_zmmul`。Verilator 5.055 执行整机 RTL，检查状态和 APB 计时回读。下表乘法数按测量窗口中 EX 完成的乘法指令统计。频率对应的总分均由仿真折算，短测未满足正式 CoreMark 计分的 10 秒要求。

| CoreMark | 周期 | 退休指令 | RAW 停顿 | 乘法 | 每 MHz | @27 MHz | @各版 Fmax |
|---|---:|---:|---:|---:|---:|---:|---:|
| V6.0.0 / V6.0.1 RV32I -Os | 1,786,342 | 763,274 | 137,264 | 0 | 0.559803 | 15.11 | 16.99 / 16.92 |
| V6.0.2 RV32I -Os | 1,786,342 | 763,274 | 137,264 | 0 | 0.559803 | 15.11 | 15.28 |
| V6.0.2 Zmmul -Os | 1,512,106 | 355,852 | 81,896 | 9,468 | 0.661329 | 17.86 | 18.06 |
| V6.0.2 Zmmul -O3 | 952,992 | 250,881 | 62,563 | 9,468 | 1.049327 | 28.33 | 28.65 |

V6.0.1 与 V6.0.2 的 RV32I 固件 SHA-256 一致，运行周期不变。启用乘法后，同为 `-Os` 的 CoreMark 减少 274,236 周期（15.35%），每 MHz 提升 18.14%。考虑 Fmax 下降，按各版最高频率折算仍提升 6.69%。`-O3` 另有编译优化收益，不能全部归于乘法硬件。

Dhrystone 100 次采用 GCC 15.2.0、`-O3 -fno-inline`。各组固件内容一致，测量窗口中没有乘法指令，因此同频分数不变。

| Dhrystone | 周期 | 退休指令 | DMIPS/MHz | @27 MHz | @各版 Fmax |
|---|---:|---:|---:|---:|---:|
| V6.0.0 | 48,216 | 36,213 | 1.180421 | 31.87 | 35.82 |
| V6.0.1 | 48,216 | 36,213 | 1.180421 | 31.87 | 35.69 |
| V6.0.2 | 48,216 | 36,213 | 1.180421 | 31.87 | 32.23 |

### 与 Fazy V5.0.29 的 DSP 方案对照

用 `build/asic_compare_fazy` 的既有 V5.0.29 整机仿真器重跑上述两套 Zmmul 固件。两版在每组固件上的退休指令数和 RAW 停顿数相同。V5.0.29 的 CPU 使用一个 MULT36X36，整机计为 2 DSP，Fmax 为 30.878 MHz，资源详见[基线报告](../asic_baseline.md)。

| 同一 CoreMark 固件 | V5.0.29 周期 | V6.0.2 周期 | V5.0.29 每 MHz | V6.0.2 每 MHz | V5.0.29 @27 MHz | V5.0.29 @Fmax |
|---|---:|---:|---:|---:|---:|---:|
| Zmmul -Os | 488,594 | 1,512,106 | 2.046689 | 0.661329 | 55.26 | 63.20 |
| Zmmul -O3 | 345,058 | 952,992 | 2.898064 | 1.049327 | 78.25 | 89.49 |

V5.0.29 同时使用 DSP 加速乘法和移位。V6.0.2 的乘法和移位均逐位执行，因此两版的周期差包含两类操作的影响。

## 验证与复现

按 [README](../../README.md) 运行默认构建、固件、跑分和专项测试。已有布线结果时跳过构建。另两组对照和 FF 统计命令如下。

```powershell
./script/asic/firmware.ps1 -Rv32i
python -B script/asic/benchmark.py build/asic_v602_soc --rv32i
./script/asic/firmware.ps1 -CoreMarkO3
python -B script/asic/benchmark.py build/asic_v602_soc --coremark-o3
python -B script/asic/ff_inventory.py build/asic_v601_soc/impl/pnr/MuraxV4.vo
python -B script/asic/ff_inventory.py build/asic_v602_soc/impl/pnr/MuraxV4.vo
```

- [乘法专项](../../tests/asic/serial_mul_tb.v) 通过 64 组边界值和 128 组固定种子随机数，每组覆盖四种乘法。连同移位与乘法交错、目标与源寄存器重叠、x0 丢弃等，共检查 772 条乘法的执行拍数和 1,160 次寄存器写回。
- 逐位移位通过 384 次比较。[反馈测试](../../tests/asic/shift_feedback_tb.v) 通过延迟加载、8 次写回及 91 次中间步骤检查。[RAW 互锁](../../tests/area_datapath/raw_interlock_tb.v) 单独通过，记录 8 次停顿、1 次加载和 1 次存储。
- `build/asic_v602_soc/bench/` 下的 `results.json`、`rv32i_results.json`、`o3_results.json` 分别保存三组结果，`fazy_os.log` 和 `fazy_o3.log` 保存 V5 对照。
- 默认版位流 `impl/pnr/MuraxV4.fs` 的 SHA-256 为 `2e4f06a185e1b43d9eb7a23b40df00af0aad83db92f0def77b3789d5917af17f`。未上板，未验证 IRQ 版。资源和时序为 Gowin FPGA 结果。
