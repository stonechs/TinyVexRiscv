# V4.8.57 合并数据 RAM 写入选择，重排 Load 低 4 位

基于 area 的 V4.8.56（f2fd3486），保留 CSR、RAS、双路旁路、DSP 乘移、32 位定时器和 JTAG 协议。正式交付使用 SpinalHDL 直接生成的 RTL，未改固件或流水级。本轮无独立功能修复。

|指标|V4.8.56|V4.8.57|变化|
|---|---:|---:|---:|
|CPU 综合 LUT|518|493|−25（−4.83%）|
|CPU FF / ALU|102 / 42|102 / 42|0 / 0|
|整机布线 LUT|725|699|−26（−3.59%）|
|整机 FF / ALU|231 / 77|231 / 77|0 / 0|
|整机 Logic|802|776|−26|
|整机 CLS|553|545|-8|
|BSRAM / DSP|8 / 2|8 / 2|0 / 0|
|CPU / 整机 MUX2_LUT5|105 / 168|105 / 168|0 / 0|
|CPU / 整机 MUX2_LUT6|0 / 0|4 / 20|+4 / +20|
|全局 Fmax（MHz）|27.054|27.086|+0.032|

[网表分类](lut_v4857.csv)按实例名称和连接统计。Store 由 25 降到 9 LUT，Load 由 34 降到 29 LUT。剩余 4 个 CPU LUT 的净变化来自共享逻辑重新映射。整机综合 LUT 为 698，布线后为 699。专用级联选择器的使用量上升，已单列。它们不计入 Gowin 报告中的 LUT 数。

## 实现与边界

- [AreaSoC.scala](../../src/area/scala/AreaSoC.scala) 从前递后的 RS2 引出高半字。低半字沿用 DBus 的字节格式，每一位用两个 MUX2_LUT5 分别选出 CPU 或加载器的低、高半字。用 16 个 MUX2_LUT6 在数据 RAM 入口执行半字复制。只有 CPU 的 SB 和 SH 需要复制，SW 和 JTAG 均使用原高半字。字节写使能、APB 和 DBus 对外格式不变。
- [AreaDatapath.scala](../../src/area/scala/AreaDatapath.scala) 对位 0 至 3 使用两组选择结果。加载通道 0 或 1 时取第一组的对应字节，否则取第二组的高半字内字节或普通 DSP 结果。位 4 至 7、符号扩展、地址低位与阻塞协议沿用原版。固定目标配置可能缺少输入 LUT，[生成器](../../src/area/scala/GenerateArea.scala) 为该配置保留原路径。
- 板载时钟和 PLL 保持 27 MHz。将 sys_clk 的布局目标从 37.037 ns 收紧到 36 ns，数据 RAM、APB、DSP 至指令 RAM 地址的定向上限依次为 37.037、37、36 ns。Gowin 布局 / 布线选项为 2 / 2。Setup、Hold 最小余量为 +0.118、+0.558 ns，违规端点均为 0。最差 Setup 路径从 `murax/system_spRam/gowinSp16_1/DO[15]` 到 `murax/system_instructionRam/ram_ram_0_0_s/AD[6]`。三组定向余量为 +0.118、+0.256、+0.415 ns。布局目标 27.778 MHz 高于 Fmax，Gowin 频率栏标红。SDC 时钟与 27 MHz PLL 的差异触发 TA1123。两组显式最大延迟大于 36 ns，验收按 27 MHz 进行。

## 实验

[实验清单](experiments_v4857.csv)共 198 条，含原版、RTL 初筛、SpinalHDL 构建与布局、正式复建。目录为 D:/CodexWork/Vex/experiments/area4857。初筛结果只用于选择方向，正式结论以 v4857_soc 为准。scala 后的数字表示分组位数，o 表示先生成全部低一级选择器。

|方案|CPU LUT|整机 LUT|CLS|MHz|Setup 违规端点|
|---|---:|---:|---:|---:|---:|
|v4856_soc|518|725|553|27.054|0|
|nstw|497|723|557|25.921|26|
|uljtw|483|692|571|25.695|47|
|r|501|705|540|25.295|44|
|rb|491|697|545|24.978|57|
|rb4|492|698|538|27.022|0|
|rb5|494|699|539|27.880|0|
|scala4|493|699|550|25.889|45|
|v4857_soc|493|699|545|27.086|0|

- s/t/w 为 Store 的第 1/2/3 个高字节直接改用 LUT5 选择器，部分组合因级联缺少 LUT 驱动触发 CK3001。n 改用普通加载器选择，j 尝试共享扫描移位输入，u/l/h 分别改变半字高字节和低、高半字的字节选择。部分组合 CLS 增长，均未合入。
- r 合并 Store 与 JTAG，b/c 分别把低、高半字与 DSP 分组。后缀数字为低字节参与分组的位数，缺省 8 位。最终保留 rb4 的结构。Scala 生成后网表与初筛不同，重新布局并用正式工程独立复建，核对位流有效载荷一致。

同一终点受多组约束时，Gowin 的全局频率栏可能遗漏较慢的路径。实验表附每组定向余量，以及按 37.037 ns 复核后的最小余量估计。比如 DSP 设为 34.35 ns 的一组汇总为 27.558 MHz，单独查看 RAM 路径仍超出 0.244 ns，已排除。另一组报告为 27.791 MHz，RAM 余量只有 0.088 ns，且占 549 CLS。正式版占 545 CLS，留给 RAM 的余量更大。构建脚本逐组输出结果。

## 性能与验证

|用例|周期|退休指令|每 MHz|27 MHz 总分|Fmax 总分|
|---|---:|---:|---:|---:|---:|
|CoreMark 单次|260,113|250,881|3.8445|103.80|104.13|
|Dhrystone 100 次（DMIPS）|38,215|36,213|1.4893|40.21|40.34|

两项周期及退休数与 V4.8.56 一致，raw 与 dspRaw 都为 0。总分按 RTL 仿真周期折算。CoreMark 单次受控镜像不满足正式 10 秒计分要求。编程器检查没有发现 USB Debugger 通道 0，未做上板验证。未采集 RTL 覆盖率。

[回归记录](regression_v4857.json)共 37/37 通过，单元 15、集成 8、形式验证 12、静态检查 1、构建检查 1。另测 RAM、GPIO、Timer 三种固定目标配置，6/6 通过，共 21,480 次检查。仿真与正式交付的 RTL、固件及 RAM 初始化文件哈希一致。正式复建后再次执行构建检查、Load 和 Store 等价证明、JTAG 接管及静态检查，5 项全部通过。

[新增 Store 等价证明](../../tests/v4857/store_equivalence.py)对任意指令、前递 RS2、JTAG 写字和 RAM 归属比较新旧整机的 32 位 RAM 写数据。Load 的 SAT 检查覆盖所有地址低位、格式、原始数据和普通结果。去掉加载器优先级、将 RS2 高半字错接低半字、忽略 Load 高半字通道，三项负对照均找到反例。

## 复现

~~~powershell
./build.ps1 -V4857
python -B script/release_v4857/test.py
python -B script/release_v4857/test_options.py --output ../experiments/area4857/options_recheck
python -B script/release_v4857/lut_breakdown.py
~~~

网表对比需保留两版构建目录。V4.8.56 构建入口已固定到原版 Scala 提交。

[交付件](../../dist/V4.8.57/README.md) · [历版对比](../benchmark_reports/area_performance.md)
