# V4.8.54 流水寄存器与 JTAG 应答复用

基于 V4.8.53 的 ac120f21。保留 CSR、单项 RAS、旁路、定时器和 JTAG 协议。CPU 的正式 RTL 全部由 SpinalHDL 生成。没有增加专用选择器。未上板验证。

## 布线结果

|指标|V4.8.53|V4.8.54|变化|
|---|---:|---:|---:|
|CPU 综合 FF|108|102|−6（−5.56%）|
|整机综合 FF|234|227|−7|
|整机布线 FF|238|231|−7（−2.94%）|
|CPU 综合 LUT / ALU|524 / 42|527 / 42|+3 / 0|
|整机布线 LUT / ALU|729 / 77|731 / 77|+2 / 0|
|整机 Logic|806|808|+2|
|整机 CLS|554|549|−5|
|BSRAM / DSP|8 / 2|8 / 2|0 / 0|
|全局 Fmax（MHz）|27.218|27.237|+0.019|

[FF 分组表](ff_v4854.csv) 由[网表统计脚本](../../script/release_v4854/ff_breakdown.py)逐个核查 DFF 实例，并与综合 XML 对齐。两版布线均比显式 FF 多 4 个，与 4 块带动态使能的指令 RAM 映射有关。两版均保留 165 个 MUX2_LUT5，没有 MUX2_LUT6。

## 共享字段与命名

[AreaPipeline.scala](../../src/area/scala/AreaPipeline.scala) 定义进入 MEM 的内容，[AreaDatapath.scala](../../src/area/scala/AreaDatapath.scala) 在 Load 路径使用宽度和符号属性。生成 RTL 中的三位共享寄存器名为 `execute_to_memory_LOAD_FORMAT_OR_CONTROL`，由 `AreaPipeline_memIsLoad` 标明本拍的含义。两个寄存器均随 MEM 推进，在阻塞时保持。

|共享位|Load 时|其他指令时|
|---|---|---|
|2|`loadUnsigned`，是否零扩展|`memWritesRd` 的非 Load 写回许可|
|1|`loadSize(1)`|`memMachineSubtype`，仅在返回时读取|
|0|`loadSize(0)`|`memIsReturn` 的返回标志|

- **MEM 省 3 FF。** 原来的 3 位 funct3 和 3 个独立控制 FF 合并为 3 位。Load 根据 `rd != x0` 决定是否写回及参与前递，访存请求仍然执行。非 Load 直接读取保存的写许可。返回标志由 `!memIsLoad` 限定。原始 INSTRUCTION 在 RTL 中保持完整，退休和调试信息不借位。综合后 MEM 指令寄存器只留下 5 位 rd。
- **EX 省 3 FF。** 访存、返回、CSR 三个标志直接由已有 EX 指令产生。操作码匹配掩码不变，停顿随指令保持。没有增加流水级。
- **顶层省 1 FF。** [板级包装](../../archive/legacy-src/v4854/rtl/top.v) 用 `loader_ram_ready` 表示固定延迟 RAM 的接收条件。控制器的 `wb_cycle_pending` 已保存上一拍请求，读取完成和地址推进均在 pending 有效时消费 ACK。板内 ACK 电平可以提前出现，对外完成时刻不变。可变延迟 RAM 仍需真实从设备应答。

## 实验和时序

[实验记录](experiments_v4854.csv) 包含基线、22 组成功布线的候选及正式复建。目录为 D:/CodexWork/Vex/experiments/area4854。早期 pack3 缺少 SUBTYPE 的 EX 来源，未生成 RTL，补齐后以 shared 重试。shared 已共享 MEM 控制及板级 ACK，整机 234 FF。m、e、c 分别尝试将访存、返回、CSR 译码移入 EX，w 改写 MEM 写许可。mec 的 SpinalHDL 实现为 local。base 与 l0 的后缀依次为数据 RAM、APB 到指令 RAM 地址的定向最大延迟，单位 ns。仅正式版执行版本回归。

保持上一版约束时，local 已降至 231 FF，731 LUT、558 CLS、27.112 MHz，定向 Setup 有 1 个违规端点。最终布局和布线均用选项 2，sys_clk 保持 37.037 ns，数据 RAM 到指令 RAM 地址从 39 调至 40 ns，APB 仍为 36.75 ns。相同 RTL 的最终布局减少 9 CLS。FF 收益来自逻辑修改，CLS 和 Fmax 还受布局影响。最终 Setup / Hold 违规端点均为 0，最差余量分别为 0.036 / 0.560 ns。最差 Setup 从 APB 的 readFire 寄存器到指令 RAM 的 AD[13]。定向约束与全局目标有别，余量较小。

## 性能

|基准|周期|退休指令|每 MHz|27 MHz 折算|27.237 MHz 折算|
|---|---:|---:|---:|---:|---:|
|CoreMark 单次|260,113|250,881|3.8445|103.80|104.71|
|Dhrystone 100 次（DMIPS）|38,215|36,213|1.4893|40.21|40.57|

周期和退休数与 V4.8.53 一致，raw 和 dspRaw 均为 0。CoreMark 使用相同的 2 KiB 受控镜像，单次仿真未满足正式计分的 10 秒要求。总分均由仿真周期和频率折算。

## 验证范围

回归 35/35 通过，失败和跳过均为 0。包括 15 项单元测试、8 项集成测试、10 项形式验证、1 项静态检查和 1 项构建检查。复测耗时 97.581 秒，另复用同一 RTL 在首轮耗时 38.773 秒的系统测试。RAM、GPIO、定时器固定路由和溢出诊断另有 6 项测试、21,480 个检查点全部通过。

- [MEM 控制检查](../../tests/v4854/mem_control.py) 以 V4.8.53 为参照，从任意 Decode 指令开始，填充 EX 和 MEM 后逐拍比较退休字、写许可、Load 标志和格式、返回条件及有效子类型。五步 SAT 模型允许两个阶段独立停顿。另检查 EX 的 18 个控制位以及 Load 格式化逻辑。负对照将 Load 的写许可改为恒真，SAT 找到 x0 反例。
- [板级应答检查](../../tests/v4854/board_ack.py) 从新旧 top.v 提取应答逻辑，使用同一同步桥及 RAM 控制器，对边界和对齐检查的四种组合做归纳证明。比较错误信号和 pending 时消费的 ACK。另在两个边界配置下分别运行 20,000 拍随机对照。负对照将 ACK 拉低，归纳验证失败。
- 首轮 Load 测试台用 force 直接绑定位切片，Icarus 只求值一次。改为命名线网后重跑，硬件未改。该项包含 17,408 个前递检查和 14,336 个高位选源检查。复测使用相同 RTL 哈希下首轮已通过的系统测试。未采集 RTL 覆盖率。

## 复现

```powershell
./build.ps1 -V4854
python -B script/release_v4854/test.py
python -B script/release_v4854/test_options.py --output ../experiments/area4854/options_recheck
python -B script/release_v4854/ff_breakdown.py
```

FF 对比需保留 V4.8.53 构建目录。上一版本的生成入口已固定其 Scala 提交，重新生成的 RTL 与 V4.8.53 交付件哈希一致。

[交付件](../../dist/V4.8.54/README.md) · [回归记录](regression_v4854.json) · [历版对比](../benchmark_reports/area_performance.md)
