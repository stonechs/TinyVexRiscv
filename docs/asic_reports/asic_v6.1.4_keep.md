# AsicNano V6.1.4 译码器的选择性 keep 实验

2026-12-31，分支 `exp/asic614-keep`，基于 [C4 布尔表达式实验](asic_v6.1.4_c4_boolean.md) `7f3f7077`。正式硬件基线为 AsicNano V6.1.4 `8e2236f1`。见[逐项实测 CSV](asic_v6.1.4_keep.csv)。

**只加 keep 最低为 181 LUT**，比无标记少 37 个，比正式 D6 多 11 个。按照完整译码 LUT 最少、再比较标记数量的顺序，优选 E43。按 CPU 和整机 LUT 总量选则为 E14。两项指标都未超过正式 D6。

## 对照方法

使用同一份 Scala C2 生成结果，PC13、RVC 开、IRQ 关。D2 指原 C4 经过联合无关项优化后的 116 个字段 LUT。Bool 将它们逐个还原为普通布尔赋值。A～E 从 Bool 各自独立生成，唯一差异是选定单比特线上的 Gowin 综合属性。例如

```verilog
wire c4_new_n117 /* synthesis syn_keep=1 */;
```

[生成脚本](../../script/fpga/c4_keep.py)检查去除标记后 RTL 与 Bool 完全一致。没有改动布尔表达式、半字交换、后端连接、状态和指令周期，也没有增加字段 LUT 原语。每个候选独立运行 Gowin Education 1.9.11.03 综合和常规布线。使用 GW1NSR-LV4CQN48PC6/I5、place 2、route 1，逐个比对约束和构建参数。未调整布局、布线选项或种子。正式 D6 复用同源优化网表，重新布线并验证。

完整译码按指令 RAM 数据和 PC[1] 驱动的纯组合 LUT 统计，包含半字交换和高半字门控，跨 CPU 层级，检查 10 个读地址端点。CSV 中 `pure` 与正式 170 同口径。`cpu_decode` 仅统计其中落在 CPU 层级的 LUT，`phase_luts` 还包含依赖状态的逻辑。CPU CLS 计入含 CPU 资源的共享 CLS。双数值均为 CPU / 整机。

## A～E 独立实测

| 方案 | 标记数 | 译码 LUT | 对 Bool | 对 D6 | LUT | CLS | LUT+ALU+MUX | RF MHz | 整机 Fmax MHz | Fmax 折算 CoreMark |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 正式 D6 | — | 170 | −48 | 0 | 441 / 671 | 275 / 425 | 572 / 861 | 25.610 | 18.420 | 26.292 |
| D2 显式原语 | — | 181 | −37 | +11 | 452 / 682 | 286 / 432 | 583 / 872 | 25.102 | 17.637 | 25.174 |
| Bool 无标记 | 0 | 218 | 0 | +48 | 482 / 720 | 308 / 449 | 613 / 910 | 28.030 | 16.403 | 23.413 |
| A 全部节点 | 116 | 181 | −37 | +11 | 458 / 687 | 284 / 436 | 589 / 877 | 27.010 | 18.122 | 25.866 |
| B 全部内部节点 | 79 | 203 | −15 | +33 | 470 / 699 | 293 / 434 | 601 / 889 | 25.837 | 16.257 | 23.204 |
| C 内部扇出 ≥ 4 | 19 | 205 | −13 | +35 | 469 / 708 | 298 / 449 | 600 / 898 | 24.646 | 17.407 | 未过 RF25 |
| D 未匹配内部函数 | 31 | 202 | −16 | +32 | 476 / 706 | 302 / 437 | 607 / 896 | 26.769 | 16.072 | 22.940 |
| E43 最少标记达到 181 | 102 | 181 | −37 | +11 | 454 / 686 | 281 / 430 | 585 / 876 | 25.390 | 17.428 | 24.876 |
| E14 CPU、整机 LUT 最少 | 102 | 183 | −35 | +13 | 450 / 681 | 281 / 430 | 581 / 871 | 25.241 | 17.945 | 25.614 |
| E29 整机频率最高之一 | 96 | 182 | −36 | +12 | 454 / 684 | 287 / 432 | 585 / 874 | 25.080 | 20.548 | 29.329 |

表中各组 FF 50 / 178、ALU 32 / 67、专用 MUX 99 / 123、DSP 0 / 0、BSRAM 2 / 8。RF 是按寄存器堆读地址 20 ns 预算计算的半周期等效频率。整机验收频率为 16 MHz。C 的 RF 裕量为 −0.287 ns，功能回归通过仍不纳入优选。所有组都没有通过整机 25 MHz 或板载 PLL 27 MHz 时序，未上板。

## 为什么保护内部节点仍然不够

38 个字段位中有两位同源，因此 116 个节点划分为 37 个字段输出和 79 个内部节点。用 BDD 在实际布线网表中查找同相或反相的等价驱动，要求两种 PC[1] 位置都匹配相同驱动及极性。Bool 匹配 48 个内部函数，D 只标记余下的 31 个。C 的扇出按字段网络内直接消费它的不同节点数计算。

- A 和 B 都匹配全部 79 个内部函数。B 放开 37 个输出后，完整译码增加 22 LUT，CPU 和整机均增加 12 LUT。
- E01 只保护 37 个字段输出，实测 189 LUT，比 B 少 14。E01 和 C 均匹配 50 个内部函数，完整译码相差 16 LUT。匹配数不能单独预测面积。
- D 匹配 67 个内部函数。原先找不到的函数得到保护后，其他函数可能被重新分解或合并。
- E43 保护 36 个字段输出和 66 个内部节点，实际匹配 74 个内部函数。相对 A，标记减少 14 个，CPU / 整机节省 4 / 1 LUT 和 3 / 6 CLS，整机 Fmax 降低 0.694 MHz。E10 比 E43 多保护 `c4_o40`，消除时间戳和该实例的自动后缀差异后，两份布线 Verilog 完全一致。

[搜索脚本](../../script/fpga/c4_keep_search.py)先比较字段、扇出、未匹配和输入数等组合，再尝试分组去除内部节点、去除字段、按扇出细分、缩小移除组和取候选交集。每轮在所有通过验收的已测结果中按译码 LUT、标记数、CPU LUT、整机 LUT 依次升序选择。共测量 49 个去重候选，43 个通过。E15、E17、E39 有负裕量，E05、E40、E41 的状态位 0 未通过译码边沿依赖核查，保留原约束并排除这六组。102 是本轮实测达到 181 的最少标记数，未穷举全部子集。各项最小值来自不同设计，例如 E03 的整机 CLS 为 427，E12、E20、E46 的 CPU CLS 为 280。

## 附加验证：在 keep 之后接 D3～D6

为区分标记本身的收益和 LUT 专用处理，另对 A 和 E10 接入[上一轮的完整译码网络优化流程](asic_v6.1.4_bdd_lut.md)。后者包含半字交换、门控及全部译码 LUT。正式 D6 使用原有交换后边界。两种优化器的内部搜索范围不同，最终比较使用相同的完整译码统计口径。

| 输入 | 初始 | D3 | D4 | D5 | D6 SAT | D6 扩大窗口 | D6 最终布线 | 最终对正式 D6 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 正式 D2 原语 | 181 | 180 | 176 | 175 | 175 | — | 170 | 0 |
| A 全标记 | 181 | 181 | 181 | 180 | 180 | 180 | 174 | +4 |
| E10 选择性标记 | 181 | 178 | 178 | 178 | 178 | 178 | 172 | +2 |

中间列为各自逻辑网表的 LUT 计数，只有输入和最终列实际布线。单独及联合可观测性均用独立 SAT 实例复核。每个输出最多搜索 48 个见证，达到上限且仍有见证时保守地保留全部有效条件。A 的 `c4_o3` 和 E10 的 `execute_FazySrc_pcAdd_7` 触发此限制。未将未证明区域用作无关项。

| 方案 | CPU / 整机 LUT | CPU / 整机 CLS | LUT+ALU+MUX | RF 裕量 ns | RF MHz | 整机 Fmax MHz | Fmax 折算 CoreMark |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 正式 D6 | 441 / 671 | 275 / 425 | 572 / 861 | +0.476 | 25.610 | 18.420 | 26.292 |
| A 接 D6 | 451 / 680 | 286 / 426 | 582 / 870 | +0.028 | 25.035 | 17.389 | 24.820 |
| E10 接 D6 | 445 / 677 | 285 / 427 | 576 / 867 | −1.198 | 23.587 | 16.341 | 未过 RF25 |

三组 FF、ALU、MUX、BSRAM、DSP 数量相同。A 接 D6 通过验收，译码减少 7 LUT，但 CPU CLS 比 A 增加 2。E10 接 D6 减少 9 LUT，RF 最大逻辑深度从 8 增至 9。Gowin 的下降沿到上升沿违例从 `ram_ram_2/DO[0]` 经过 9 个 LUT 到寄存器堆 `ADB[9]`，到达 21.399 ns，要求 20.201 ns。未排除该路径。此版本的 CPU 层级内纯译码为 170 LUT，另有 2 个在其外，合计 172。正式 D6 对应 169 + 1。

**建议保留正式 D6。** A 与 E10 同为 181 LUT 起点，后续可共享函数、输出数和地址深度均有差异。若继续搜索，可以把寄存器堆地址深度不增加作为最终跨节点替代的限制，再按完整译码和 CPU 总量筛选。

## 功能验证与跑分

从 D2 到 Bool 检查了 Scala C2 消费端、全部 116 个节点和 38 位字段的 SAT 等价，另用 Icarus 遍历 1,648 行局部真值表。每个标记版验证除综合注释以外的源码完全相同，并分别运行 RTL 和布线网表的取指、跨半字、跳转回绕、乘法与移位功能测试。正式 D6 及两个附加后处理版本还检查了导出逻辑的等价性和实际网表消费端。布线网表仿真按功能模型运行，不含 SDF 延迟。

A、B、C、D、E10、E14、E29、E43、正式 D6、A 接 D6、E10 接 D6 分别运行相同固件，CoreMark Zmmul `-O3` 为 700,598 周期，即 1.427352 CoreMark/MHz。Dhrystone 100 次为 73,826 周期，即 0.770937 DMIPS/MHz。其余 E 组只做功能回归。Bool、D2 沿用上轮同输入跑分。Fmax 折算为理论分数，未测实板跑分。快速仿真库原路径在验证中失效，后处理改用同一 SHA-256 的本地副本。脚本核对库和测试镜像哈希。

## ASIC 对照

沿用 Yosys 0.71+50 和项目锁定的三套标准单元库。对 A、B、C、D、E10、E14、E29、E43 的实际带标记 Verilog 各自独立执行三次标准单元映射。每次同时评估寄存器堆单列和映射两种口径。这 8 份 RTL 在每个库中均与 Bool 得到相同的整数 GE。本实验的 Gowin 注释没有带来可测得的 ASIC 面积变化。

下表中 Bool、D2、正式 D6 直接引用[上轮相同输入](asic_v6.1.4_c4_boolean.csv)，单位为各库最小 NAND2 等效门数，CPU / 整机。均不含 6 个 SP、PLLVR 和 GW_JTAG，未做标准单元布局布线。附加的 FPGA 后处理只测 FPGA，CSV 中未评估的项目留空。

| 设计 | 32×32 寄存器堆 | Nangate45 | SAED32/28 RVT | Sky130 HD |
| --- | --- | ---: | ---: | ---: |
| 正式 D6 | 单列 | 2074 / 3732 | 1943 / 3509 | 2098 / 3691 |
| D2 | 单列 | 1954 / 3629 | 1880 / 3410 | 2039 / 3675 |
| Bool 和实测 keep 组 | 单列 | 2039 / 3714 | 1852 / 3382 | 2065 / 3701 |
| 正式 D6 | 映射 | 15453 / 17111 | 11869 / 13434 | 16095 / 17688 |
| D2 | 映射 | 15496 / 17171 | 11741 / 13272 | 16029 / 17676 |
| Bool 和实测 keep 组 | 映射 | 15516 / 17190 | 11820 / 13351 | 16114 / 17761 |

## 复现

从干净实验目录开始。沿用[上轮的输入和工具路径](asic_v6.1.4_c4_boolean.md)，`build/raw` 包含 C2 及寄存器堆初始值，`build/isa/rtl/rvc/images.hex` 是混合指令测试镜像。正式 D6 可使用下列命令重建。实测时复用前一轮的同源 D2、`opt` 和字段函数，调用 `auto_c_route.route` 重新布线 D2，使用 `word_route.run` 和 `auto_d.verify_route` 重新布线并验证 D6。输入哈希和关键指标由报告脚本与前一轮逐项核对。

```powershell
$gw = 'C:/Gowin/Gowin_V1.9.11.03_Education_x64/IDE/bin/gw_sh.exe'
$u = 'build/unified'
New-Item -ItemType Directory $u | Out-Null
Copy-Item build/raw $u -Recurse
python -B script/fpga/rvc_d6.py $u build/asic_v614_rvc_d6_soc --gowin $gw
python -B script/fpga/c4_boolean.py build/raw "$u/D2" "$u/Bool" --route
python -B script/fpga/c4_keep.py build
python -B script/fpga/c4_keep_search.py build --jobs 2
python -B tests/asic/c4_keep_test.py --selectors-only
```

Windows 目录名不区分大小写，`rvc_d6.py` 生成的 `d2` 即此处的 `D2`。使用同一份 `build/asic_v614_rvc_d6_soc/bench` 的 CoreMark 和 Dhrystone 镜像。此处的 A 是全部标记，与前一轮 CSV 中代表 C2 的 A 含义不同。

```powershell
Copy-Item ../../asic_worktree/build/area_d6_check/tester/prim_fast.v build/prim_fast.v
$fast = 'build/prim_fast.v'
foreach ($k in 'D6','A','B','C','D','E10','E14','E29','E43') {
    python -B tests/asic/unified_sim.py --stages $k --fast $fast --bench-all --out "build/check_$k"
    if ($k -ne 'D6') {
        foreach ($tech in 'nangate45','saed32','sky130') {
            python -B script/asic/nangate45.py "$u/$k" --source rtl --tech $tech
        }
    }
}
foreach ($n in 0,1) {
    $keys = 1..49 | Where-Object { ($_ % 2) -eq $n -and $_ -notin 10,14,29,43 } | ForEach-Object { 'E{0:00}' -f $_ }
    python -B tests/asic/unified_sim.py --stages @keys --out "build/short$n"
}
foreach ($k in 'A','E10') {
    Copy-Item "$u/$k/keep.json" "$u/$k/stats.json"
    foreach ($action in 'care','start','finish') {
        python -B script/fpga/bdd_lut.py "$u/$k" "build/$k" $action
    }
    python -B script/fpga/bdd_lut.py "$u/$k" "build/$k" route d6
    python -B tests/asic/unified_sim.py --mapped --stages "${k}_d6" --fast $fast --bench-all --out "build/check_${k}_d6"
}
python -B script/fpga/c4_keep_report.py build docs/asic_reports/asic_v6.1.4_keep.csv --post A E10
python -B tests/asic/c4_keep_test.py
```

本地包 `build/AsicNano-V6.1.4-Keep.zip` 保存逐组节点清单、搜索过程、实测表、主要候选的中间 Verilog、验证日志和资源结果。没有修改正式分支或默认构建。
