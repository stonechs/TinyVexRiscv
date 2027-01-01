# Atto V7.1.17 · 新无关项表的 BDD 与 STA 优化

2027-01-01，基线 `b11c29b1`，实验树 `experiments/atto7117-bdd2`。按整机 CLS 由小到大筛选，同面积优先时序通过。复建原版并测了 28 个候选，其中 11 个通过 27 MHz。**实测最少 421 整机 CLS，满足 27 MHz 的最少值也是 421**。没有证明全局最优。未上板。

[29 组完整结果](bdd2.csv) · [输入输出位串](patterns.md) · [前轮结果](results.md)

## 1. 严格限定交换后 W 到展开字 Y 的独立开销

单独抽取生成 RTL 中 `iBus_rsp_payload_inst[31:0]` 到 `FazyFetch_iBusRsp_output_payload_rsp_inst[31:0]` 的组合逻辑。保留原生透传，不含前级 RAM、半字交换、后级控制译码和 RF。Gowin 独立工程只有 W 输入和 Y 输出。ABC 另测带 SHORT_INST 输出的边界，与上轮保持可比。

|方案|Gowin LUT1/2/3/4|Gowin 合计|ABC 只输出 Y 的 LUT4 / 级数|ABC 输出 Y 和长度的 LUT4 / 级数|整机 CLS|
|---|---|---:|---|---|---:|
|优化前原版 original|0 / 12 / 23 / 102|137|146 / 5|143 / 5|430|
|新真值表直译 direct|0 / 20 / 33 / 113|166|189 / 6|187 / 6|442|
|面积优先 area|0 / 9 / 19 / 90|118|141 / 4|131 / 4|421|
|独立 LUT 最少 cpucubesharemuxstack|0 / 9 / 15 / 93|117|137 / 4|133 / 4|428|

direct 对 26 类正常指令分别判断模式和非零条件，按位串连线，一次性或合并。正常指令的局部 X 取标准展开值，全 X 行填零。这里的“直译”仍经过综合器的常规化简。面积版独立 Gowin LUT 比原版少 19（13.87%），比直译少 48（28.92%）。Gowin 的 LUT4 列只统计四输入单元，ABC 给出按最大四输入映射的单元总数。不同边界会改变映射结果，不能将独立 LUT 与整机 LUT 相加。

## 2. 同一工程的资源与时序

Gowin Education 1.9.11.03，Tang Nano 4K，PC13，IRQ 关闭，布局/布线 2/2，原版 13 对多周期约束保持不变。CPU LUT、ALU 和 FF 取综合层次，MUX 按布线网表 MUX2_LUT5/6 统计，CPU CLS 按 Fazy cls_audit.py 估算，整机 CLS 取布线报告。合计为 LUT+MUX+ALU。

|方案|CPU LUT / MUX / ALU / 合计|CPU FF|CPU CLS 估算|整机 LUT / MUX / ALU / 合计|整机 FF|整机 CLS|相对原版|Fmax MHz|27 MHz 建立 / 保持 ns|
|---|---|---:|---:|---|---:|---:|---:|---:|---|
|默认不压缩，沿用 V7.1.17 记录|312 / 80 / 11 / 403|13|208|499 / 138 / 45 / 682|142|327|−103|33.250|+6.962 / +0.587|
|优化前 RV32C|492 / 80 / 12 / 584|14|314|690 / 138 / 46 / 874|144|430|0|26.827|−0.119 / +0.558|
|真值表直译|510 / 80 / 12 / 602|14|317|714 / 138 / 46 / 898|144|442|+12|23.772|−2.514 / +0.558|
|局部覆盖与共享选择 cpucubesharemux|470 / 80 / 12 / 562|14|301|668 / 138 / 46 / 852|144|425|−5|27.033|+0.023 / +0.558|
|只合并 rd 的别名 cpucubesharemuxalias|477 / 80 / 12 / 569|14|300|675 / 138 / 46 / 862|144|421|−9|25.918|−0.773 / +0.709|
|面积优先 area|473 / 80 / 12 / 565|14|299|671 / 138 / 46 / 855|144|421|−9|27.030|+0.021 / +0.587|

RV32C 原版与面积版均为 8 BSRAM、2 个 MULTALU36X18 宏。原版建立违例 7 个，最差为 RF ADB[8]。面积版建立与保持均为 0 违例，最差建立终点为 `murax/system_timer/counter_24_s0/RESET`。余量仅 21 ps，改动逻辑、器件或工具版本须重新检查。上轮 421 CLS 的方案为 25.571 MHz，前后两轮最少 CLS 相同。

## 3. 怎么使用无关项

- 读取 60 行 patterns.csv，对 49,152 个压缩半字验证互斥、完备和数量。20,692 个全 X，28,460 个正常编码含 C.NOP。局部 X 后有 781,777 个受约束的输出位项。原生指令逐位透传，长度仍从原始 W 判断。
- 共享 ROBDD 的变量顺序为 0、1、15、14、13、12、11、10、6、5、9、8、7、4、3、2。只用整条 X 时为 364 个非终端节点，加入局部 X 后为 343 个。对主键 {W[1:0],W[15:13]} 枚举 243 个三值立方体，按项数和文字数求各选择条件的最小覆盖。
- 面积版对应 CSV 的 `cpucubesharemuxaliasstackfast`。在组合展开末端选择原生字或展开字，使压缩域内部能借用原生编码空洞。共享移位及寄存器运算条件。C.ADDI16SP 的 A 字段固定为 2，rd 和 rs1 都可复用 A 的对应位。针对 RF 半拍路径，合并 C.JR、C.JALR 与 C.ADD 的 rs1 选择条件，减少串行判断。
- 本轮只在实验树生成的 Verilog 上替换展开逻辑。正式分支不修改 RTL、构建配置或约束。

## 4. 验证范围

所有候选通过对参考 RTL 的 Yosys SAT 检查。对任意 32 位窗口，长度必须相同，非 X 输出位必须逐位相同。掩码允许的内部指令字不一定是合法的外部 RVI 编码。未证明全核时序等价。

面积版 C.NOP 内部字为 0x0000001B，实测 PC 加 2、两周期、不写 RF、不发访存。0x9002 从 EBREAK 变成 0x000000E7，可能跳转并写回。0x0000 也不再保持原先的零输出。全 X 区域可能产生副作用，不能用于依赖原 HINT、断点或非法指令行为的软件。

面积版通过两组压缩与混合镜像、45 个原生镜像、JTAG、地址回绕、2048 组加载器写读、4096 个半字地址与 4096 次 CE 保持检查。正式构建入口在实验树复建后，RTL 与 SDC 字节一致，网表和位流仅创建时间不同。压缩固件 RTL 短测如下，频率折算不代表实板成绩。

|短测|基线与面积版周期|退休 / 其中压缩|CPI|每 MHz|27 MHz 折算|基线 / 面积版各自 Fmax 折算|
|---|---:|---:|---:|---:|---:|---:|
|CoreMark 1 次|501762|250881 / 106016|2|1.992977|53.81|53.47 / 53.87|
|Dhrystone 100 次，DMIPS|72426|36213 / 22107|2|0.785839|21.22|21.08 / 21.24|

## 5. 复现

在实验树 `exp/atto7117-bdd2` 根目录运行。需配置项目原有的 Java、Gowin、OSS CAD Suite、LLVM、xPack 和同级 AsicNano 测试源。原版及直译版在布线完成后会因 27 MHz STA 返回非零，仍可使用生成的 RTL。各输出目录须为空。面积版可用 `-RvcMap area` 重建。

```powershell
python -B script/rvc/patterns.py
./script/release_fazy/build.ps1 -Version 7.1.17 -Compressed
./script/release_fazy/build.ps1 -Version 7.1.17 -Compressed -RvcMap direct
./script/release_fazy/build.ps1 -Version 7.1.17 -Compressed -RvcMap area
$b = 'build/v7117_socdsp0_rv32c_soc'
$a = 'build/v7117_socdsp0_rv32c_area_soc'
python -B script/rvc/prove.py $b build/v7117_socdsp0_rv32c_direct_soc build/check_direct
python -B script/rvc/prove.py $b $a build/check_area
python -B script/rvc/ooc.py original direct area
python -B tests/fazy/atto_rvc.py $a --ebreak-dc
python -B tests/fazy/atto_rvc.py $a --native
python -B tests/jtag/test_sync_ack.py $a
./script/release_fazy/rvc_firmware.ps1
python -B script/release_fazy/benchmark.py $a --firmware build/rvc_firmware/rv32ic_zmmul
```
