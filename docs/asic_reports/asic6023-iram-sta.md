# AsicNano 下降沿取指实验的乘法选择器时序例外

2026-12-28，`exp/asic6023-iram`，RTL 基线 [30d17263](asic6023-iram.md)。保留默认 27 MHz 约束、布局 2、布线 1，Gowin Education 1.9.11.03，GW1NSR-LV4CQN48PC6/I5。仅调整独立构建的 SDC，未改 RTL 和板级公共约束。

## 例外边界

[FazyDatapath.scala](../../src/fazy/scala/FazyDatapath.scala) 的 `Cells.leaf` 用常量选择专用 MUX 的 I1。逐个核对布线网表，16 个 MUX2_LUT5 的 S0 均由 VCC 驱动，I1 连接寄存器堆读端口 RS1[0..15]，I0 连接写回 DI[16..31]。Gowin 的 prim_sim.v 真值表表明 S0 为 1 时 I0 的任何变化均不影响 O。此结论只适用于对应的未选中输入。写回总线、I1、选择树输出、跨边沿路径和时钟仍正常检查。

[iram_sta.py](../../script/asic/iram_sta.py) 从已布线网表查找实例，向独立副本追加 16 条逐引脚命令。例如本次的 RS1[6] 对应以下一条。

```tcl
set_false_path -through [get_pins {murax/system_cpu/wideMux_167/I0}]
```

本轮实际编号为 161 至 176。工具可能随 RTL 改动重新编号，因此不把这些数字固定到公共 SDC。脚本核实输入映射和 16 个实例的唯一性，重新运行 Gowin，再检查逻辑网表和每条例外是否生效。若任何检查失败，应丢弃该次结果。

## 结果

| 指标 | 原约束 | 排除 16 个 I0 后 |
|---|---:|---:|
| 整机 Fmax，Gowin HTML | 14.272 MHz | 17.295 MHz |
| 最差建立余量 | −16.514 ns | −10.391 ns |
| 建立总负余量 | −1,937.066 ns | −1,026.462 ns |
| 建立违例端点 | 165 | 165 |
| 最小保持余量 | +0.558 ns | +0.558 ns |
| 保持违例端点 | 0 | 0 |
| 最差 25 条建立路径中经过所列 I0 的数量 | 25 | 0 |
| CPU LUT / FF / ALU / MUX | 261 / 55 / 32 / 200 | 261 / 55 / 32 / 200 |
| 整机 LUT / FF / ALU / MUX | 494 / 182 / 67 / 224 | 494 / 182 / 67 / 224 |
| CPU / 整机 LUT+ALU+MUX | 493 / 785 | 493 / 785 |
| CPU / 整机 BSRAM | 2 / 8 | 2 / 8 |
| CPU / 整机 DSP | 0 / 0 | 0 / 0 |
| 可定位 CPU CLS，含共用 | 255 | 257 |
| 整机 CLS | 402 | 411 |
| CoreMark -O3 按各自 Fmax 折算 | 15.57 | 18.87 |
| Dhrystone 100 按各自 Fmax 折算，DMIPS | 11.00 | 13.33 |

Gowin 用同一份 RTL 重做布局布线和 STA。前后去掉文件头的 .vo 一致，.db 和位流内容不同。21.18% 是两次实现的报告频率差，包含布局布线的影响。27 MHz 仍未收敛。CPU CLS 从布线位置去重，分别有 42、40 个和外围共用，另有 5、4 个整机 CLS 无法归属。跑分按上轮同一 RTL 的仿真短测 1.090980 CoreMark/MHz 和 0.770927 DMIPS/MHz 折算，未上板。ASIC RTL 和两套库的 GE 输入不变，本次未重新综合 ASIC。

原报告最差 25 条建立路径均经过 wideMux_167/I0。新报告 16 条例外均显示 Actived，最差 25 条均经过 wideMux_190/S0。首条从指令 RAM bank 1 DO[4]（指令位 12）经乘法选位索引 bit 2、wideMux_190/S0、操作数选择、加法器进位链和计时器启动逻辑，到 counter[8] 的 RESET。数据延迟 28.848 ns，半周期预算 18.518 ns。S0 随指令和乘移状态变化，不适用恒定输入例外。CPU 内也有 −10.337 ns 的 FazyFetch_pending 建立路径，单独处理计时器无法解决全部问题。

## 固定布线的补充核对

本机 gw_sh 的 run 仅提供 syn、pnr、all。另用原约束导出 SDF，核对 .db、去掉注释的 .fs 和 .timing_paths 与原构建匹配。在同一份原始 SDF 上，从 32 个 IRAM DO 出发，按最大延迟累加 CLK 到 DO、INTERCONNECT 和组合 IOPATH，比较通往上升沿 FF 建立端点的路径。移除 16 个 I0 到 O 的弧之前和之后，最长路径的数据部分分别为 35.370 ns 与 27.825 ns。此估算未覆盖所有时钟、RAM 端点或 Gowin 的时序模型，不能据此给出固定布线的精确 Fmax。原报告的相应最差数据延迟为 34.970 ns。

## 复现

从工作树根目录运行，第二个参数必须是新目录。命令只写输出目录，保留原工程。运行前按 [原实验说明](asic6023-iram.md) 准备默认构建。

```powershell
python -B script/asic/iram_sta.py build/second build/sta_leaf/verified
```

本机主报告位于 `build/sta_leaf/verified/impl/pnr/MuraxV4.tr.html`，例外清单在同目录的 `MuraxV4.tr` 末尾，约束位于 `build/sta_leaf/verified/rtl/murax_tangnano4k_jtag.sdc`。原布线 SDF 和固定延迟核对结果位于 `build/sta_leaf/orig_sdf`，辅助代码在 `build/sta_leaf/sdf_audit.py`。原约束和新约束均复跑，分别复现两组布局和时序报告。

独立回归核实选择极性翻转、I0 与 I1 对调、错误的写回位和遗漏实例都会被脚本拒绝。新网表无 SDF 仿真通过 902 次反馈检查，实际 SP 引导通过 99 次取指和 47 次 x28 写回。原约束的 Gowin 文本报告显示 14.273 MHz，HTML 显示 14.272 MHz。表格统一采用原实验使用的 HTML 口径。
