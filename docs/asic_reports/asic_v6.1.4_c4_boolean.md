# AsicNano V6.1.4 的 116 个字段 LUT 改写为布尔表达式

2026-12-31，`exp/asic614-c4bool`，基于 `bf3d9449`。硬件基线为正式 AsicNano V6.1.4 `8e2236f1`。对照包括原始 Scala C2、显式 LUT 版、[通用 G](asic_v6.1.4_bdd.md)、[G 接 D6](asic_v6.1.4_bdd_lut.md) 和正式 D6。[六组实测数据](asic_v6.1.4_c4_boolean.csv)包含各设计输入 SHA-256、两种译码口径、资源、时序、三种标准单元库的两种寄存器堆处理方式及仿真周期。

**结论**　保留多级连接并去掉字段 LUT 原语后，完整译码从 181 增至 218 LUT。与 C2 相比仍少 15 个，但与通用 G 相比多 7 个。布尔版的读地址等效频率达到 28.030 MHz，整机 Fmax 为 16.403 MHz。FPGA 仍建议使用正式 D6。ASIC 需要分别考虑工艺和寄存器堆的实现方式。

## 受控改动

原始 C4 有 117 个显式字段 LUT。按要求选用经过 D2 联合无关项优化后保留的 **116 个**，包括 95 个 LUT4、11 个 LUT3 和 10 个 LUT2。表中 D2 和 Bool 是隔离本次改动的直接对照。两者输入均为同一份 D2，只有 116 个实例所在行变化。D2 文件 SHA-256 为 `959db502b87db9e31581fa3275dc32cec7825e72a322b29e52304c46b3a7d6de`。

[转换脚本](../../script/fpga/c4_boolean.py)按 I0 为最低位解释 INIT，在每个节点内尝试各输入的 Shannon 分解，合并常量、相同及互补余因子，用与、或、异或、反相和条件运算表达。每个原节点保留一根同名线和一条赋值，不跨节点展开。例如下列三输入函数的 INIT 为 `8'hb0`。

```verilog
assign c4_new_n153 = (c4_new_n127 & (FazyFetch_firstHalf[11] | ~c4_new_n117));
```

节点之间的连接未变。三个对真值完全无影响的外部输入被省去，涉及 `c4_new_n174`、`c4_o0`、`c4_new_n147`。未加入 keep 或 dont_touch。生成的 `decoder.v` 仅包含这段字段网络，无厂商原语。完整 `MuraxJtag.v` 在本段以外仍保留原 CPU、存储器和板级设计的原语。

## FPGA

Gowin Education 1.9.11.03，GW1NSR-LV4CQN48PC6/I5，PC13、RVC 开、IRQ 关，RF25 约束，place 2、route 1。六组从已验证的输入分别重新综合布线，无物理调优。双数值为 CPU / 整机。完整译码计入半字交换及门控，跨 CPU 层级。CPU CLS 含共享单元。RF 为读地址 20 ns 预算对应的半周期等效频率。

| 方案 | 完整译码 LUT | LUT | CLS | LUT+ALU+MUX | RF MHz | 整机 Fmax MHz | Fmax 折算 CoreMark |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| C2 无表 | 233 | 511 / 746 | 319 / 466 | 641 / 935 | 25.328 | 16.000 | 22.838 |
| D2 原语 | 181 | 452 / 682 | 286 / 432 | 583 / 872 | 25.102 | 17.637 | 25.174 |
| **Bool 布尔版** | **218** | **482 / 720** | **308 / 449** | **613 / 910** | **28.030** | **16.403** | **23.413** |
| G 通用 | 211 | 476 / 720 | 309 / 450 | 607 / 910 | 25.432 | 16.102 | 22.983 |
| G+D6 | 183 | 454 / 692 | 296 / 432 | 585 / 882 | 25.151 | 16.080 | 22.952 |
| 正式 D6 | 170 | 441 / 671 | 275 / 425 | 572 / 861 | 25.610 | 18.420 | 26.292 |

所有方案 FF 50 / 178、ALU 32 / 67、BSRAM 2 / 8、DSP 0 / 0。C2 专用 MUX 98 / 122，其余 99 / 123。全组通过 16 MHz 系统及 RF25 验收。板载 PLL 仍为 27 MHz，没有任何一组满足整机 25 MHz 或 27 MHz。未上板。

### 综合后是否保留原结构

[对照脚本](../../script/fpga/c4_boolean_report.py)在实际布线网表中，按布尔函数查找与 D2 源节点相同或反相的驱动。对同一个逻辑指令，两种 PC[1] 位置必须匹配同一物理驱动和同一极性。字段边界有 38 位，展开指令最低两位同源，故共有 37 个输出节点，其余 79 个为内部节点。

| 方案 | 字段节点匹配数 / 37 | 内部节点匹配数 / 79 |
| --- | ---: | ---: |
| C2 | 34 | 29 |
| D2 | 36 | 79 |
| Bool | 36 | 48 |
| G | 34 | 32 |
| G+D6 | 33 | 34 |
| 正式 D6 | 35 | 67 |

D2 与 Bool 的字段匹配数相同，但布尔版有 31 个原内部函数无法在纯译码 LUT 输出中找到。综合器可以融合、拆开或重新选择中间逻辑。该统计只检查是否有等价函数，不能把 31 个未匹配节点逐一对应到 37 个新增 LUT，也不能据此判断功能出错。

## ASIC

Yosys 0.71+50 和 ABC 按项目锁定的 Liberty 库独立执行 18 次映射。每次同时测两种寄存器堆处理方式。单位为各库最小 NAND2 的整数 GE，双数值为 CPU / 整机。不计 6 个 SP 存储器硬宏、PLLVR 及 GW_JTAG。没有标准单元布局布线，跨工艺数字只表示各自的等效门数。

### 32×32 寄存器堆单列

| 方案 | Nangate45 | SAED32/28 RVT | Sky130 HD |
| --- | ---: | ---: | ---: |
| C2 无表 | 1988 / 3662 | 1868 / 3399 | 2077 / 3723 |
| D2 原语 | 1954 / 3629 | 1880 / 3410 | 2039 / 3675 |
| **Bool 布尔版** | **2039 / 3714** | **1852 / 3382** | **2065 / 3701** |
| G 通用 | 2035 / 3710 | 1876 / 3408 | 2044 / 3680 |
| G+D6 | 2045 / 3775 | 1993 / 3609 | 2163 / 3824 |
| 正式 D6 | 2074 / 3732 | 1943 / 3509 | 2098 / 3691 |

布尔版相对 D2 的 CPU / 整机分别变化 +85 / +85、−28 / −28、+26 / +26 GE。与通用 G 相比，SAED32/28 少 24 / 26 GE，Nangate45 多 4 / 4 GE，Sky130 多 21 / 21 GE。小差异仅反映这一套综合脚本的映射结果。

### 32×32 寄存器堆映射为标准单元

| 方案 | Nangate45 | SAED32/28 RVT | Sky130 HD |
| --- | ---: | ---: | ---: |
| C2 无表 | 15449 / 17123 | 11654 / 13185 | 16086 / 17732 |
| D2 原语 | 15496 / 17171 | 11741 / 13272 | 16029 / 17676 |
| **Bool 布尔版** | **15516 / 17190** | **11820 / 13351** | **16114 / 17761** |
| G 通用 | 15450 / 17124 | 11867 / 13398 | 16000 / 17647 |
| G+D6 | 15496 / 17226 | 11907 / 13523 | 16200 / 17861 |
| 正式 D6 | 15453 / 17111 | 11869 / 13434 | 16095 / 17688 |

计入寄存器堆后，布尔版相对 D2 在三库均增加。两组面积通过两次独立映射取得，不能直接给单列结果加一个固定寄存器堆成本。

A、D2、Bool、G 以各自分层 `MuraxJtag.v` 为输入。正式 D6 和 G+D6 以各自最终扁平化原语网表为输入，通过 [D6 适配器](../../script/asic/d6_area.py)合并两份 FPGA 寄存器堆副本，按 CPU 实例名前缀重建层级。G+D6 的 5 位寄存器地址在网表中是连续切片，适配器已支持这一表示，保留高低固定引脚、位宽、方向和双副本检查。分层与扁平化入口的层级归属不同，判断取消原语的净影响应优先比较 D2 与 Bool。

## 验证和复现

1. 在现有 CPU 消费端重新证明 D2 相对原始 C2 的有效行为。再用 Yosys SAT 在不限制两个输入半字的条件下，比较布尔版与 D2 所有 116 个节点和 38 个字段位。逐个逆向替换赋值后，可完整恢复原版 RTL。
2. Icarus 独立遍历每个原语的全部输入，包含整体译码中不可达的局部组合，共 1,648 行。检查错误的引脚、错误的输入版本、寄存器地址切片方向及宽度。
3. 四组分层 RTL 各执行两项短测，六组 VO 各执行两项短测。六组 VO 各自编译并运行 CoreMark RV32IC Zmmul `-O3` 及 Dhrystone 100 次。所有网表的计分 / 含启动周期分别为 700,598 / 730,287 和 73,826 / 77,449，即 1.427352 CoreMark/MHz、0.770937 DMIPS/MHz。跑分采用 Verilator 和索引式 LUT 模型，无 SDF 延迟。
4. [回归脚本](../../tests/asic/c4_boolean_test.py)核对 C2、G、正式 D6 的既有 FPGA、ASIC 及跑分结果。正式 D6 文件去除创建时间并统一换行后与上轮相同。所有 GE 报告均核对源文件、库文件和校验值。

复现本次转换可直接使用 [V6.1.4 构建](asic_v6.1.4.md) 的工作目录。先运行 `./script/fpga/build.ps1 -CompressedEnable -SkipArea`。以下命令使用空的布尔版输出目录。

```powershell
$w = 'build/asic_v614_rvc_d6_soc_work'
python -B script/fpga/c4_boolean.py "$w/raw" "$w/d2" build/unified/Bool --route
foreach ($tech in 'nangate45','saed32','sky130') {
    python -B script/asic/nangate45.py build/unified/Bool --source rtl --tech $tech
}
```

全组复现时，C2、G 用[通用实验命令](asic_v6.1.4_bdd.md)生成并测量 A 和 G。将同次构建的 `$w/d2` 复制到 `build/unified/D2`。G+D6 按[上轮 LUT 流程](asic_v6.1.4_bdd_lut.md)生成。此轮使用之前已验证的输入文件，重建板级工程及所有布线。正式 D6 直接回放同源 `opt/runs/d6.v`，G+D6 回放 `G/runs/d6.v`，重新核对完整外部连接及消费端等价。G+D6 的板级原语输入在用于 ASIC 统计时复制为同目录的 `D6.v`。板级测试镜像与固件沿用上轮已验证的相同字节。

```powershell
Copy-Item build/G/runs/d6/MuraxJtag.v build/G/runs/d6/D6.v
$fast = '../asic612-rtl-d/build/tester/prim_fast.v'
foreach ($k in 'A','D2','Bool','G','G_d6','D6') {
    $dest = "build/unified/$k"
    $source = 'rtl'
    $mapped = @()
    if ($k -eq 'G_d6') { $dest = 'build/G/runs/d6'; $source = 'd6'; $mapped = @('--mapped') }
    if ($k -eq 'D6') { $dest = 'build/asic_v614_rvc_d6_soc'; $source = 'd6' }
    foreach ($tech in 'nangate45','saed32','sky130') {
        python -B script/asic/nangate45.py $dest --source $source --tech $tech
    }
    python -B tests/asic/unified_sim.py @mapped --stages $k --fast $fast --bench-all --out "build/check_$k"
}
python -B tests/asic/c4_boolean_test.py
python -B script/fpga/c4_boolean_report.py build docs/asic_reports/asic_v6.1.4_c4_boolean.csv
```

单独复现布尔版后如需运行 `--cells-only`，也需先把对应 D2 目录复制到 `build/unified/D2`。实验包 `build/AsicNano-V6.1.4-C4-Boolean.zip` 包含布尔版独立字段模块、完整 RTL、寄存器堆初值、节点映射、证明日志、六组功能和跑分结果及 18 份 GE 评估。
