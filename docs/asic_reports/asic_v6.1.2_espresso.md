# AsicNano V6.1.2 译码器的 Espresso 联合化简

2026-12-31，`exp/asic612-espresso`，基于 [73 输出符号化简](asic_v6.1.2_symbol.md) 的 `7ddcc96d`。PC13、RVC 开、IRQ 关。沿用原来的 Gowin 1.9.11.03 Education、GW1NSR-LV4CQN48PC6/I5、普通布局和时序约束。仅替换译码锥内的 LUT 逻辑，没有调整布局、种子、引脚、PLL、时序例外或后端数据通路。

**没有降低上一轮满足时序要求的最小 LUT 数。** 完整译码目标为 170 LUT。独立从 Espresso 的乘积项重建网络，最小 243 LUT，两个时序要求均未达到。保留原多级网络、只采用能放进现有 LUT 的 Espresso 输出函数，最小 182 LUT。四路替换的译码等效频率从 26.589 增至 27.882 MHz，CPU / 整机 CLS 均增加 1。不建议为面积目标替换原方案。

## A 到 E 的独立测量

输入点在半字交换之后。32 个输入依次为首半字 H 的 bit 0 至 15、次半字 T 的 bit 0 至 15。H[1:0] 为 11 时保留完整 T，其余编码在实物交换网络中将 T 门控为零，验证时仍允许 RAM 两个半字取任意值。输出编号沿用 204 LUT 参考网表的排序。按完整锥统计，交换及门控占 34 LUT，O69 的反相已经折入其中。另有 2 个交换 LUT 在层次上归外围，因此 CPU 归属列比完整锥少 2。170 的目标要求交换之后最多再用 136 LUT。

| 步骤 | 控制变量和测量结果 | 相邻收益 |
| --- | --- | --- |
| A 导出联合真值表 | 主组 pins 用 8,384 行 F/D/R 表示 32 输入、73 输出。3,364 个含 ON 的输入项，36,027 个输入文字，3,887 个输出连接。回读三集合逐位等价 | 表示转换，未改硬件 |
| B Espresso 默认联合化简 | 同一张表单次处理全部输出，得到 293 项、1,632 个输入文字、729 个输出连接，130 项驱动多个输出 | ON 项 −3,071，输入文字 −34,395，输出连接 −3,158 |
| C ABC 提取与 LUT4 映射 | 同一份 B 结果，显式共享乘积项。普通 if 映射 589，加入 dc2、dch、面积映射、mfs2、lutpack 后 424 | −165 LUT |
| D 局部重新选输入及兼容共享 | ec424 沿用上轮全域掩码，第一次重选 270，再次 263，兼容共享 263 | −154、−7、0 LUT |
| E 原约束布线和验证 | ed263 保留 263 LUT，RF25 裕量 −5.751 ns，整机 16.342 MHz | 0 LUT，未过 RF25 |

为隔离 B 的作用，A 和 B 都用同一套 ABC 探针映射。显式共享 + 普通 if 从 4,659 到 589，显式共享 + 面积重写从 1,657 到 424。直接逐输出书写 SOP 再做面积重写从 669 到 436。A 的探针只把 ON 置 1，DC 暂填 0。这些是从覆盖表重新构造电路的成本，不能拿它们当作原设计的 LUT。相对真实的 204 LUT 参考网络，ed263 增加 59 LUT。

### 输出无关项与接口

直接读取[上轮完整的联合可观察性函数](asic_v6.1.2_symbol/care.json)，没有恢复 59 类限制。对每个输出分别导出 F = y ∧ care，R = ¬y ∧ care，D = ¬care。输入列的 `-` 代表任取，输出列的 `-` 才是明确的无关项，`~` 表示本行不向该输出的任何集合贡献覆盖。通过 BDD 对所有输入取值验证 F/D/R，化简后逐位验证有用域。未额外豁免机器指令。

| 策略 | 原 ON 项 | 默认 Espresso | 说明 |
| --- | ---: | ---: | --- |
| strict | 3,258 | 325 | 73 位在全域逐位相同，直接 SOP + ABC 面积重写为 469 LUT |
| all | 3,332 | 292 | 完整 DC 使 O31 变为常量，O69 也不再满足原反相折叠条件。只作逻辑对照 |
| pins | 3,364 | 293 | 对 O31、O69 采用全域原值，其余使用联合 DC |
| guard | 3,397 | 305 | 进一步保留 O39、O49、O55、O63 原值，做独立对照 |

初次布线的直连被合并，未满足 73 个独立引脚的结果全部剔除。对等值输出用其他已有信号重构等价 LUT。ed243 的 O27 在优化时退化为 b2，于是锥内继续传递 b2，原引脚恢复参考函数。每个入表结果均在最终 VO 上重查 73 路、278 个外部负载、锥外原语及引脚、两个半字方向和压缩时 T 的独立性。实际有部分输出在无关域内改变，不能宣称任意输入下 73 位逐位相同。

### 并行对照与局部替换

- pins 的 `-efast` 产生 299 项、688 个输出连接，比默认多 6 项却少 41 个输出连接。相同 ABC 面积重写后为 400 LUT，减少 24。重选输入后 251，兼容共享后 243。同参数默认组 ed260 为 424 → 270 → 270 → 260，故单换 Espresso 选项的最终净收益为 17 LUT。与 ed263 的差异来自重选预算、共享深度和保留引脚条件。
- guard 使用相同重选和共享参数。默认 423 → 273 → 273 → 266，`-efast` 为 420 → 250 → 250 → 250。最终相差 16 LUT。两种配置都没有通过 RF25。
- 将 Espresso 映射输出逐个作为目标，在上轮多级网络中搜索已有信号的四输入表达式。每次替换要求该输出等于供体函数，其他 72 个当前函数不变，整组满足原始 care，寄存器堆地址深度最多 6。eh182 在 rfast 上替换 O54，eh4 再引入 guard 重写后的 O30、O36、O45，eh183 在 rd 上替换 O27、O54。三者均未减少原有的 LUT，eh4 再做一次重选和共享也无增益。

Espresso 压缩了两级与或表达式。FPGA 的代价还取决于多级分解、共享扇出和 LUT4 输入数量。显式共享与逐输出写法的映射差异，以及 299 项优于 293 项的实测，都说明仅按乘积项排名会错选方案。当前数据尚不能证明 170 LUT 不可达。

## Gowin 实测

下表按 CPU / 整机列数。RF25 只检查读地址的 20 ns 半周期预算，等效频率按 500 / (20 − 裕量) 计算。整机列是独立的全局 Fmax，验收线为 16 MHz。RF25 通过不能推断整机可跑 25 或 27 MHz。

| 方案 | 完整译码 | LUT | CLS | LUT+ALU+MUX | RF 裕量 ns | 译码 MHz | 整机 MHz |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| [V6.1.2 标签](asic_v6.1.2_rvc_e.md) | — | 476 / 715 | 276 / 427 | 607 / 905 | — | 19.769 | 17.239 |
| 上轮 rd | 183 | 452 / 681 | 283 / 426 | 583 / 871 | +1.826 | 27.512 | 16.443 |
| 上轮 rfast | 182 | 451 / 680 | 283 / 434 | 582 / 870 | +1.195 | 26.589 | 16.016 |
| ec424 | 424 | 693 / 922 | 410 / 550 | 824 / 1,112 | −0.816 | 24.020 | 16.193 |
| ed263 | 263 | 532 / 761 | 338 / 477 | 663 / 951 | −5.751 | 19.417 | 16.342 |
| ed260 | 260 | 529 / 758 | 327 / 475 | 660 / 948 | −7.855 | 17.950 | 16.726 |
| ed243 | 243 | 512 / 741 | 317 / 457 | 643 / 931 | −6.626 | 18.779 | 14.985 |
| ec423 | 423 | 692 / 921 | 417 / 553 | 823 / 1,111 | −0.253 | 24.688 | 16.157 |
| ed266 | 266 | 535 / 764 | 332 / 471 | 666 / 954 | −3.797 | 21.011 | 15.275 |
| ed250 | 250 | 519 / 748 | 320 / 467 | 650 / 938 | −9.830 | 16.762 | 16.392 |
| eh182 | 182 | 451 / 680 | 284 / 432 | 582 / 870 | +0.993 | 26.306 | 16.194 |
| eh4 | 182 | 451 / 680 | 284 / 435 | 582 / 870 | +2.067 | 27.882 | 16.104 |
| eh183 | 183 | 452 / 681 | 285 / 427 | 583 / 871 | +2.451 | 28.492 | 16.667 |

十套实测的 CPU / 整机均为 FF 50 / 178、ALU 32 / 67、MUX 99 / 123、DSP Core 0 / 0、BSRAM 2 / 8。整机 LUT、ALU 和 CLS 取 Gowin 报告，CPU 取网表层次及已定位的 CLS，含共享 CLS。仅运行默认布线，每个网表一次，不能将频率差归为稳定的布局收益。

## 正确性与性能

十套网表均通过独立的 Yosys SAT。把完整差异向量送入原后端观察模型，覆盖取指、读写寄存器、状态、累加器、PC、RAM 和外设。每套 Icarus 布线网表仿真均通过 IRAM 的 100 次取指、48 次写回及 RVC 的 27 次分裂取指、PC+2/+4、乘移检查。功能通过和时序通过分列。

参考 RTL 复跑 Zmmul CoreMark -O3，700,598 周期，250,881 条退休指令，9,468 次乘法，1.427352/MHz。Dhrystone 100 次，73,826 周期，36,213 条退休指令，0.770937 DMIPS/MHz。按等价性及各自全局 Fmax 折算，eh182 为 23.115 / 12.485，eh4 为 22.986 / 12.415，eh183 为 23.790 / 12.849（CoreMark / DMIPS）。没有逐网表运行完整跑分，未上板，未做 ASIC 映射。

[覆盖统计](asic_v6.1.2_espresso/covers.csv) · [ABC 和 CEC 对照](asic_v6.1.2_espresso/abc.csv) · [布线、验证和估算分数](asic_v6.1.2_espresso/routes.csv)。CSV 中不达时序的折算仅作算术对照，不能当成通过验收的成绩。

## 复现主要对照

从实验根目录执行。参考 VO、观察模型和两个多级起点沿用[上轮构建步骤](asic_v6.1.2_symbol.md)，用上轮的 full-fast 和 full-2 分别对应下文 fast 和 d。使用空的构建输出目录，Gowin 工程源为同配置的 ahi_ref。源码归档由 [Espresso 镜像的固定提交](https://github.com/classabbyamp/espresso-logic/tree/85265139e9598852f9388d293658a1977a829a01) 提供，编译脚本校验 SHA-256，工具和编译目录不进入 Git。

~~~powershell
$b = '../asic612-dc/build/ahi_ref'
$s = '../asic612-symbol/build'
$r = 'build/ref'
$m = 'docs/asic_reports/asic_v6.1.2_symbol/care.json'
New-Item -ItemType Directory -Path "$r/impl/pnr" -Force
Copy-Item "$s/ref/impl/pnr/MuraxV4.vo" "$r/impl/pnr/"
Copy-Item "$s/sym/mapped.v" build/mapped.v
curl.exe -fL https://codeload.github.com/classabbyamp/espresso-logic/tar.gz/85265139e9598852f9388d293658a1977a829a01 -o build/espresso.tgz
python -B script/fpga/espresso_build.py build/espresso.tgz build/esp
foreach ($p in 'all','strict','pins','guard') {
    python -B script/fpga/espresso_pla.py $p
    python -B script/fpga/espresso_pla.py $p joint
}
python -B script/fpga/espresso_map.py strict joint raw
python -B script/fpga/espresso_map.py pins input raw plain resub
python -B script/fpga/espresso_map.py pins joint raw
foreach ($p in 'pins','guard') {
    $q = if ($p -eq 'pins') { 'fast' } else { 'quick' }
    python -B script/fpga/espresso_pla.py $p $q -efast
    python -B script/fpga/espresso_map.py $p input shared plain resub
    python -B script/fpga/espresso_map.py $p joint shared
    python -B script/fpga/espresso_map.py $p $q shared resub
    python -B script/fpga/espresso_io.py $p "build/$p/joint_shared_resub.blif"
    foreach ($a in 'joint',$q) {
        python -B script/fpga/espresso_opt.py $p "build/$p/${a}_shared_resub.blif" "build/$p/$a"
        python -B script/fpga/espresso_io.py $p "build/$p/${a}_share.blif"
    }
}
$donor = 'build/pins/joint_shared_resub.blif'
python -B script/fpga/symbol_fit.py $r $m $donor build/d1.blif -3 1 36
python -B script/fpga/symbol_fit.py $r $m build/d1.blif build/d2.blif 2 2 120
python -B script/fpga/symbol_share.py $r $m build/d2.blif build/d3.blif 1 1 8
python -B script/fpga/espresso_io.py pins build/d3.blif
python -B script/fpga/espresso_hybrid.py "$s/fast.blif" $donor build/hfast.blif 6 0
python -B script/fpga/espresso_hybrid.py "$s/d.blif" $donor build/hd.blif 6 0
python -B script/fpga/espresso_hybrid.py build/hfast.blif build/guard/joint_share.blif build/h4.blif 6 1
python -B script/fpga/symbol_fit.py $r $m build/h4.blif build/h4fit.blif 3 2 150
python -B script/fpga/symbol_share.py $r $m build/h4fit.blif build/h4share.blif 3 -1 6
$cases = [ordered]@{
    ec424='pins/joint_shared_resub_io'
    ed263='d3_io'
    ed260='pins/joint_share_io'
    ed243='pins/fast_share_io'
    ec423='guard/joint_shared_resub_io'
    ed266='guard/joint_share_io'
    ed250='guard/quick_share_io'
    eh182='hfast'
    eh4='h4share'
    eh183='hd'
}
foreach ($k in $cases.Keys) {
    python -B script/fpga/symbol_route.py $b $r $m "build/$($cases[$k]).blif" "build/$k" build/mapped.v
}
~~~

参考 VO 的 SHA-256 为 `0d1456d4285edb6a90cfa26d7062d35e715daca55679a255aaa1549b7a46cecd`，mapped.v 为 `a69ace50d4b48ef832759af11cdd484ca42ea951b5f9ea0800d7efde07ce8ea7`。换参考设计时需重新生成 care 和观察模型。ABC 的 fast 映射流程与 Espresso 的 -efast 选项分别由 CSV 中的后缀和前缀表示。

仿真沿用上轮 OSS CAD Suite 20261118，bin 和 lib 置于子进程 PATH 首位。Icarus 用 `-g2012 -DSYNTHESIS -DRVC_TEST -s <测试台>`，输入为每组 audit/impl/pnr/MuraxV4.vo、gw_jtag.v、Gowin gw1n/prim_sim.v、tests/asic/routed_iram_tb.v 或 routed_rvc_tb.v。vvp 在含 build/isa/rtl/rvc/images.hex 的测试目录执行。参考 RTL 使用同一份 firmware_o3、MuraxJtag.v 及其初始化文件和 gw_jtag.v，运行 `python -B script/fpga/benchmark.py build/tester/reference --coremark-o3`，Verilator 编译并行度限制为 1。
