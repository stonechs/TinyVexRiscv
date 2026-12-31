# AsicNano V6.1.2 从 RTL 提取译码输出和各阶段的有效条件

2026-12-31，`exp/asic612-rtl-ab`，起点 `e34e7da1`。本轮完成 A、B，只读分析。输入是[上一轮使用的 ahi_ref](asic_v6.1.2_dc.md) 的综合前 MuraxJtag.v，PC13、RVC 开、IRQ 关，包含对 SpinalHDL 生成文件的既有改写。未改 Scala、CPU、SoC、时序约束或布局。下文不使用 Gowin 综合与布线网表提取信号。

**保留原来的执行数据通路时，纯指令译码有 66 个不同的布尔函数。只按阶段互斥分时，51 路足以承载这批函数。允许接收端取反时为 49 路。** 这些是给定边界、给定分时规则下的逻辑通道数。真正实现仍需阶段选择和布线，不能直接推算 LUT、CLS 或频率。

## A　两种 RTL 边界

从寄存器堆读写、下一状态、累加器、指令 RAM 请求、数据总线反向追踪。只要某位仅依赖指定输入，而使用它的下一级还需要其他输入，就在此处记录这个输出。直接到达观察点的纯信号也计入。别名使用同一个位编号，纯译码内部连接不单独计数，外部直通的 PC、状态和响应位不计。保留 RTL 明确实例化的原语。Yosys 仅对进程展开、常量表达式和无用逻辑做前端处理，提取前不做 LUT 映射。之后才展开原语模型以验证功能。

| 允许的输入 | 边界位 | 消费端引脚位 | 严格不同函数 | 允许反相 | 仅按阶段分时 | 分时及反相 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 交换后的 32 位指令 | 72 | 212 | 66 | 63 | 51 | 49 |
| 指令 + 6 位状态 + 取指响应 | 91 | 278 | 83 | 81 | 60 | 59 |
| 上一行扣除纯状态函数 | 78 | — | 73 | 71 | 58 | 57 |

第二种边界将部分执行和取指控制并入译码。83 个函数中，51 个只依赖指令，22 个还依赖阶段或响应，10 个只依赖状态或响应。后者包含计数器递减等逻辑。去掉这 10 个后恰有 73 个函数，与[以前的 73 路](asic_v6.1.2_espresso.md)编号、含义和分解位置都不同。两种边界不能相加。操作数、累加器、返回数据或更多下游控制还会影响结果，另列于 controls.csv，也不能再加进译码输出数。

### 72 位如何变为 66 个函数

| 纯指令表编号 | 恒等关系 | 冗余表示数 |
| --- | --- | ---: |
| D02、D10、D69 | 数据宽度为零、乘法低两位为零、读字节判断都等于 inst[13:12] == 0 | 2 |
| D05、D70 | EX 的 SLT 选择条件与 MEM 的 slt 相同 | 1 |
| D11、D12 | 两个宽 MUX 采用相同的 PC_INCREMENT 条件 | 1 |
| D21、D24 | 乘法高部判断均为 inst[13:12] 的归约或 | 1 |
| D25、D28 | 移位单元和操作数选择的移位判定相同 | 1 |

进一步把 D02 与 D21 所在的两组、D03 与 D34、D13 与 D65 分别按互补配对，可从 66 组降至 63 组。取反是否免费要看接收端的映射。综合器可能已经共享这些逻辑，6 个重复表达式不代表能回收 6 个 LUT。

## B　有效阶段

状态记为 S，取指响应为 V。普通 MEM 与 ID 共用状态编码，下降沿前的旧指令用于提交，响应到达后读新指令的源寄存器。EX 和迭代列观察上升沿提交时的值。重定向单列，区别于普通顺序取指。

| 阶段 | 条件 | 比较的有效结果 | 纯指令位 | 纯指令不同函数 | 加阶段后不同函数 | 其中与指令有关 |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| ID | V=1，S∈{0,2,3} | 读使能、两路读地址、下一状态 | 10 | 10 | 12 | 11 |
| EX 首拍 | V=0，S=4 | 状态、累加器、数据总线 | 55 | 51 | 60 | 58 |
| ITER 迭代 | V=0，S[5]=1，乘法或移位 | 同 EX | 48 | 44 | 59 | 51 |
| MEM 正常提交 | V=0，S=2 | 写使能、写地址和数据、下一条取指 | 15 | 15 | 26 | 23 |
| REDIRECT | V=0，S=3，有分支或跳转控制 | 写回、目标取指 | 26 | 26 | 38 | 35 |
| BOOT | V=0，S=0 | 取指使能、PC 地址 | 0 | 0 | 12 | 9 |

| 迭代细分 | 纯指令不同函数 | 加阶段后不同函数 |
| --- | ---: | ---: |
| 移位继续 | 25 | 40 |
| 移位最后一拍 | 24 | 30 |
| 乘法继续 | 35 | 48 |
| 乘法最后一拍 | 36 | 44 |

细分以原始电路的 IS_MUL 和 continue 区分，主表迭代列覆盖四种情况。细分后的可放开组合可能不同，不能把四行直接相加或把各自的无关项混用。引导取指没有纯指令输出需求，仍需状态控制给出正确的取指地址。

### 阶段复用有哪些限制

- 纯指令表中 D35～D39 连接 RS1 地址，也在 EX 作为指令字段使用。D40～D44 连接 RS2 地址，EX 和迭代仍要用这些位。D46～D48、D30、D31 对应写回地址，MEM 和重定向时需要。按阶段可让一组读地址与写地址使用相同通道。不能在 ID 后把这两组源地址字段全部当成无关项。
- pcAdd 在普通 MEM 和启动时要保持 1，EX 和迭代时要保持 0，重定向时两种值都会被观察到。rs 在普通 MEM 和重定向时要保持 0。JALR、迭代反馈、带链接跳转的写回都保留了对应观察点。
- 纯指令表有 51 个不同函数在 EX 首拍至少各有一个输入需要。若仅按阶段分配，EX 这 51 个函数之间不可共享。脚本以这个峰值建立通道，把其余函数放入没有阶段冲突的通道，构造出同样宽度的分配。允许反相时按互补组合并再独立分配。这里没有利用 EX 内不同指令之间的互斥，也没有证明任意编码或重构下的全局最小值。

### 联合无关项的实际反例

在原始 RTL 的 wideMux_35_I0 中有一项 `(!jalr) && (SRC1_CTRL == PC_INCREMENT) && SHORT_INST`。对 MUL x1,x2,x3（0x023100B3），D11 和 D65 都为 0。PC、操作数 A/B、累加器取 0，V=0，S 取 34 或 32。Z3 验证单独翻转任一项均无差异，二者一起翻转则有差异。脚本在乘法细分时按固定顺序保留 D65。该反例来自组合状态注入，没有宣称是程序实跑轨迹。

## 验证与文件

1. 把寄存器堆两路输出、PC、累加器、状态、响应和读回数据等作为独立的截面输入。以正常运行的总线握手为准，复位、调试暂停、单步和加载器占用不活动。指令位模式不按 59 类筛选，未额外屏蔽 SYSTEM、C.EBREAK 或保留编码。保留读使能下的两组地址及 EX 累加器的实际捕获，因而统计偏保守。仅分析上述采样场景，不证明每种状态都可达。
2. 按位构造 BDD，Z3 对所有输入和两个半字方向检查导出的每一位与 RTL 相等。指令低两位不为 11 时另查不依赖第二半字。下游观察时只翻转跨边界的负载，纯译码内部使用原值。对下游具名控制单独设探针。
3. 在每个阶段对每位分别限定原值为 0 或 1，求是否存在翻转后改变任一有效结果的输入。再允许所有候选 X 和下游探针任意同时翻转。若出现反例，按输出顺序逐项放开并保留冲突项，最后再次检查整组 X 无反例。各阶段单独验证。该步骤没有求逐条指令的最大无关集合。
4. Icarus 用 2,048 组固定种子随机向量，将截面模块与原始 VexRiscv 逐项比较，包含读写、PC、总线、结果及由原始条件重建的下一状态。测试通过。未对改写电路进行仿真、综合、布线、跑分或实板测试，本轮没有产生改写电路。

| 内容 | 纯指令 | 含阶段 |
| --- | --- | --- |
| 每个输出及其 10 列有效条件 | [outputs.csv](asic_v6.1.2_rtl_ab/instruction/outputs.csv) | [outputs.csv](asic_v6.1.2_rtl_ab/staged/outputs.csv) |
| 下游控制探针 | [controls.csv](asic_v6.1.2_rtl_ab/instruction/controls.csv) | [controls.csv](asic_v6.1.2_rtl_ab/staged/controls.csv) |
| 实际消费端 | [consumers.csv](asic_v6.1.2_rtl_ab/instruction/consumers.csv) | [consumers.csv](asic_v6.1.2_rtl_ab/staged/consumers.csv) |
| 按阶段汇总 | [phases.csv](asic_v6.1.2_rtl_ab/instruction/phases.csv) | [phases.csv](asic_v6.1.2_rtl_ab/staged/phases.csv) |
| 分时可行分配 | [slots.csv](asic_v6.1.2_rtl_ab/instruction/slots.csv) | [slots.csv](asic_v6.1.2_rtl_ab/staged/slots.csv) |
| 全域输出函数 | [functions.json](asic_v6.1.2_rtl_ab/instruction/functions.json) | [functions.json](asic_v6.1.2_rtl_ab/staged/functions.json) |

D 是原始输出位，F 是精确函数，P 是允许反相的函数组，C 是下游控制探针。编号在各表内独立。CSV 中 X 表示整组可以放开，0 或 1 表示只有该原值被观察到，01 表示两种原值均存在有效场景。R 表示单独翻转无差异但联合放开不安全。0、1 不等于已经证明可以无条件绑常量。phases.csv 中 both_values 按原始位统计。consumers.csv 的 raw.v 行号对应提取脚本生成的截面文件。

functions.json 中 roots 依 D 编号索引，节点 0、1 为常量，其余节点为 [变量号, 取零分支, 取一分支]。变量 0～15 为交换后的首半字，16～31 为次半字，32～37 为 S 的低位到高位，38 为 V。只存储可达的 BDD 节点，无需遍历整张输入表。

## 复现

参考文件按 CRLF 归一后的 SHA-256 为 `2c2cc48a5a15dfa7bfc4c95a14b959c3f2165e43b462e06d019fc7349e07fa82`。可按[原构建说明](asic_v6.1.2_dc.md)生成 ahi_ref。Python 3.12，OSS CAD Suite 20261118 的 Yosys、Z3 和 Icarus。保留 Python 的断言检查。两次独立运行均通过各自的 BDD 和联合扰动检查，另按输出矩阵复核每条通道的分配和阶段峰值。

~~~powershell
$base = '../asic612-dc/build/ahi_ref'
python -B script/asic/rtl_ab.py $base build/rtl
python -B script/asic/rtl_ab.py $base build/staged --stage
$suite = Split-Path (Split-Path (Get-Command yosys).Source)
$env:PATH = "$suite/bin;$suite/lib;" + $env:PATH
New-Item -ItemType Directory -Force build/tester
Copy-Item "$base/MuraxJtag.v_toplevel_system_cpu_RegFilePlugin_regFile.bin" build/tester/
iverilog -g2012 -s tb -o build/tester/rtl_ab.vvp build/rtl/raw.v "$base/MuraxJtag.v" "$suite/share/yosys/gowin/cells_sim.v" tests/asic/rtl_ab_tb.v
Push-Location build/tester
vvp rtl_ab.vvp
Pop-Location
~~~

两次运行的 report 子目录分别对应本文 instruction、staged。raw.v、raw.json、probe.json、observe.v、model.smt2 和日志留在工作树的 build 目录，可追查每一位的消费位置与求解条件。脚本只接受当前参考 RTL，改动 RTL 后需复核状态提取、信号名称、消费边界和反例编号。
