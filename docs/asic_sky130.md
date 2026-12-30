# AsicNano 的 SkyWater 130 nm 等效门数

2026-12-30 · [V6.0.33](asic_reports/asic_v6.0.33.md) 与 [V6.0.34](asic_reports/asic_v6.0.34.md) · SKY130 HD，TT、1.80 V、25 °C

**CPU 为 1,750 GE，整机为 3,355 GE**，此处将寄存器堆及其同步读端口单列。若寄存器堆也用标准单元实现，CPU 增至 15,630 GE，整机增至 17,240 GE。整机已经包含 CPU。

## 同一份 RTL 的三库对照

各版使用自己的 `asic_v6033_compact25_soc` 和 `asic_v6034_compact25_soc` 正式构建，PC13、IRQ 和越界检查关闭、32 位计时器、RV32I + Zmmul。V6.0.34 调整了 Gowin 位置，未改变 RTL。两版的六个输入文件哈希逐项相同，其中 `MuraxJtag.v` 的 SHA-256 为 `e808e344cd8d1f293e728087d5632d6de0f3ad937da3fd9e7ca540543d257689`。各列按 **CPU / 整机** 列出整数 GE。

| 标准单元库 | 寄存器堆 | V6.0.33 | V6.0.34 |
|---|---|---:|---:|
| [Nangate45](asic_nangate45.md) | 单列 | 1,688 / 3,302 | 1,688 / 3,302 |
| [SAED32/28 RVT SS](asic_saed32.md) | 单列 | 1,576 / 3,067 | 1,576 / 3,067 |
| **SKY130 HD** | 单列 | 1,750 / 3,355 | **1,750 / 3,355** |
| Nangate45 | 展开 | 15,277 / 16,892 | 15,277 / 16,892 |
| SAED32/28 RVT SS | 展开 | 12,057 / 13,548 | 12,057 / 13,548 |
| **SKY130 HD** | 展开 | 15,630 / 17,240 | **15,630 / 17,240** |

GE 等于映射后的单元面积之和除以本库参考二输入与非门的面积。三个参考单元依次是 `NAND2_X1`、`NAND2X0_RVT` 和 `sky130_fd_sc_hd__nand2_1`。不同工艺的参考门尺寸不同，不能从 GE 的比例推算芯片物理面积之比。

## SKY130 HD 的组合与时序单元

两版结果相同。时序单元指触发器，包括带使能的触发器。各项按未取整的值分别四舍五入，组合与时序之和可能和总数相差 1 GE。

| 寄存器堆 | 范围 | 组合 GE | 时序 GE | 总 GE |
|---|---|---:|---:|---:|
| 单列 | CPU | 1,430 | 320 | 1,750 |
| 单列 | 整机 | 2,351 | 1,004 | 3,355 |
| 展开 | CPU | 6,606 | 9,024 | 15,630 |
| 展开 | 整机 | 7,533 | 9,708 | 17,240 |

CPU 单列时有 52 个触发器。展开后，`sky130_fd_sc_hd__edfxtp_1` 从 7 个增至 1,095 个，净增 1,088 个，恰好对应 32 × 32 位存储和两路 32 位同步读端口。仅时序单元就增加 8,704 GE，另有读选择和写译码等组合开销。若改用定制寄存器堆，需要单独取得该宏的实际面积。

两种口径都排除 6 个 SP 存储硬宏、GW_JTAG 和 PLLVR，保留总线、加载器、GPIO、计时器和复位逻辑。未引入 SRAM 宏模型、时钟树、布线寄生或版图利用率。本次只评估逻辑面积，FPGA 的 Fmax 和早期 Nangate45 的时序估算均不适用于 SKY130。

## 如何复现和检查

按[环境说明](environment.md)准备固定版本的 [SKY130 HD Liberty](https://github.com/The-OpenROAD-Project/OpenROAD-flow-scripts/tree/e6d1da77a540ea5a06ab35155dd2dccda34c57bf/flow/platforms/sky130hd/lib)。在已有的 Gowin 构建目录上运行以下命令，无需重新布线。

~~~powershell
python -B script/asic/nangate45.py build/asic_v6033_compact25_soc --tech sky130
python -B script/asic/nangate45.py build/asic_v6034_compact25_soc --tech sky130
~~~

[映射脚本](../script/asic/nangate45.py)使用 Yosys 0.71+50 和 ABC。先校验库文件，再从同一份[综合设计](../script/asic/nangate45.ys)分别保留和展开寄存器堆。初次直接加载原库时，ABC 将部分普通逻辑映射为多电源域隔离单元。正式结果按 [OpenROAD 的 SKY130 HD 配置](https://github.com/The-OpenROAD-Project/OpenROAD-flow-scripts/blob/e6d1da77a540ea5a06ab35155dd2dccda34c57bf/flow/platforms/sky130hd/config.mk)排除 `probe*` 和 `lpflow_*`。两种映射均检查最终单元清单，发现禁用单元即停止。

每个构建的 `sky130/` 目录中，`yosys.log` 记录映射过程，`logic.json` 和 `with_rf.json` 记录两个口径的单元数量，`area.json` 保存输入哈希、参考门及复算结果。脚本逐类累加原库的单元面积，并根据 Liberty 的 `ff` 组独立复核时序单元面积，两项都必须与 Yosys 统计一致。
