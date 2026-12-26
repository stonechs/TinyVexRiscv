# fazy V5.0.23 DSP 写回与 LSU 读响应优化

基于 [V5.0.22](fazy_v5.0.22.md)（f2b2e2e1），本地标签为 `fazy-v5.0.23`。默认使用 `SocDsp=0`、`DspOutputReg=1`、`BoundsCheck=0`。保留独立 PC 进位链、原有流水级与暂停规则、存储容量、JTAG 和固件。没有单独的功能修复。

## 资源与性能

默认版 CPU 少 6 LUT（1.92%），整机少 4 LUT（0.78%），FF 和 ALU 不变。全局 Fmax 增加 0.596 MHz（1.92%）。代价是占用的逻辑簇增加 2 个（0.50%）。按默认配置减少 LUT、保持吞吐量的目标选用此版。若按 CLS 最少选择，V5.0.22 仍占优。

CPU 取 Gowin 综合报告的 system_cpu 子树，整机取布局布线报告，均按 LUT / FF / ALU 排列。Logic 为整机 LUT 加 ALU。四组均使用 2 DSP、8 BSRAM。器件为 GW1NSR-LV4CQN48PC6/I5，Gowin Education V1.9.11.03，布局和布线参数均为 2。CM 为 CoreMark，DM 为 DMIPS。

|版本及写回|越界检查|CPU|整机|Logic|CLS|Fmax MHz|CM/MHz|CM @27|CM @Fmax|DM/MHz|DM @27|DM @Fmax|Setup / Hold ns|
|---|---:|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|V5.0.22 DSP|0|312/66/43|513/196/79|592|399|30.966|2.898064|78.25|89.74|1.190296|32.14|36.86|4.744 / 0.709|
|V5.0.23 DSP|0|306/66/43|509/196/79|588|401|31.562|2.898064|78.25|91.47|1.190296|32.14|37.57|2.873 / 0.558|
|V5.0.22 DSP|1|312/66/43|528/196/79|607|410|30.830|2.898064|78.25|89.35|1.190296|32.14|36.70|4.602 / 0.558|
|V5.0.23 DSP|1|303/66/43|526/196/79|605|411|30.575|2.898064|78.25|88.61|1.190296|32.14|36.39|4.331 / 0.708|
|V5.0.22 外部|0|396/97/43|607/227/79|686|439|31.285|2.898064|78.25|90.67|1.190296|32.14|37.24|5.073 / 0.411|
|V5.0.23 外部|0|403/97/43|616/227/79|695|439|31.940|2.898064|78.25|92.56|1.190296|32.14|38.02|5.729 / 0.558|
|V5.0.22 外部|1|396/97/43|622/227/79|701|443|28.986|2.898064|78.25|84.00|1.190296|32.14|34.50|2.538 / 0.565|
|V5.0.23 外部|1|396/97/43|622/227/79|701|438|31.346|2.898064|78.25|90.84|1.190296|32.14|37.31|5.136 / 0.408|

开启检查时，DSP 写回少 2 个整机 LUT，多 1 CLS。外部写回关闭检查时多 9 个整机 LUT，CLS 不变，开启时整机 LUT 不变，少 5 CLS。四组均通过 27 MHz 时序。全局 Fmax 取单次布线静态时序，分数从仿真每 MHz 得分折算。CoreMark 为单次短测，未达到正式 10 秒计分要求。

## 逻辑变化

- [AreaDatapath.scala](../src/area/scala/AreaDatapath.scala) 将写回位 0 至 6 分成两对输入。一对在总线低两个字节中选择，另一对在 DSP 结果和高半字选出的字节中选择。两路 MUX2_LUT5 接入 MUX2_LUT6，仅加载低半字时使用第一对。位 7 保留原字节选择，与符号扩展共用。外部寄存器写回仍使用原来的数据路径。
- [AreaSoC.scala](../src/area/scala/AreaSoC.scala) 在请求拍保存 APB 命中位，用已有的读请求接受标志限定下一拍的响应来源。APB 建立阶段、写请求和加载器占用总线时不能产生有效读响应。连续切换 RAM 和 APB 时，下一条命令的地址不参与当前选择。原 APB 桥的响应有效寄存器可由综合器裁去，整机 FF 不变。
- 默认版 MUX2_LUT5 从 120 增至 127，MUX2_LUT6 从 16 增至 23。专用选择器对局部布局有约束，LUT 减少并未带来 CLS 减少。综合层次统计中，乘移单元内部仍为 43 LUT，CPU 其余部分从 269 降至 263 LUT。SoC 自身增加 5 LUT，APB 桥减少 1 LUT，加载器子树减少 2 LUT。这些数字包含跨层次映射变化，加载器源码未改。

### 方案筛选

实验目录为 `D:/CodexWork/Vex/experiments/fazy-v5023-dsp/`。部分方案直接修改生成的 RTL 进行筛选。最终版本由 Scala 正式生成并重新验证。

|实验|CPU LUT|整机 LUT|CLS|Fmax MHz|说明|
|---|---:|---:|---:|---:|---|
|gate|318|520|404|31.094|非移位时强制移位因子索引为 0，译码成本上升|
|sc|308|516|403|30.302|仅改低 7 位写回，整机 LUT 增加|
|sc_full_tag|311|519|407|31.538|合并全部 8 位并改读响应，符号位路径不再共享最终选择|
|sc_tag|306|509|401|29.697|保留位 7 的共享路径|
|swz，正式版|306|509|401|31.562|交换末级两个输入并反相选择，资源相同，单次时序较好|

## 验证与交付

[独立回归](fazy_reports/v5023_regression.md) 合计 123 项通过。[四组结果及哈希](fazy_reports/v5023.json) 记录资源、时序和跑分。

- 四组固件 SHA-256、周期、退休指令和暂停数与基线相同。CoreMark 345058 周期、250881 条退休、62563 拍 RAW，其中 DSP 占 8181 拍。Dhrystone 100 次为 47816 周期、36213 条退休、6501 拍 RAW，其中 DSP 占 200 拍。
- [读响应测试](../tests/interconnect/read_response_tb.v) 逐拍对照独立地址判决和原 APB 桥有效信号，遍历 16 个地址高半字节，覆盖读、写、空闲及建立阶段。关闭检查时每组核对 418 拍和 334 项互连检查，开启时为 406 拍和 332 项。四组均通过 USER1 串行加载、运行和结果回读。
- 两种越界检查配置都通过 14 位 PC 取指及每组 24576 项偏移测试。默认布线后功能仿真通过 8192 项数据通路及暂停检查、49152 项取指地址检查。网表测试使用本版的层次名，独立验证跳转和进位。
- 本地 `dist/V5.0.23` 和 `bounds` 子目录分别提供两套 DSP 写回工程、位流和校验清单。每组核对 25 个文件及 7 个工程引用，独立复建的位流仅创建时间注释不同。交付目录沿用原有方式，不纳入 Git。
- 未上板，未做 SDF 回标、多种子统计、代码覆盖率插桩或 SocDsp=1、3 的完整回归。默认关闭越界检查时存在地址镜像，连续写过 0x2FFC 可能覆盖数据 RAM 起始位置。需要保护时使用 bounds 工程。

## 复现


在本版标签的工作树根目录执行，使用空输出目录和项目原工具链。生成器使用固定的上游提交。

```powershell
foreach ($reg in 1,0) {
    foreach ($bc in 0,1) {
        ./script/release_fazy/build.ps1 -Version 5.0.23 -DspOutputReg $reg -BoundsCheck $bc
        python -B script/release_fazy/test_dsp.py --version 5.0.23 --dsp-output-reg $reg --bounds-check $bc
        $ext = if ($reg) { "" } else { "_ext" }
        $suffix = if ($bc) { "_bounds" } else { "" }
        python -B script/release_fazy/benchmark.py "build/v5023${ext}_socdsp0${suffix}_soc"
    }
}
$prim = "$env:LOCALAPPDATA/Programs/GowinEdu/Gowin_V1.9.11.03_Education_x64/IDE/simlib/gw1n/prim_sim.v"
$d = "build/v5023_socdsp0_soc"
iverilog -g2012 -DSYNTHESIS -DFAZY_RF_PORTS -DFAZY_STORE_FACTOR -DFAZY_NO_BOUNDS -DFAZY_5023 -s read_response_tb -o "$d/response.vvp" "$d/MuraxJtag.v" $prim tests/interconnect/read_response_tb.v
vvp "$d/response.vvp"
foreach ($top in 'routed_tb','routed_pc') {
    $tb = if ($top -eq 'routed_pc') { 'v5021_routed_pc.v' } else { 'v5017_routed_tb.v' }
    iverilog -g2012 -DSYNTHESIS -DFAZY_5018 -DFAZY_5022 -DFAZY_5023 -s $top -o "$d/$top.vvp" "$d/impl/pnr/MuraxV4.vo" $prim "tests/fazy/$tb" "$d/gw_jtag.v"
    vvp "$d/$top.vvp"
}
```
