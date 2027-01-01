# Atto V7.1.17 · 输入和输出无关项联合优化

2027-01-01。实验分支 exp/atto7117-bdd2，起点 8e616065，正式文档 268ce770。采用 [输入最小组合](inputs_y.csv)、[判类输入](inputs_class.csv) 和 [37 组位串](sweep.csv)。[31 组完整数据及 STA 最差终点](bdd3.csv) · [上轮对照](bdd2.md)。

重建 3 个对照，测试 28 个候选，13 个候选通过 27 MHz。**最少为 416 整机 CLS，b300 和 b301 同面积，其中 b300 通过时序。** 仅代表本轮搜索结果。保留为实验方案，正式 RTL、默认配置与版本未变。

## 1. 真值表独立综合

仅抽取半字交换后的 W[31:0] 到展开字 Y[31:0]，含原生透传，不含长度输出、RAM、前级交换及后级 CPU。Gowin 独立工程计数和 Yosys ABC 四输入映射分别测量，后者的级数是逻辑深度。包含长度标志的 ABC 数据另见 CSV。

|实现|Gowin LUT1/2/3/4|Gowin 合计|ABC LUT4 / 级数|整机 CLS|
|---|---|---:|---|---:|
|原版 b3base|0 / 12 / 23 / 102|137|146 / 5|430|
|真值表直译 b3direct|0 / 20 / 33 / 113|166|189 / 6|442|
|上轮面积版 b3prev|0 / 9 / 19 / 90|118|141 / 4|421|
|本轮面积版 b300|0 / 12 / 17 / 91|120|133 / 4|416|
|独立 LUT 最少 b308|0 / 8 / 14 / 92|114|129 / 4|423|

直译对正常编码采用标准展开值填局部 X，整条 X 填零。新表仍是相同 26 类正常指令，故此直译与上次相同。Gowin 面积版独立比原版少 17，比直译少 46，比上轮多 2。独立工程不会计入后级逻辑的化简或布局打包。b308 独立再少 6 LUT，整机却多 7 CLS。

## 2. CPU 和整机

Gowin Education 1.9.11.03，Tang Nano 4K，RV32C、PC13、IRQ 关闭，布局/布线 2/2。31 组 SDC 一致，沿用 13 对多周期约束。CPU LUT、FF、ALU 来自综合层次，MUX 来自布线网表 MUX2_LUT5/6，CPU CLS 按 Fazy cls_audit.py 估算。整机 CLS 取 PNR。各行均为 CPU 14 FF、整机 144 FF、8 BSRAM、2 个 MULTALU36X18 宏。合计为 LUT+MUX+ALU。

|实现|CPU LUT / MUX / ALU / 合计|CPU CLS 估算|整机 LUT / MUX / ALU / 合计|整机 CLS|Fmax MHz|27 MHz 建立 / 保持 ns|建立 / 保持违例|
|---|---|---:|---|---:|---:|---|---|
|原版 b3base|492 / 80 / 12 / 584|314|690 / 138 / 46 / 874|430|26.827|−0.119 / +0.558|7 / 0|
|直译 b3direct|510 / 80 / 12 / 602|317|714 / 138 / 46 / 898|442|23.772|−2.514 / +0.558|99 / 0|
|上轮 b3prev|473 / 80 / 12 / 565|299|671 / 138 / 46 / 855|421|27.030|+0.021 / +0.587|0 / 0|
|本轮 b300|458 / 80 / 12 / 550|294|657 / 138 / 46 / 841|416|27.060|+0.041 / +0.709|0 / 0|
|独立最小 b308|471 / 80 / 12 / 563|304|672 / 138 / 46 / 856|423|27.015|+0.010 / +0.558|0 / 0|
|最高频率 b311|500 / 80 / 12 / 592|320|697 / 138 / 46 / 881|435|27.529|+0.356 / +0.709|0 / 0|

b300 比上轮少 15 CPU LUT、14 整机 LUT 和 5 整机 CLS（1.19%）。相对原版少 34 CPU LUT、33 整机 LUT 和 14 整机 CLS（3.26%）。原版最差终点为寄存器堆 ADB[8]，本轮和上轮均为 `murax/system_timer/counter_24_s0/RESET`。建立余量只有 41 ps，后续改动需重新布线。

## 3. 实验变量

按 37 组约束生成 765,231 个有效位项的 32 列布尔函数。共享 ROBDD 非终端节点 343 → 342。对主键 {W[1:0],W[15:13]} 的 243 个三值模式做覆盖化简，公共项共享，原生透传放在末端。额外用输入表的最小支持集进行投影，比较实际 STA 与 CLS。

- b300 采用最新逐列无关项，保留上轮的字段复用和快速 rs1 选择。与 b3prev 对比只改变 Y5 和 Y12 的两个选择表达式。实测正常编码里 4,096 个 C.J/C.JAL 使用新的 Y5，1,984 个 C.LWSP 使用新的 Y12。
- b301 至 b303 分别以 W14 搭配 W0、W1、W13 生成 Y3。b301 为 416 CLS、25.111 MHz。
- b304 至 b315 按 s、r、k、f、sr、sk、sf、rk、rf、kf、srkf、skf 排列。s 为栈指针判定省 W8，r 为放宽 CR 判类，k 为缩减 LUI 与算术判类条件，f 为合并 funct3 逻辑。
- b316 至 b323 在最小支持集上直接生成 BDD 选择树，依次为 Y5、Y29、Y14、Y2、四列第一解、四列第二解、Y5/Y14 第二解、Y5/Y29 第二解。最小输入数量不能保证整机面积最小。
- b324 恢复旧 Y12，425 CLS、24.733 MHz。b325 恢复旧 Y5 的逻辑条件，425 CLS、25.258 MHz。两项一起放开才在此组得到 416 CLS 和 27.060 MHz。b326 去掉快速 rs1 条件，b327 去掉栈指针字段复用。映射和布局会随逻辑变化，不能把差额按位相加。

## 4. 验证与限制

31 组通过全部 65,536 个低半字仿真和 Yosys SAT 检查。任意 32 位窗口的长度须一致，非 X 位须相同，原生逐位透传。这里采用上轮已审查的内部掩码，未证明全核时序等价。31 组从同一新生成参考 RTL 重生后字节一致。b3area 另从 Scala 复建 b300，RTL、SDC 一致，布线网表和位流仅创建时间不同。

b300 通过 45 个原生程序、压缩/混合/定向 3 个程序、C.NOP、地址回绕、加载器、IRAM CE 保持以及 JTAG ACK 和地址边界检查。压缩固件短测与上轮周期相同。未上板，折算成绩仅供对比。

|RTL 短测|周期|退休 / 压缩|CPI|每 MHz|27 MHz 折算|27.060 MHz 折算|
|---|---:|---:|---:|---:|---:|---:|
|CoreMark 1 次|501762|250881 / 106016|2|1.992977|53.81|53.93|
|Dhrystone 100 次，DMIPS|72426|36213 / 22107|2|0.785839|21.22|21.26|

**使用边界**：C.LWSP 的 size 由 10 变为 11，当前整机按相同整字处理。换用其他总线或要求逐引脚等价时需要恢复该约束。C.NOP 内部为 0x0000001B，顺序前进 2 字节且无写回或访存。20,692 个全 X 码仍按面积约定处理，如 0x9002 变成 0x000000E7，可能跳转并写回。不能依赖原 HINT、断点和非法码行为。

## 5. 复现

在实验分支根目录运行，需项目 Java、sbt、Gowin、OSS CAD Suite、xPack、LLVM 和同级 AsicNano、Fazy 工作树。将 gw_sh.exe、yosys、iverilog、vvp 和 pwsh 加入本次进程 PATH。正式工作树只存文档。使用空输出目录。

```powershell
./script/release_fazy/build.ps1 -Version 7.1.17 -Compressed -RvcMap b3area
$d = 'build/v7117_socdsp0_rv32c_b3area_soc'
python -B tests/fazy/atto_rvc.py $d --ebreak-dc --audit-dc
python -B tests/fazy/atto_rvc.py $d --native
python -B tests/jtag/test_sync_ack.py $d
./script/release_fazy/rvc_firmware.ps1
python -B script/release_fazy/benchmark.py $d --firmware build/rvc_firmware/rv32ic_zmmul
```

全量扫描先单独运行 b3base。其 27 MHz STA 未通过会抛出异常，确认 PNR 和位流已完成后继续。扫描仅复用新生成的 MuraxJtag.v 与寄存器初始化文件，各工程从源码创建，不复制 build 目录。

```powershell
./script/release_fazy/build.ps1 -Version 7.1.17 -Compressed -RvcMap b3base
$maps = @('b3prev','b3direct') + @(0..27 | ForEach-Object { 'b3{0:00}' -f $_ })
python -B script/rvc/batch3.py @maps
python -B script/rvc/verify3.py b3base @maps
python -B script/rvc/report.py --round3
```
