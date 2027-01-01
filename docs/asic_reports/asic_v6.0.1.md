# ASIC V6.0.1 移位与写回复用

2026-12-27，基于 [V6.0.0](../asic_baseline.md)（`606b4c4e`），默认配置关闭 IRQ 和越界检查，保留 32 位定时器。目标为 Tang Nano 4K 的 GW1NSR-LV4CQN48PC6/I5。Gowin Education 1.9.11.03，布局与布线选项均为 2，系统时钟约束 27 MHz。

## 数据通路

[FazyShift](../../src/fazy/scala/FazyDatapath.scala) 首拍从 SRC1 取数，后续从 MEM 输入端的 32 位写回寄存器读取上一步结果。原有的反馈选择器改接该寄存器，去掉独立的 `execute_FazyShift_value`。计数器和运行标志保持不变。

- [FazyPipeline](../../src/fazy/scala/FazyPipeline.scala) 在 MEM 可以前进的上升沿保存 EX 数据。上一条有效指令在此前的下降沿完成寄存器堆写回。若加载仍在等待响应，MEM 数据保持，EX 移位也不前进。
- 多拍移位期间 EX 保留指令，MEM 接收中间值且 valid 清零。最后一步才把有效指令传入 MEM。移位量 0 直接传递 SRC1，移位量 1 当拍完成。
- 两版布线网表的 CPU 寄存器分组仅差移位暂存的 32 个 FF。写回寄存器仍为 32 位，移位计数器 5 位，运行标志 1 位。

## 资源与时序

| 指标 | V6.0.0 | V6.0.1 | 变化 |
|---|---:|---:|---:|
| CPU FF | 135 | 103 | −32 |
| CPU LUT | 426 | 432 | +6 |
| CPU ALU / BSRAM / DSP | 43 / 2 / 0 | 43 / 2 / 0 | 0 |
| 整机 FF | 265 | 233 | −32 |
| 整机 LUT | 693 | 695 | +2 |
| 整机 ALU / BSRAM / DSP | 79 / 8 / 0 | 79 / 8 / 0 | 0 |
| 整机 CLS | 483 | 466 | −17 |
| 全局 Fmax（MHz） | 30.342 | 30.233 | −0.109 |
| Setup 最小余量（ns） | 4.080 | 3.961 | −0.119 |
| Hold 最小余量（ns） | 0.596 | 0.558 | −0.038 |

CPU 数据来自综合报告 `MuraxV4_syn_rsc.xml` 的 `system_cpu` 子树，整机来自 `MuraxV4.rpt.txt`。综合映射中 CPU 增加 6 LUT，murax 直属逻辑减少 6 LUT，GPIO 和 loader 子树各增加 1 LUT。两版 sys_clk 的 setup 和 hold 违例均为 0。V6.0.1 最小 setup 余量路径从 `FazyPipeline_saved_0_s0/Q` 到指令 RAM 的 `ram_ram_3/AD[9]`。频率来自各一次布线。

## 同固件 RTL 仿真

两版使用 SHA-256 一致的 RV32I 固件。CoreMark 使用 Clang 23.1.5 -Os -flto，Dhrystone 使用 GCC 15.2.0 -O3 -fno-inline。Verilator 5.055 运行后，两项状态和计时回读检查通过。CoreMark 单次短测未达到正式计分的 10 秒要求。频率对应的总分均由仿真折算。

| 指标 | V6.0.0 | V6.0.1 |
|---|---:|---:|
| CoreMark 周期 / 退休指令 | 1,786,342 / 763,274 | 1,786,342 / 763,274 |
| CoreMark/MHz | 0.559803 | 0.559803 |
| CoreMark @27 MHz | 15.11 | 15.11 |
| CoreMark @全局 Fmax | 16.99 | 16.92 |
| Dhrystone 100 次周期 / 退休指令 | 48,216 / 36,213 | 48,216 / 36,213 |
| DMIPS/MHz | 1.180421 | 1.180421 |
| DMIPS @27 MHz | 31.87 | 31.87 |
| DMIPS @全局 Fmax | 35.82 | 35.69 |

移位专项通过 128 组 SLL、SRL、SRA，共 384 次比较。两版均通过 [反馈与写回测试](../../tests/asic/shift_feedback_tb.v) 和 [RAW 互锁测试](../../tests/area_datapath/raw_interlock_tb.v)。反馈测试在 CPU 总线端延迟两次加载响应，覆盖相关和无关操作数、连续移位、0 位及 31 位边界，检查 8 次下降沿写回和 91 个中间步骤。未上板，未测试 IRQ 配置。

## 复现

在空的版本输出目录上按 [README](../../README.md) 运行构建、固件、跑分和移位测试。V6.0.0 的产物保留在 `build/asic_soc`，V6.0.1 使用 `build/asic_v601_soc`。检查 CPU 寄存器分组可运行以下命令。

```powershell
python -B script/fpga/ff_inventory.py build/asic_soc/impl/pnr/MuraxV4.vo
python -B script/fpga/ff_inventory.py build/asic_v601_soc/impl/pnr/MuraxV4.vo
```

V6.0.1 本次生成的 `impl/pnr/MuraxV4.fs` SHA-256 为 `72ff3dc7a49828c173d29833df887800d531c1f245cba13a130da95a3afdca42`。
