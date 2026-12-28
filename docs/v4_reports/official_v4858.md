# V4.8.58 · Load 写回第 2 字节选择

基于 area 提交 `d9919114`。按 CPU 和整机 LUT 优先选择，保留 CSR、RAS、双路旁路、DSP 乘移、32 位定时器、JTAG 协议、流水级及原固件。未改处理器指令行为。修复了目录迁移后历史对照构建找不到总线和存储器源码的问题。

|指标|V4.8.57|V4.8.58|变化|
|---|---:|---:|---:|
|CPU 综合 LUT|493|489|−4（−0.81%）|
|CPU FF / ALU|102 / 42|102 / 42|0 / 0|
|FullSOC(CPU+JTAG+外设)LUT 布线后|699|695|−4（−0.57%）|
|整机 FF / ALU|231 / 77|231 / 77|0 / 0|
|整机 Logic|776|772|−4|
|整机 CLS|545|552|+7（+1.28%）|
|BSRAM / DSP|8 / 2|8 / 2|0 / 0|
|CPU / 整机 MUX2_LUT5|105 / 168|113 / 176|+8 / +8|
|CPU / 整机 MUX2_LUT6|4 / 20|12 / 28|+8 / +8|
|全局 Fmax（MHz）|27.086|27.414|+0.328|

**取舍**　专用选择器级联对相邻逻辑单元有布局要求。LUT 降低，实际占用的 CLS 增加。若器件受 CLS 限制，V4.8.57 的占用更低。整机综合为 694 LUT，布线后为 695 LUT。两版均使用 Gowin Education 1.9.11.03，器件 GW1NSR-LV4CQN48PC6/I5。

## 实现

[AreaDatapath.scala](../../src/area/scala/AreaDatapath.scala) 直接从 SpinalHDL 生成交付 RTL。写回位 15 至 8 需要处理半字内的高字节。旧版每位先经过一个普通 LUT，再与 DSP 结果选择。新版用 MUX2_LUT5 连接 RAM 和外设已有的读回 LUT，地址低两位等于 2 时取原始位 31 至 24，其他情况取位 15 至 8。另一条 MUX2_LUT5 支路直通 DSP 结果，满足上一级 MUX2_LUT6 的输入要求。最后一级按原有使能选择，保留 LB、LBU 填充及未对齐输入的原行为。固定目标配置可能没有读回 LUT，沿用原路径。

[网表分组](lut_v4858.csv)中 Load 从 29 降到 22 LUT。原有 8 个逐位选择 LUT 消失，增加 1 个公共选择条件。其余组重新映射净增 3 LUT，合计少 4 LUT。JTAG 层级合计保持 113 LUT。分组按网表实例名称及连线统计，共享逻辑的归属可能随综合变化。

## 性能和回归

|基准|周期|退休指令|每 MHz|27 MHz 总分|Fmax 折算总分|
|---|---:|---:|---:|---:|---:|
|CoreMark 单次|260,113|250,881|3.8445|103.80|105.39|
|Dhrystone 100 次（DMIPS）|38,215|36,213|1.4893|40.21|40.83|

原始受控固件仿真中两项周期和退休数与基线相同，raw 和 dspRaw 均为 0。CoreMark 单次未达到官方 10 秒计分要求。总分按频率折算。未上板测试，未采集 RTL 覆盖率。

[回归记录](regression_v4858.json)最终通过 37/37，包含单元 15、集成 8、形式 12、静态 1、构建 1。首轮 35 项通过，CSR 和访存对照测试因 V4.8.24 的四个旧文件路径失效未能启动。生成器改为从原提交 08fda206 提取配套源码后，参考 RTL 哈希与预期一致，两项重试分别匹配 153、920 个退休及存储事件。首轮及两次重试合计 575.023 秒。原记录和重试日志分别保存。另验证 RAM、GPIO、Timer 固定目标配置 6/6，共 21,480 次检查。

正式复建后复查构建、Load 等价、数据通路、[布线连接及 27 MHz 时序](../../script/release_v4858/check_route.py)，4/4 通过。数据通路含 17,408 组 Load 与普通旁路检查及 14,336 组操作数检查。负对照中，故意接错上半字后，SAT 和布线检查均报错，时序检查也检出了注入的 Hold 违规。完整回归运行于 scalaU，正式构建与其 RTL、板级逻辑、内存初始化、固件均逐文件核对哈希。正式位流和 p04 仅生成时间注释不同。

## 布局和实验记录

[39 组结果](experiments_v4858.csv)含两组基线、17 组 RTL 初筛、19 组同一 SpinalHDL 生成版布局及 1 组正式复建。工作目录为 D:/CodexWork/Vex/experiments/area4858。初筛只比较资源及时序，未独立执行版本回归。

|方案|CPU LUT|整机 LUT|CLS|MHz|Setup 违规端点|
|---|---:|---:|---:|---:|---:|
|base / head|493|699|545|27.086|0|
|d0 取指偏移分项|498|703|541|27.780|0|
|j0 JTAG 字地址逐位自增|493|699|539|26.363|53|
|ju0 自增与 Load 组合|488|696|555|25.576|49|
|scalaU 原约束|489|695|554|27.863|0|
|p05 较高频率|489|695|557|28.889|0|
|p04 及正式版|489|695|552|27.414|0|

- base 取发布 RTL，head 用目录重排后的 area 重新生成。两者仅复位信号名中的源码行号不同，资源和时序一致。V4.8.57 构建入口现固定至发布提交 53cb272a，重新生成的 RTL 与交付件逐字节一致。
- u 和 v 分别用固定选择、双输入同值的 LUT5 传递 DSP 结果，w 只改位 15 至 12。s 改移位索引，b 和 c 分别重排分支比较和纠错，r 合并返回掩码，x 改低位立即数门控，h 提取 RAW 等待条件，dfix 同时试 d0 和 x。j0 与 k0 分别用推断和显式 LUT 实现 JTAG 地址装载与自增。组合方案用字母串表示。
- p01 至 p12 调整定向延迟和布局时钟，q1 至 q6 另试布局或布线选项。通过时序的同一 RTL 最少占 552 CLS。p04 在相同 CLS 的候选中保留了较大的 27 MHz 最差余量，选作正式配置。高频候选 p05 多用 5 CLS。表中 margin27_ns 是全局频率与各组定向延迟按板载周期复核后的最小估算余量。
- 正式版布局 / 布线选项 2 / 2，PLL 仍为 27 MHz。系统布局目标 36 ns，RAM、APB、DSP 至指令 RAM 地址限制依次为 36.5、37、36 ns，三组余量为 +0.023、+0.819、+0.495 ns。最差 Setup 从数据 RAM gowinSp16/DO[7] 至指令 RAM ram_ram_0_0_s/AD[13]。Setup / Hold 最小余量 +0.023 / +0.558 ns，违规端点均为零。布局时钟与 PLL 目标不同，Gowin 提示 TA1123。重新布局需再核查。

## 复现

~~~powershell
./build.ps1 -V4858
python -B script/release_v4858/test.py
python -B script/release_v4858/test_options.py --output ../experiments/area4858/options_recheck
python -B script/release_v4858/check_route.py build/v4858_soc
python -B script/record_area.py V4.8.58=build/v4858_soc
~~~

[网表分类脚本](../../script/release_v4858/lut_breakdown.py)需同时保留 V4.8.57 和 V4.8.58 构建目录。历史对照生成需要本地 Git 对象。打包脚本拒绝覆盖已有交付目录。

[交付件](../../dist/V4.8.58/README.md) · [历版对比](../benchmark_reports/area_performance.md)

## 专用选择器开关对照

V4.8.58 标签之后的 area 构建入口新增 `-DisableExplicitMuxLut`。省略开关时重新生成的 RTL 与 V4.8.58 交付件逐字节相同。关闭时仅把 `Cells.wide` 改成 `Mux(sel, b, a)`，原有 LUT4、ALU、DSP 及存储器原语保持不变。

~~~powershell
./build.ps1 -V4858 -GenerateOnly
./build.ps1 -V4858 -DisableExplicitMuxLut -GenerateOnly
python -B script/release_v4858/test_mux.py
~~~

| 同一 SDC、布局和布线选项 2 / 2 | 默认显式使用 | 关闭显式使用 |
|---|---:|---:|
| RTL 中 MUX2_LUT5 / MUX2_LUT6 | 176 / 28 | 0 / 0 |
| 布线后 MUX2_LUT5 / MUX2_LUT6 | 176 / 28 | 10 / 0 |
| CPU LUT / FF / ALU | 489 / 102 / 42 | 574 / 102 / 42 |
| 整机 LUT / FF / ALU | 695 / 231 / 77 | 868 / 231 / 77 |
| CLS | 552 | 565 |
| 全局 Fmax（MHz） | 27.414 | 22.863 |
| Setup / Hold 违规端点 | 0 / 0 | 86 / 0 |

Gowin 在关闭时自动推断的 10 个 MUX2_LUT5 全部位于取指路径。关闭配置完成综合、布线及位流生成，未满足 27 MHz。只对该配置执行 10 项专项检查，Load、Store、取指等价、PC 加法、共享乘移、写回、数据通路、JTAG 接管、静态检查和构建检查均通过。未重测跑分或上板。实验记录位于 `D:/CodexWork/Vex/experiments/area4858_mux`。
