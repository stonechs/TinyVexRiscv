# AsicNano V6.1.2 译码优化 C1 至 C4

2026-12-31，实验分支 `exp/asic612-rtl-c`，基于 [RTL 输出及阶段分析](asic_v6.1.2_rtl_ab.md) 的 `b9b9a2e3`。原 45 组以 V6.1.2 的 `ahi_ref` 为起点，补测 5 组加入未经真值表改写的原版 RTL，PC13、RVC 开、IRQ 关。仅修改实验副本中的 Verilog 表达式及 LUT 映射，没有调整 Scala、约束、器件、引脚、PLL、布局、布线选项或种子。

**本轮通过验收的最小完整译码为 182 LUT，距目标 170 还差 12。** 以未使用真值表的 V6.1.2 原版为准，单独引入 C4 真值表节省 14 个译码 LUT，CPU / 整机节省 12 / 24 LUT。再改乘法判断后，累计节省 24 个译码 LUT，CPU / 整机节省 23 / 32 LUT。此前[固定 73 输出方案 rfast](asic_v6.1.2_symbol.md) 已经达到 182，CPU / 整机还比本轮少 2 / 3 LUT。本轮的优势是有多种 CLS 和时序取舍，未刷新 LUT 纪录。

## 无真值表与真值表的直接对照

补测基于 [V6.1.2 原版](asic_v6.1.2_rvc_e.md) 的 `asic-v6.1.2`（`ca3c0dff`）。这里的「无表」指保留 FazyRvc 的字段和布尔表达式，由 Gowin 自动映射。「有表」指 C4 将联合化简得到的真值函数显式映射成多级 LUT4。两者都支持 RVC，都有半字交换，也都使用 FPGA LUT。C2 在这里特指 `mul`，只改变判断乘法所用的字段来源。

以下四组均直接从原版 RTL 生成，未先改 RF25 或 opcode。使用相同的 place 2、route 1、16 MHz 系统约束、20 ns 读地址约束，均未指定 CPU 位置。每个双列数值按 CPU / 整机排列。完整译码含半字交换，扩展译码另计依赖指令和阶段的 LUT。

| V6.1.2 同配置 | 完整 / 扩展译码 LUT | LUT | CLS | MUX | LUT+ALU+MUX | 译码等效 / 整机 MHz |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 原版，无表 | 206 / 230 | 476 / 715 | 310 / 452 | 99 / 123 | 607 / 905 | 25.069 / 18.214 |
| 仅加 C4 真值表 | 192 / 213 | 464 / 691 | 297 / 434 | 99 / 123 | 595 / 881 | 26.937 / 17.126 |
| 仅改 C2 乘法判断，无表 | 233 / 259 | 511 / 746 | 319 / 466 | 98 / 122 | 641 / 935 | 25.328 / 16.000 |
| C2 + C4 真值表 | **182 / 207** | **453 / 683** | **287** / 436 | 99 / 123 | **584 / 873** | **27.293** / 16.804 |

四组的 FF 均为 50 / 178，ALU 32 / 67，BSRAM 2 / 8，DSP 0 / 0。10 根寄存器读地址线始终在纯译码内。详见[补测资源和验证记录](asic_v6.1.2_rtl_c/no_table.csv)。

| 如何计算收益 | 完整译码 LUT | CPU / 整机 LUT | CPU / 整机 CLS | 译码等效 / 整机 MHz 变化 |
| --- | ---: | ---: | ---: | ---: |
| 原版 → 仅 C4，隔离真值表 | −14 | −12 / −24 | −13 / −18 | +1.868 / −1.088 |
| 仅 C2 → C2 + C4，保持新乘法判断 | −51 | −58 / −63 | −32 / −30 | +1.965 / +0.804 |
| 仅 C4 → C2 + C4，隔离后续乘法改动 | −10 | −11 / −8 | −10 / +2 | +0.356 / −0.322 |
| 原版 → C2 + C4，全部改动 | −24 | −23 / −32 | −23 / −16 | +2.224 / −1.410 |

**按原版乘法判断，真值表单项节省译码 6.8%、CPU 2.5%、整机 3.4% 的 LUT。** 单改 C2 在原版上增加了 35 / 31 个 LUT，因此第二行从一个较大的电路起算。两项效果相互影响，不能把 51 个译码 LUT 当作相对原版的节省。组合方案相对原版少 11.7% 的译码 LUT，整机 Fmax 下降 1.410 MHz。若优先整机 CLS，四组中只做 C4 最小。

**与此前数字的关系。** 原版普通布线的 310 / 452 CLS 与正式版经过位置压紧和 route 2 的 276 / 427 CLS 分开统计。正式版同为 476 / 715 LUT，整机 17.239 MHz。组合方案在普通布线下比正式版多 11 / 9 CLS。没有对组合方案重新做物理优化，不能由同配置下的 CLS 节省推断会低于正式版。

另外复跑了只做过 [RF25 逻辑改动](asic_v6.1.2_rf25.md) 的无表对照，译码 209，CPU / 整机 480 / 717 LUT、299 / 443 CLS。下文的 `base` 是在此之上[再改写 opcode 位 4、5、6](asic_v6.1.2_dc.md) 的 `ahi_ref`，译码 204，CPU / 整机 469 / 702 LUT。由此得到的 22 个译码 LUT 降幅只适用于上一轮起点。直接从原版生成的 C4 及 C2 + C4 资源和时序分别与原实验的 lutifs 和 mul-lutifs 一致。

## 各步独立测量

每个单项都从 base 出发。表中括号为相对 base 的 LUT 增减，不能逐行相加。所有资源取自 Gowin 实际布线结果。所有面积双列均按 CPU / 整机排列。完整译码是仅依赖指令 RAM 与 PC[1] 的 LUT，含半字交换。扩展列还计入同时依赖指令和阶段状态或响应的 LUT。纯阶段逻辑和操作数相关逻辑都可能在扩展列之外，因此另查 CPU 和整机。

| 步骤及变体 | 完整译码 | 扩展 | CPU / 整机 LUT | CPU / 整机 CLS | RF 等效 / 整机 MHz |
| --- | ---: | ---: | ---: | ---: | ---: |
| base（ahi_ref） | 204 | 227 | 469 / 702 | 303 / 437 | 26.801 / 16.068 |
| C1 a，RS1 与 RD | 196 (−8) | 250 | 499 / 734 | 318 / 459 | 25.482 / 16.200 |
| C1 b，RS2 与 RD | 191 (−13) | 253 | 502 / 737 | 319 / 459 | 25.016 / 16.093 |
| C2 reg，复用 split | 204 (0) | 227 | 469 / 702 | 303 / 437 | 26.801 / 16.068 |
| C2 mul，展开字段判乘 | 222 (+18) | 249 | 491 / 732 | 314 / 457 | 27.169 / 16.739 |
| C3 storeq，S 型立即数与 RS2 | 184 (−20) | 227 | 483 / 716 | 304 / 446 | 26.765 / 16.006 |
| C4 lutfs，只映射展开字段及短指令 | 191 (−13) | 213 | 465 / 692 | 290 / 433 | 27.580 / 16.633 |
| C4 lutifs，同时映射低立即数 | 192 (−12) | 213 | 464 / 691 | 297 / 434 | 26.937 / 17.126 |
| C2 mul + C4 lutifs | **182 (−22)** | **207** | **453 / 683** | 287 / 436 | 27.293 / 16.804 |

**C1** 分别测试直接按响应选择读写地址，以及把阶段并入压缩指令字段的选通条件。保留 U/J 等指令中原本也会读出的地址。a、b 只有 5 根读地址线仍是纯指令函数，另 5 根引入了阶段输入。b 的扩展部分从 23 增到 62 LUT，超过纯译码减少的 13 个。该架构中寄存器堆读写是不同端口，直接共用输出需要付出选择成本。

**C2** 对展开后的 opcode、funct3 及实际乘移控制按优先级划分 EX 首拍。每类单独翻转 72 个纯输出和 24 个混合控制，再对所有 X 做联合检查。乘法、移位、Load、Store、分支、跳转、U 型、按位、其余整数、其余编码分别保留 30、27、32、33、20、18、36、29、30、42 个不同的纯函数。详见[分类表](asic_v6.1.2_rtl_c/classes.csv)。0 或 1 只表示该极性有可观察影响，01 表示两者均有，X 在该组联合释放安全，R 表示单独可放但联合时保留。类别按顺序排他，分类使用硬件译码，包含其余编码。这些计数不能相加，也没有将各组单独的无关项任意合并。

C2 单独测试逻辑指令 useA、乘法、移位、寄存器操作数选择、组合控制、分支。没有独立面积收益。mul 将原本观察门控原生字的乘法判定改为观察已展开字段，单独做时 Gowin 重新分解了上游逻辑，代价较大。固定 C4 展开字段后，mul 可去掉对另一套原生字段的依赖。在同一 lutifs 上额外节省 10 / 11 / 8 个完整译码、CPU、整机 LUT。

**C3** 分别测试寄存器移位量与立即数的共享、偏移量选择、Store 偏移量借用 RS2、低立即数驱动读端口。storeq 的 5 根 RS2 地址线改为依赖阶段，扩展译码持平，CPU 反增 14 LUT。保留正常取址和重定向的数据通路。

**C4** 将以前严格等价的 strict2 多级网络作为候选 LUT 函数字典，按 RTL 实际使用的展开字段及控制函数选择节点。将取反吸收到 LUT 的 INIT 和后级引脚极性，删除未用节点。i 额外映射低 5 位立即数，m 额外映射乘法、负载及扩展控制，a 映射按位和移位控制，r 映射间接跳转及寄存器选择。s 通过 BDD 对当前根函数做等价的四输入重新选取，f 单独引入原 fast 的两个局部表达式，再对完整使用环境验证。最终只取 RTL 所需根，未要求旧的 73 根同时存在。表中的完整译码由布线网表重新追踪，包含 Gowin 自动生成的其余控制。

直接移植旧 fast 的整套展开字段未通过新边界的 SAT。反例为 RAM 读数 0xb0204416、PC 0x16fc、EX 首拍、rsp 为 0。首半字 0x4416 是 C.LWSP，访存观察项不一致。旧 O0 只保证在原有消费者下等价，在前移到展开指令后会影响位 12。故保留原始 O0 路径，仅转移 new_n256 和 new_n161，未豁免异常编码或访存控制。这个失败探针没有布线。

## 组合与取舍

| 方案 | 完整 / 扩展 LUT | CPU / 整机 LUT | CPU / 整机 CLS | LUT+ALU+MUX | RF 裕量 ns | RF 等效 / 整机 MHz |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| base（ahi_ref） | 204 / 227 | 469 / 702 | 303 / 437 | 600 / 892 | +1.344 | 26.801 / 16.068 |
| mul-lut | 184 / 212 | 457 / 690 | 285 / 438 | 588 / 880 | +0.391 | 25.498 / 19.132 |
| mul-luti | 184 / 209 | 455 / 685 | **280** / 429 | 586 / 875 | +2.639 | 28.800 / 18.122 |
| mul-lutis | 183 / 208 | 454 / 684 | 284 / **426** | 585 / 874 | +1.198 | 26.593 / 19.062 |
| mul-lutifs | **182** / 207 | **453 / 683** | 287 / 436 | 584 / 873 | +1.680 | 27.293 / 16.804 |
| branch-mul-lutis | 182 / **205** | 456 / 688 | 286 / 434 | 587 / 878 | +0.314 | 25.399 / 17.297 |
| 历史 rfast | 182 / 未复测 | 451 / 680 | 283 / 434 | 582 / 870 | +1.195 | 26.589 / 16.016 |

原实验 45 组的 CPU / 整机固定为 FF 50 / 178，ALU 32 / 67，MUX 99 / 123，BSRAM 2 / 8，DSP 0 / 0。CPU CLS 包含共享位置，整机 CLS 取工具总数。最小 LUT 版本的 10 根读地址线都留在纯指令边界。其 57 个布线边界输出是自动映射后的跨界连线数，不能与 RTL 的 66 个不同函数或旧边界 73 根直接比较。选择最低 LUT 时保留历史 rfast，若优先 CPU CLS，可评估 mul-luti。只比本轮的后两种映射时，mul-lutis 比 mul-lutifs 多 1 LUT，换来整机少 10 CLS、Fmax 高 2.258 MHz。

## 验证

[全部 45 组资源、时序、网表散列与仿真结果](asic_v6.1.2_rtl_c/routes.csv)中，含一组参考基准，45 组通过组合 SAT、IRAM 和 RVC 布线后功能仿真，41 组通过时序与结构审计。SAT 对正常运行的 ID、EX、乘移迭代、MEM、重定向及启动取指分别观察寄存器读写、状态更新、累加器、总线与 PC，EX 和迭代同时覆盖两种 rsp。输入不限定程序或指令合法性。证明不含复位、调试和中断，也没有证明任意非法状态下的全时序等价。原厂原语的 Icarus 网表仿真每组观测 100 次真实 RAM 取指、48 次 x28 写入，以及 RVC 测试中的 27 次跨字取指，覆盖 PC+2、PC+4、乘法和移位。

沿用 16 MHz 系统约束与 RF 20 ns 半周期预算。RF 等效频率由 500 / (20 − 裕量 ns) 折算，只表示译码至寄存器读地址的限制。整机频率取 Gowin 报告。common 整机 15.762 MHz，read 的 RF 裕量 −0.290 ns 且整机只有 15.847 MHz。shift、upper-lutis 的状态位 0 新增译码沿数据依赖，原时序例外不再满足结构审计。这四组均不推荐，没有为通过验收放宽约束。

[跑分原始计数](asic_v6.1.2_rtl_c/bench.json)来自生成 RTL 的 Verilator 仿真，使用同一固件。base、mul-luti、mul-lutis、mul-lutifs 的 CoreMark Zmmul `-O3` 都为 700,598 周期、250,881 条退休指令、9,468 次乘法、1.427352 CoreMark/MHz。Dhrystone 100 均为 73,826 周期、36,213 条退休指令、0.770937 DMIPS/MHz。按各自整机 Fmax 折算，四组依次为 22.935、25.866、27.208、23.985 CoreMark。候选跑分为控制编译开销，将本地仿真库中的 LUT 原语换成 INIT 索引，LUT1 至 LUT8 每种以 4 个 INIT 掩码穷举输入对照原模型。综合、布线及网表仿真保留原库。没有上板，没有按 27 MHz 报整机分数，也未将 Gowin 原语面积换算为 ASIC GE。

### 补测验证与复现

五份 RTL 均通过 Yosys SAT 对照、时序审计和布线后 IRAM / RVC 仿真。以原版为参考比较 C2、C4 和组合方案，原版和 RF25 再与 ahi_ref 对照。使用相同固件和下文的 Verilator 仿真方法，五组 CoreMark Zmmul `-O3` 均为 700,598 周期、1.427352 CoreMark/MHz，Dhrystone 100 均为 73,826 周期、0.770937 DMIPS/MHz。按原版、仅 C4、仅 C2、C2 + C4 的整机 Fmax 分别折算为 25.998、24.445、22.838、23.985 CoreMark。未上板。

原版输入文件取自 `../asic612-rf25/build/replay_base/MuraxJtag.v`，与 `../asic611-cls/build/compact16/MuraxJtag.v` 逐字节相同。RF25 取自 `../asic612-dc/build/ref/MuraxJtag.v`。在下文原实验复现命令生成 base 后，可在根目录将以下 Python 片段交给 `python -B -` 重跑补测。网表测试及跑分同下文，使用各自的设计目录。

```python
import sys, shutil
from pathlib import Path
sys.path.insert(0, 'script/asic')
from rtl_c import make, solve, read_gold
from rvc_dc_route import build
from phase_stats import report
base, out = Path('build/recheck/base'), Path('build/recheck_no_table')
gold = read_gold(base)
orig = Path('../asic612-rf25/build/replay_base/MuraxJtag.v').read_text()
rf = Path('../asic612-dc/build/ref/MuraxJtag.v').read_text()
cases = {'v612': orig, 'rf25': rf}
for key in ('mul', 'lutifs', 'mul-lutifs'):
    cases['v612-' + key] = make(orig, key)
for name, text in cases.items():
    d = out / name
    d.mkdir(parents=True)
    shutil.copytree(base / 'rtl', d / 'rtl')
    for f in ['build_gowin.tcl', 'MuraxV4.8.44.gprj', 'gw_jtag.v',
              *[p.name for p in base.glob('MuraxJtag.v*.bin')]]:
        shutil.copy2(base / f, d / f)
    (d / 'MuraxJtag.v').write_text(text)
    solve(gold if name in ('v612', 'rf25') else orig, text, d)
    build(d)
report(base, [out])
```

## 原 45 组复现

在本工作树根目录使用 PowerShell。基准为 [DC 实验](asic_v6.1.2_dc.md) 的普通 ahi_ref 工程，Gowin 1.9.11.03 Education、GW1NSR-LV4CQN48PC6/I5。使用空的输出目录，脚本不覆盖已有测量。以下命令按 C1 至 C4 顺序重跑，最后一组是交叉验证。

```powershell
$base = '../asic612-dc/build/ahi_ref'
$out = 'build/recheck'
python -B script/fpga/rtl_c.py $base $out base a b ra rb
python -B script/fpga/rtl_c_classes.py $base build/recheck_ex
python -B script/fpga/rtl_c.py $base $out logic mul shift reg group branch
python -B script/fpga/rtl_c.py $base $out amount split common offset store storeq read
python -B script/fpga/rtl_c.py $base $out lut luti lutm lutim lutima lutimar luts lutis lutfs lutifs
python -B script/fpga/rtl_c.py $base $out mul-lutima mul-lut mul-luti mul-lutm mul-luta mul-lutma mul-lutir mul-lutmr mul-luts mul-lutis mul-lutas mul-lutirs mul-lutfs mul-lutifs upper-lutis logic-mul-lutis branch-mul-lutis
python -B script/fpga/phase_stats.py $base $out
```

每项先生成相对于基准的独立 RTL 并运行 Yosys SAT，然后执行相同的 build_gowin.tcl，生成位流和 CLS 归属表。phase_stats 逐字节核对 SDC、CST、工程文件和 Tcl。IRAM 和 RVC 回归分别对每项 impl/pnr/MuraxV4.vo、gw_jtag.v、原厂 gw1n/prim_sim.v 及 tests/asic 下的 routed_iram_tb.v、routed_rvc_tb.v 使用 Icarus 的 `-g2012 -DSYNTHESIS -DRVC_TEST`，再运行 vvp。RVC 使用已生成的 build/isa/rtl/rvc/images.hex。跑分入口为 `python -B script/fpga/benchmark.py <设计目录> --coremark-o3`。
