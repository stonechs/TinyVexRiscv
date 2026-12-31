# AsicNano V6.1.2 全输入域的 73 输出联合化简

2026-12-31，`exp/asic612-symbol`，起点 `0b598560`。沿用[半字交换实验](asic_v6.1.2_word.md)的 PC13、RVC 开、IRQ 关和 73 个输出。未修改 Scala、板级 PLL、布局策略、引脚或时序例外。

**逐位严格等价的结果为 186 LUT。允许已证明不影响执行的输出位变化后，满足 RF25 的最小结果为 182 LUT。** 180 LUT 的功能验证通过，读地址路径不满足 25 MHz。170 LUT 按完整译码统计，验收方案仍差 12 LUT。

## 1. 不按类别标记无关项

交换后指令记为 W = {T,H}。H[1:0] 为 00、01、10 时只需 H，第二半字任意。H[1:0] 为 11 时，T 的 16 位全部保留，包含保留编码。PC[1] 仅选择方向。译码器输入没有加入阶段或数据通路状态。

从原始 204 LUT 的布线网表提取 73 个输出和 278 处外部连接。用 `bad(W,E,F)` 表示只在输出的外接负载上翻转集合 F 后，某个有效观察点发生变化。E 覆盖两个方向、阶段、取指响应和任意数据环境。观察点沿用 phase_mapped 的寄存器堆读写、状态、累加器、PC、RAM 和外设，包含多拍、启动和重定向场景。按正常运行模式固定复位和加载器占用。未豁免 SYSTEM、C.EBREAK 或保留指令。

对输出 i，先求单独的依赖条件，再逐步求联合允许集合。

1. 求解 `Care_i(W) = 存在 E，使 bad(W,E,1<<i) 成立`。每个反例只固定环境，以 BDD 一次计算该环境下所有能产生差异的 W。为覆盖立即数与寄存器相等、相加等条件，部分反例把寄存器或迭代值表示成 W 的函数。每次确认覆盖当前反例，直到 Z3 证明遗漏集合为空。
2. 加入第 i 位时，允许此前已放开的位在各自无关域内任意翻转，重算 i 的依赖条件。先处理 O46，再按序处理其余位。联合结果受顺序影响。独立新建求解器检查全部 73 个掩码同时有效时 `bad` 不可满足。
3. 从 197 LUT 严格版出发，将每个候选节点的可观察性沿共享网络反推。用一对输出值不同的输入排除不能区分它们的 LUT4 输入组合，尝试重新接线、消除内部节点、合并兼容函数。每次替换都重新检查整个输出向量，最终再对布线结果独立做 Yosys SAT 验证。

所有 W 都在求解范围内。无关集合的计算由求解器检查完整性，逻辑最小化采用有搜索预算的启发式算法，未证明全局最小。

| 无关项统计 | 旧 59 类联合 | 单独投影 | 新的联合投影 |
| --- | ---: | ---: | ---: |
| 压缩首半字 × 输出，第二半字折叠 | 1,143,402 | 1,251,116 | 1,176,181 |
| 原生路径 32 位输入 × 输出 | 24,830,279,680 | 29,670,188,864 | 28,262,728,224 |
| 按所有 32 位输入等权 | 31.82% | 35.61% | 33.60% |

等权统计将压缩行乘 65,536，再加原生行，分母为 73 × 2³²。该比例与上一轮 59 × 73 类别格子的占比口径不同。18 个输出需要收紧单独结果，44 个输出的联合依赖条件使用了 T。例子是 `ADD x1,x2,x3`（003100B3）和 `MUL x1,x2,x3`（023100B3），两者 H 相同。O36 在前者可标 X，后者需要保留。

[完整的符号函数](asic_v6.1.2_symbol/care.json)保存 BDD 节点和 single、care 两组根。节点 0、1 为常量，其他节点为 [输入位, 零分支, 一分支]，根值为 1 表示必须保留。位 0 至 15 为 H，16 至 31 为 T。从参考 VO 再次独立求解全部 73 位，压缩后的 1,758 个节点及两组根完全相同，新建 Z3 进程再次验证联合无反例。[逐输出表](asic_v6.1.2_symbol/outputs.csv)列出计数、联合条件依赖位及 182 LUT 版实际变化。

## 2. 逻辑优化与独立对照

| 同一 197 LUT 起点 | 逐位严格 | 旧 59 类掩码 | 全输入域 |
| --- | ---: | ---: | ---: |
| 第一轮重新选取 LUT 输入 | 187 | 185 | 185 |
| 第二轮继续消除内部节点 | 186 | 183 | 183 |
| 共享兼容函数，RF 深度最多 6 级 | 186 | 182 | 182 |
| 共享兼容函数，不限 RF 深度 | — | 181 | 180 |

对照采用同一搜索顺序、预算和输入网表。183 和 182 LUT 两组的新旧掩码均生成各自逐字节相同的 BLIF。取消分类独有的收益在不限深度时为 1 LUT。O36 复用让旧掩码不允许变化的 25,165,824 个 32 位输入出现差异。读地址逻辑从 6 级增长到 11 级，未通过 RF25。其他主要收益来自重新选择既有节点、合并共享函数。

| 方案 | 输出实际发生变化的编号 | 输出保证 |
| --- | --- | --- |
| e186 | 无 | 所有输入下全部 73 位逐位一致 |
| rd | 0、51、60、68 | 仅压缩编码有差异，原生路径逐位相同 |
| rfast | 0、27、51、60、68 | O27 在部分原生输入也变化，所有变化仅发生在联合无关域 |
| rshare | 0、27、36、51、60、68、72 | 在联合无关域内允许变化，时序负例 |

## 3. Gowin 整机布线

GW1NSR-4C，Gowin Education 1.9.11.03。采用上一轮原语模型重建流程，未扫布局种子或添加位置约束。完整译码含 34 个交换与使能 LUT。CPU 资源使用 VO 实例前缀，CPU CLS 从数据库估算并计入共享位置，整机 CLS 取 Gowin 报告。译码 MHz 只表示指令 RAM 或 PC 到寄存器堆读地址的半周期等效频率，整机为 16 MHz 约束下的 HTML Fmax。原版标签另有布局压紧和不同定向约束。

| 方案 | 完整译码 LUT | CPU / 整机 LUT | CPU / 整机 CLS | CPU / 整机 LUT+ALU+MUX | RF 裕量 ns | 译码 MHz | 整机 MHz |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| [V6.1.2 标签](asic_v6.1.2_rvc_e.md) | — | 476 / 715 | 276 / 427 | 607 / 905 | — | 19.769 | 17.239 |
| 上轮严格版 | 197 | 466 / 695 | 295 / 444 | 597 / 885 | +0.497 | 25.637 | 16.058 |
| 上轮放宽版 | 196 | 465 / 694 | 295 / 437 | 596 / 884 | +1.107 | 26.465 | 18.191 |
| e186 严格版 | 186 | 455 / 684 | 286 / 432 | 586 / 874 | +1.526 | 27.065 | 16.411 |
| rc | 185 | 454 / 683 | 282 / 432 | 585 / 873 | +2.328 | 28.293 | 16.524 |
| rd | 183 | 452 / 681 | 283 / 426 | 583 / 871 | +1.826 | 27.512 | 16.443 |
| rfast | 182 | 451 / 680 | 283 / 434 | 582 / 870 | +1.195 | 26.589 | 16.016 |
| r181 | 181 | 450 / 679 | 290 / 429 | 581 / 869 | −5.087 | 19.931 | 14.966 |
| rshare | 180 | 449 / 678 | 289 / 425 | 580 / 868 | −7.700 | 18.051 | 16.268 |

各版 CPU / 整机均为 FF 50 / 178、ALU 32 / 67、MUX 99 / 123、DSP Core 0 / 0、BSRAM 2 / 8。原版标签 RF 路径来源见 [RF25 对照](asic_v6.1.2_rf25.md)。[本轮八次布线数据](asic_v6.1.2_symbol/routes.csv)保留两个失败样本。r181 同时未达整机 16 MHz。

逐位一致要求下选 e186。若接受已证明安全的输出无关项，优先保留 rd。与 rfast 相比，rd 多 1 LUT，整机少 8 CLS，整机频率高 0.427 MHz，原生路径全部输出保持原值。相较上轮 196 LUT，rd 的整机 Fmax 下降 1.748 MHz。尚未移植到 Scala，未合入版本。

## 4. 验证与跑分

八份布线结果都通过 73 个输出、278 处外接负载、两种方向、译码以外连接的检查，并分别通过 Yosys SAT。严格版同时证明输出向量相同，放宽版检查整个差异向量对后端的影响。每份运行 routed_iram_tb 和 routed_rvc_tb，16 项功能回归均通过。未反标 SDF、上板或做 ASIC 映射，未验证板级 27 MHz。

同固件参考 RTL 串行复跑 CoreMark Zmmul -O3 为 700,598 周期、250,881 条退休、9,468 次乘法，1.427352 / MHz。Dhrystone 100 为 73,826 周期、36,213 条退休，0.770937 DMIPS / MHz。候选是布线网表，原有跑分程序依赖 RTL 内部层次，下表按相同周期与各自整机频率折算。

| 折算跑分 | V6.1.2 | 上轮 196 | e186 | rd | rfast |
| --- | ---: | ---: | ---: | ---: | ---: |
| CoreMark | 24.606 | 25.965 | 23.424 | 23.470 | 22.860 |
| DMIPS | 13.290 | 14.024 | 12.652 | 12.677 | 12.347 |

## 5. 复现

使用[上一轮](asic_v6.1.2_word.md)普通布局的原始参考 VO 和严格版逻辑网表。起始 d0g1x40.blif 的 SHA-256 为 `4af58c977e523d64de32a36ebfe7231503abb134eee67664e309cba5d4a56729`。输出目录需为空。重新生成下游模型时校验其哈希，避免对不同电路复用输入编号。旧掩码仅用于对照和统计。

~~~powershell
$b = '../asic612-dc/build/ahi_ref'
$r = 'build/ref'
New-Item -ItemType Directory -Path "$r/impl/pnr" -Force
Copy-Item ../asic612-word/build/ref/impl/pnr/MuraxV4.vo "$r/impl/pnr/"
Copy-Item ../asic612-word/build/div/d0g1x40.blif build/seed.blif
python -B script/asic/symbol_care.py $r build/sym full
python -B script/asic/symbol_stats.py compact build/sym build/sym/full.json build/care.json
python -B script/asic/symbol_stats.py controls $r docs/asic_reports/asic_v6.1.2_word/masks.csv build/controls
foreach ($mode in 'full','strict','classes') {
    $m = if ($mode -eq 'full') { 'build/care.json' } else { "build/controls/$mode.json" }
    python -B script/asic/symbol_fit.py $r $m build/seed.blif "build/$mode-1.blif" -3 1 48
    python -B script/asic/symbol_fit.py $r $m "build/$mode-1.blif" "build/$mode-2.blif" 2 2 120
    python -B script/asic/symbol_share.py $r $m "build/$mode-2.blif" "build/$mode-fast.blif" 1 1 6
    python -B script/asic/symbol_share.py $r $m "build/$mode-2.blif" "build/$mode-share.blif" 1 1
}
python -B script/asic/symbol_share.py $r build/care.json build/full-2.blif build/share2.blif 3 -1
python -B script/asic/symbol_stats.py $r build/care.json build/full-fast.blif build/outputs.csv
python -B script/asic/symbol_route.py $b $r build/controls/strict.json build/strict-2.blif build/e186 build/sym/mapped.v
foreach ($src in 'full-1','full-2','full-fast','full-share','share2') {
    python -B script/asic/symbol_route.py $b $r build/care.json "build/$src.blif" "build/run-$src" build/sym/mapped.v
}
~~~

依次对应 rc、rd、rfast、rshare、r181。e190 是严格条件下从 seed 依次运行 fit 参数 1 0 32 和 −1 1 80，rb 从 e190 使用全输入域条件运行 −2 1 48。fit 的三个数分别控制遍历顺序、允许借用信号的深度增量和每次重选的搜索上限。share 最后一个可选数限定 RF 逻辑深度。所有选项只影响组合逻辑。

仿真使用 OSS CAD Suite 20261118 的 bin 和 lib 目录置于子进程 PATH 首位。Icarus 参数为 `-g2012 -DSYNTHESIS -DRVC_TEST -s <测试台>`，输入各构建的 audit/impl/pnr/MuraxV4.vo、gw_jtag.v、Gowin gw1n/prim_sim.v 和 tests/asic/ 下对应测试台。运行目录内准备 build/isa/rtl/rvc/images.hex。参考跑分入口为 `python -B script/asic/benchmark.py <设计副本> --coremark-o3`。
