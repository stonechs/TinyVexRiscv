# Atto V7.1.18 · 从交换前的 33 位输入到译码输出

最新[联合无关项真值表](window_relation.md)共 1,004 行，包含原生 Y、R00 和关联翻转分析。

最新[条件细分表](window_fine_truth.csv)覆盖两种取指方向，共 850 行。见[逐编码复核及输入投影](window_fine.md)。下文保留原 236 行版本的查表方法。

2027-01-01。基线 4f255be2，PC13、RV32C 开启、IRQ 关闭，默认 b300 与可读展开器。推导组合边界，未修改硬件或约束。

| 文件 | 行数 | 查询方式 |
|---|---:|---|
| [联合真值表](window_truth.csv) | 236 | 两种方向的完整输入条件、行内依赖及分离输出，见[逐位 SAT 审计](window_sat.md) |
| [输入表](window_inputs.csv) | 226 | 用 S、H、L 和两列条件确定组号 |
| [功能输出表](window_outputs.csv) | 113 | 组号 → 标准展开、允许的 Y、逻辑寄存器号、立即数及操作类型 |
| [控制需求表](window_controls.csv) | 118 | 组号和追加条件 → 控制位与联合验证后的 X |
| [实际引脚表](window_pins.csv) | 83 | 正常 C 和已列原生指令的 b300 真实输出，含未使用的值 |
| [原生其余编码方程](../../script/atto_dc/native.v) | R00 | 剩余原生编码保留当前 RTL 的组合行为 |

CSV 按文本导入，保留前导零。不同表用组号关联，同名指令可能包含正常、提示或保留编码。行 ID 末位表示 S。实际引脚表对 37 组正常压缩指令额外拆分 C.JAL、C.LUI、C.SLLI，共 42 行，另有 41 行原生。控制需求表再加入 34 组压缩无关编码和 R00。

## 1. 物理输入

S 为 [FazyInstructionRam](../../src/fazy/scala/FazyInstructionRam.scala) 的 rvcHalf，下降沿、取指使能时与 BSRAM DO 一起更新。只考虑 CPU 取指，未混入加载器。S 代表本次取指地址的 PC[1]，不能改接已推进的实时 PC[1]。H=banks[31:16]，L=banks[15:0]。物理输入按 S、H、L 从高到低排列。

| S | H 的来源 | L 的来源 | W[31:16] | W[15:0] |
|---|---|---|---|---|
| 0 | 第 n 行高半字 | 第 n 行低半字 | H | L |
| 1 | 第 n 行高半字 | 第 n+1 行低半字 | L | H |

令 T 是首半字。SHORT = T[1:0] != 11。仅当 SHORT=1 时，另一半字对整条组合输出无关。输入 X 是该行内的通配位，仍须满足附加条件。确定 33 位输入属于哪个组也需要判断固定模式和条件，不能把行内不引用的变量直接当作全局可删除的输入。原生 R00 是上述 41 个原生模式的补集，未将其他 32 位编码擅自放宽为 X。

| 分区 | 双方向行数 | 33 位物理组合数 |
|---|---:|---:|
| 26 类正常压缩指令，37 个条件组 | 74 | 3,730,309,120 |
| 34 组压缩无关编码 | 68 | 2,712,141,824 |
| 41 个原生整数及乘法模式 | 82 | 378,601,472 |
| 其他原生编码 | 2 | 1,768,882,176 |
| 合计 | 226 | 8,589,934,592 |

### 位串约定

- 压缩指令 a…k 对应 T[12]…T[2]。A、B、N 在输入附加条件中分别是 T[11:7]、T[6:2]、{T[12],T[6:2]}。rs1=rs2 比较两个压缩寄存器的低 3 位。offset 为有符号字节位移。Wn 表示 W[n]。追加条件以空格相连表示同时成立。
- 原生 R01…R41 的 A…T 依次表示 W[31]…W[12]，u…y 对应 W[11]…W[7]。R00 的 30 个字母按位置对应 W[31:2]。原生字母大小写区分变量。压缩引脚表的大写 A…K 表示对应小写输入取反，如 I 表示非 i。Dnz = |W[11:7]，notR = !W[14]，Uu = !W[14] & W[12]，Uj = W[13] | Uu。
- 例 C.ADD 的 0XXXXXXXXXXXXXXXX1001bcdefghijk10 和 11001bcdefghijk10XXXXXXXXXXXXXXXX 都输出 P1=bcdef、P2=ghijk、WA=bcdef。S=1 时，bcdef 来自 DO[27:23]，ghijk 来自 DO[22:18]。
- 例 C.LWSP 的标准字宽是 10，b300 实际引脚 SIZE 为 11。控制表写 1X 仅适用于本机将这两种值均按整字处理的约定。换总线或验证引脚完全一致时使用实际引脚表。

## 2. 输出边界

实际表中 Y 为 32 位内部指令，其余 29 项共 54 位。每列从高位到低位。硬件取值来自[提取脚本的 nets 清单](../../script/atto_dc/cut.py)。功能表 IMM32 从标准展开按 I、S、B、U、J 拼接并符号扩展，SH 为零扩展的 5 位移位量。B、J 已含末尾零，U 已左移 12 位。逻辑地址与实际信号分开列，例如 JALR 的基址是逻辑 RS1，实际走 P2。

| 字段 | 含义 |
|---|---|
| SHORT、P1、P2、WA、WE、MW | 长度标志、两个 RF 读口地址、写地址、EX 与 MEM 的组合写意图。WE/MW 未叠加有效和停顿条件 |
| SRC1、SRC2、ZERO、UNS、SUB | 源操作数控制、强制清零、无符号比较、减法与比较控制 |
| BR、F3 | 00 顺序、01 条件、10 JAL、11 JALR。实际 F3 为 Y[14:12]，控制表 BR_F3 仅指送分支比较器的副本 |
| SHIFT、MUL、SLT、LOGIC、DSP | 00 不移位、01 SLL、10 SRL、11 SRA。乘法、置位比较、ALU codeHi/codeLo、乘移通路选择。DSP=0 时加法仍可使用 DSP |
| MEM、STORE、SIZE、LOAD | EX 访存意图、写方向、宽度和读意图。LOAD=MEM & !STORE |
| LO、RS、PC、IM | 立即数低 5 位复用线、源 2 寄存器/PC/立即数选择线 |
| MOP、LEFT、ARITH | 乘法类型、左移方向、算术移位控制。MOP 的 00、01、10、11 依次对应 MUL、MULH、MULHSU、MULHU |

[流水控制](../../src/fazy/scala/FazyPipeline.scala) 中 memory.MEMORY_ENABLE = loadPending，memory.MEMORY_STORE = 0。实际写使能、访存握手、跳转是否成立、结果、物理地址和读数据还依赖流水阶段、寄存器值或外部响应，无法仅靠这 33 位确定。SHAMT 取寄存器时也需要 RF 数据。

## 3. 无关项的使用限制

- 标准 Y 与之前的[逐列 Y 允许模式](sweep.csv)是中间层。控制表按消费者标注独立用途，例如非访存时 STORE/SIZE、非乘法时 MOP、非条件分支时 BR_F3。未使用的逻辑 RD 与实际 WA 分开表示。C.NOP 保留长度、顺序执行、无写回和无访存。原约定的断点、HINT、保留、非法、自定义、未启用扩展可放宽指令内容，SHORT 仍固定为 1，不能依赖这些编码无副作用。
- 控制需求表中的 X 已按[联合 SAT 边界](window_sat.md)验证。独立消费者的 X 不能反推为共享源的 X。功能表 Y 允许模式需要重新译码，与分离后的 Y 掩码不能叠加。复现联合表请使用[完整命令](window_sat.md)，下列命令只检查基础表。

## 4. 验证

基于已有的 V7.1.18 两套 RV32C 工程，使用 Yosys 提取实际组合逻辑，Icarus 枚举 65,536 个首半字。验证 28,460 个正常压缩编码的展开、引脚位串与掩码。SAT 以 S 和任意 32 位 banks 为自由输入，验证 b300 在压缩路径上独立于未选半字，并检查原生路径、41 组原生引脚模板和 R00 方程。半字路由依据已核对的 RTL 表达式，未证明 RAM 时序或全核等价。本次不含新综合布线或上板结果。

在正式工作树执行，需已有 build/v7118_socdsp0_rv32c_soc 和 build/v7118_socdsp0_rv32c_readable_soc 的 MuraxJtag.v。后者复建会出现已知的 27 MHz 违例。

```powershell
$env:PATH="$env:LOCALAPPDATA/oss-cad-suite/bin;$env:LOCALAPPDATA/oss-cad-suite/lib;$env:PATH"
python -B -X utf8 script/atto_dc/cut.py
python -B -X utf8 script/atto_dc/tables.py
python -B -X utf8 script/atto_dc/verify.py
```
