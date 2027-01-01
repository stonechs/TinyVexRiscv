# AsicNano V6.1.2 从 Scala RTL 自动提取译码与消费条件

2026-12-31，实验分支 `exp/asic612-auto-ab`，基于 [D6 实验](asic_v6.1.2_rtl_d.md) 的 `f2996e29`。输入是重新运行 SpinalHDL 生成的原版 PC13、RVC 开、state6、IRQ 关的 MuraxJtag.v。没有读取 D6 的网表、真值表、已选节点、布局文件或其他工作树的 RTL。

## 构建

在本工作树根目录使用新的构建目录启动。

```powershell
./script/fpga/extract_decode.ps1 -OutputDirectory build/final
python -B tests/asic/auto_decode_test.py build/final
python -B tests/asic/auto_decode_syn.py build/final
```

第一条命令完成 Scala 生成、A 提取和接回、B 消费条件分析及证明。第二条执行改名、新增消费、故障注入、并行选择互斥和联合无关项复核。第三条可选，只做 Gowin 综合。产物目录必须是新目录，重复试验请换目录名。已有同配置 RTL 可以跳过 Scala 生成，直接运行下列命令。

```powershell
python -B script/fpga/auto_decode.py build/final/raw/MuraxJtag.v build/from_rtl
```

仅在程序退出码为 0 且打印 `A/B complete` 后使用输出。保留现有正式构建入口与 Scala 源码。使用 [项目环境](../environment.md) 记录的 Java 17、sbt 1.6、Python、Yosys 0.71+50、Z3。前两步读取 Yosys 所带的 Gowin 原语定义，用于解释原始 RTL 显式例化的 ALU、LUT、MUX，不调用高云综合器，也不读取 .vg 或 .vo。

| 构建产物 | 用途 |
| --- | --- |
| raw/MuraxJtag.v | 原版 Scala 输出，作为参考 |
| ab/MuraxJtag.v | 含 AsicNanoDecode 的完整中间 RTL，原有 SoC 和外设保持不变 |
| ab/boundary.json | [输出位和直接接收端](asic_v6.1.2_auto_ab/boundary.json) |
| ab/functions.json | [交换后的布尔函数 BDD](asic_v6.1.2_auto_ab/functions.json)，含每路函数签名 |
| ab/consumers.json | [采样边沿、使能、有效值及引脚索引](asic_v6.1.2_auto_ab/consumers.json) |
| ab/consumer.v、check.v、model.smt2 | 可执行的消费者逻辑、联合差分检查器、求解模型 |
| ab/stages.csv | [逐路有效阶段和联合安全掩码](asic_v6.1.2_auto_ab/stages.csv) |
| ab/effects.csv | [输出到终点的可观察影响](asic_v6.1.2_auto_ab/effects.csv) |
| ab/proof.log、verify_functions.log、joint.log | CPU、函数和六阶段联合验证，joint.log 由第二条命令生成 |

## A 从 RTL 提取并接回

Yosys 展开进程并保留寄存器、同步存储器和原语边界，将按位逻辑拆成单比特单元。算法从 iBus 的 32 位响应和 PC[1] 出发，找出所有只依赖这些输入和常量的组合逻辑。凡有接收端跨出该范围或连接 CPU 输出端口，就列为译码输出。随后将这些单元放入单独模块，按原有连接接回 CPU。没有手列译码字段或指定输出数量。

本次自动提取 **72 路输出、252 处直接连接、68 个不同的布尔函数**。其中 3 组天然同值，分别为本次编号 8 / 68、27 / 49 / 50、48 / 55。保留全部端口，未执行共享优化。仿真台观察的 execute_INSTRUCTION 有 6 位只用于观测或译码内部，另由 trace 输出提供，不计入功能输出。现有测试台可以继续读取原始 32 位信号。

functions.json 以低半字在前的 32 位指令窗口为自变量。roots 与 boundary.json 同序。节点 0、1 是常量，其他节点为位号、取 0 时的子节点、取 1 时的子节点。独立 SAT 将每个函数与实际提取的模块比较，覆盖两种 PC[1] 方向，并证明短指令不依赖相邻高半字。对没有满足上述性质的设计，验证会失败。输出序号和标签仅供当前构建内索引，跨构建可按函数签名匹配，同值输出还需核对接收端。

## B 自动提取消费端

从 FF 的 D、时钟极性、使能、同步或异步复位及优先级推导寄存器更新条件。从同步 RAM 的读使能和写掩码提取地址与写数据的生效条件。总线协议约定由端口定义，valid 本身必须观察，载荷在 valid 时观察，写数据还要求 wr。其余外部输出保守保留。每个观察点比较两份使能的差异，或在使能有效时比较数据差异。模型中的两份 CPU 共享当前状态、操作数、总线响应和原始指令，只在译码边界注入差分。consumers.json 的 @ 表示对应的 pins 数组，check.v 将它分别展开为参考和试验两个向量。

自动识别出 19 组寄存器、2 个读端口、1 个写端口和 13 组 CPU 输出，共 **35 组观察点**。求解器逐阶段、逐输出寻找能够改变观察点的输入，共得到 500 条阶段、输出、观察点记录。这与 252 处直接连接的统计范围不同。

| 阶段 | 采样边沿与条件 | 单独翻转可观察 | 可同时放宽 X |
| --- | --- | ---: | ---: |
| ID | 上升沿，rsp 且 state 为 0、2 或 3 | 39 | 33 |
| EX | 上升沿，state 为 4 | 57 | 15 |
| 乘移迭代 | 上升沿，state[5] 为 1 | 61 | 11 |
| MEM | 下降沿，无 rsp 且 state 为 2 | 15 | 57 |
| 重定向 | 下降沿，无 rsp 且 state 为 3 | 29 | 43 |
| 启动 | 下降沿，无 rsp 且 state 为 0 | 0 | 72 |

每个阶段均检查可达的输入组合、零扰动和全部 X 同时任意变化的安全性。有联合冲突时按顺序收回冲突位，标为 retain。六组最终掩码另用 Yosys SAT 检查。单次翻转的 used 表示至少存在一种组合能影响该端点，具体条件保存在可执行模型，不能解释为该阶段每次都使用。这里的 X 是阶段内整路无关项，更细的逐指令掩码和联合逻辑优化留到后续步骤。

- ID 的 39 路中，寄存器堆读地址只占 10 路。当前模型还观察了无条件写入的累加器、调试等寄存器。ID 的内部写入可能随后被覆盖，未作跨周期数据存活性裁剪。这些内部观察点不能直接当作寄存器读地址半周期约束的终点。
- MEM 的 15 路中，14 路影响写回，另 1 路是短指令标志，影响顺序取指。重定向时仍有 14 路影响写回，另有 15 路影响目标 PC。
- 迭代阶段保守允许全部计数和输入字组合。阶段编码、CPU 接口、寄存器方向和板级协议属于明确的设计约定。当前分析固定正常运行、无复位、无调试命令、总线可接收，数据响应和操作数保持符号化。此结果不可直接用于 IRQ、其他 PC 宽度或不同状态编码，也没有证明所有跨周期无关项均已找到。

## 验证

- 最终 CPU 将异步复位按 Yosys async2sync 模型处理后，等价检查 2,811 个检查点全部通过。另做原厂原语的 RTL 复位、取指和回绕仿真。此处不涉及异步复位释放的物理时序。
- 改变 PC、状态、译码字段和原语实例等九组名称并改变行号后，72 路函数签名多重集和 252 处接收端数量不变。在试验副本中引入新的总线写控制，自动变为 73 路、253 处，新路在 EX 可被观察、MEM 不可见。故意翻转一个函数时 SAT 正确报错。
- Icarus 使用原厂 prim_sim.v、-g2012 -DSYNTHESIS -DRVC_TEST。原版和接回版均通过 rvc_iram_tb 和 rvc_wrap_tb，包含 4,096 个半字偏移及 8 KiB 边界。混合程序使用 [混合指令台架](../../tests/asic/auto_decode_mixed_tb.v) 和 tests/asic/isa/rvc.py 的 images.hex，在包含初始化文件的目录执行，39 条退休指令，67 个退休及写回事件完全一致。
- Verilator 用原版 benchmark_ram_tb、ASIC_FIXED_PHASE 和 ASIC_PROFILE，使用 D 轮相同固件与 LUT 直接索引的仿真副本。Zmmul CoreMark -O3 为 700,598 周期、250,881 条退休、9,468 次乘法、1.427352 CoreMark/MHz。Dhrystone 100 次为 73,826 周期、36,213 条退休、0.770937 DMIPS/MHz。与基线一致。四态 Icarus 不能沿用快速 LUT 模型，原版启动时会出现 X。另行试过的旧 iram_trace_tb 随机等待测试在原版即未达到覆盖门槛，未计入通过项。

## Gowin 纯综合

| 设计 | CPU / 整机 LUT | FF | ALU | BSRAM | DSP |
| --- | ---: | ---: | ---: | ---: | ---: |
| 原版 Scala RTL | 476 / 714 | 50 / 174 | 32 / 64 | 2 / 8 | 0 / 0 |
| 自动提取后接回 | 474 / 711 | 50 / 174 | 32 / 64 | 2 / 8 | 0 / 0 |

数据取自 Gowin run syn 的层次报告。新模块自身占 150 LUT，CPU 层其余 324 LUT。模块边界与 D6 的完整译码统计口径不同，不能由 150 推断已优于 170。未做 C 至 F 的优化。少量 LUT 变化来自 RTL 重新表达及综合映射。未做布局布线、Fmax 评估、ASIC GE 或上板。

Gowin 拒绝 Yosys 输出的 ALU_MODE 带宽十进制字面量，已在证明之前恢复为 Scala 的整数写法。新增 8 个无驱动告警均为已无任何负载的内部别名。parallel_case 告警对应的选择条件已用 assertpmux -always 和 SAT 证明不会同时使能。详细复现见[问题记录](../known_failures.md)。
