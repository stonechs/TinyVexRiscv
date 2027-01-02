# AsicNano V6.1.9 自动时序例外实验

2027-01-02 · PC13 · Tang Nano 4K · Gowin Education 1.9.11.03 · Z3

**四种配置均未达到目标频率。** 在同一配置的原始布局上，RVI + IRQ 的原始前 25 条建立路径全部命中新规则。重新执行 STA 后仍然有 55 个建立违例端点。RVC + IRQ 的最大改进来自补齐流水阶段约束，20 MHz 复测仍有 3 个建立违例端点。实验位流不用于上板。

## 实验基准与控制变量

本地分支 `exp/asic619-autosta` 从 `80ed7251db121d84598a161d71674ffee2e311c0` 建立。正式工作树中已有尚未提交的 V6.1.9 20 MHz 调整。本实验只读该工作树的四份板级构建产物，未从旧提交重新生成 RTL。单独检出实验分支时，须另行提供这些 20 MHz 工程目录。

验证问题是，使用程序自动识别功能性时序例外，保持 RTL、PLL、单元位置和布线策略时，能否达到 RVI 27 MHz、RVC 25 MHz。控制组沿用各自原版时序例外，改用相同目标时钟，RVC S36 的 RF 预算由 25 ns 同步改为 20 ns。RVC + IRQ 沿用实验版原始约束，没有预先补齐流水多周期约束。

原始晶振 27 MHz，系统时钟取 PLLVR 的 CLKOUTD，实际输出保持 20 MHz。A～F 全程不改 HDL、RAM 初始化或 PLL。Gowin 的 Tcl 命令 `run sta` 在本机返回 unknown process。仅修改 SDC 重新运行会移动 IRQ 设计，故从每个原始 DB 提取逻辑和 BSRAM 位置写到副本 CST，输入寄存器沿用 IO_LOC，专用 MUX 随 LUT 放置。重新运行 Gowin 后逐项比较 DB 和去注释后的 VO。四组均通过，分别核对 888、939、1,004、1,193 个 DB 记录。四份位流与原始版本均不同。布线可以改变，表中差值包含走线变化，不宜当作原走线下的纯 STA 收益。

## 目标时钟下的整机布线结果

Fmax 取 Gowin HTML 摘要。文本 .tr 的末位与 HTML 偶有 0.001 MHz 差异。表中“首条”是建立路径表第一条的裕量，“时钟网”是高扇出表 sys_clk 的 WORST SLACK。两者分别记录。验收检查建立和保持违例端点，不能仅据 Fmax 或前 25 条路径判定通过。

| 配置 | 目标 MHz | 原规则 MHz | 自动 MHz | 变化 MHz | 建立违例端点 原→新 | 首条 ns | 时钟网 ns | 保持 ns |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| RVI | 27 | 26.953 | 26.051 | −0.902 | 4 → 11 | −0.674 | −1.191 | +0.708 |
| RVI + IRQ | 27 | 22.095 | 22.104 | +0.009 | 55 → 55 | −4.101 | −4.890 | +0.596 |
| RVC S36 | 25 | 23.926 | 23.926 | 0 | 22 → 22 | −0.897 | −0.897 | +0.709 |
| RVC + IRQ | 25 | 10.756 | 19.804 | +9.048 | 177 → 29 | −5.246 | −5.373 | +0.558 |

上述四组保持违例均为 0。另按实际 PLL 输出 20 MHz 复测 RVC + IRQ，原版 10.957 MHz、153 个建立违例端点，自动版 19.959 MHz、3 个建立违例端点、保持违例 0。首条从 state[2] 到 IRAM bank 1 AD[12]，建立 −0.051 ns，时钟网 −0.401 ns，保持 +0.558 ns。

### 主要路径变化

| 配置 | 新报告首条路径简写 |
|---|---|
| RVI | state[0] → pcAdd → im → pick → 共享加法器 → IRAM bank 1 AD[10] |
| RVI + IRQ | state[5] → pcAdd → upperFill/I3 → 共享加法器 → IRQ 地址选择 → IRAM bank 0 AD[12] |
| RVC S36 | state[2] → fetchRamEnable → rs → pick → 共享加法器 → IRAM bank 1 AD[12] |
| RVC + IRQ | state[5] → useA → 共享加法器 → IRQ 地址选择 → lowRow → IRAM bank 1 AD[10] |

RVI + IRQ 原先经 upperFill/I2 的路径可排除，I3 仍保留。未获豁免表示在当前模型下未证明可安全排除，不能据此断言某条完整物理路径已被实际指令激活。RVI 自动组用联合证明取代旧版按 JALR 专门推导的豁免，约束范围不同。RVC + IRQ 使用原实验版解码逻辑，与无 IRQ 的 S36 结构也有差异，不能将两者之差全部归给 IRQ。

## A～F 的实现与证明边界

1. **A** 从布线 VO 解析 PC13、六位状态、寄存器堆、指令 RAM、IRQ 及两个时钟边沿，兼容扁平和分层实例。PC 数据位为 11 或 12，IRAM 共 44 个地址观测位。
2. **B** 反向遍历取指地址输入。双轨模型允许被选中的 LUT 或 MUX 输入独立晚到，检查所有使能的 PC D 和 IRAM AD。使能逻辑本身不作豁免。候选按拓扑顺序搜索，精简后再对全部已选引脚作联合检查。
3. **C** 对六位状态证明复位初值及归纳闭包。覆盖空闲 0、MEM 2/3、EX 4 和 32～63 的所有乘移计数。该集合是可达状态的保守上界。对中断进入、返回、RF 发射、PC 接受和 EX 停取逐项检查，RVC + IRQ 对半字交换的两种对齐均验证 MRET。状态与发射检查不依赖固件样本。
4. **D** 从 IRAM DO 及 RVC 的 PC[1] 分析至 RF 地址与读使能、发射状态及 IRQ 寄存器。在 ID 不能影响有效采样的 EX 分支保留下一拍的时序检查，使用成对的 setup 2 / hold 1。无 IRQ 时原有 EX 约束已经覆盖状态位，不重复发空规则。保留原项目对 EX 写回、外设及 RF 到 PC 的架构多周期约束，这些仍依赖现有流水协议，单独的 SAT 证明不涵盖其全部正确性。
5. **E** 仅对证明的地址通路发出限定起点、中间引脚和终点的 setup 假路径。移除旧的整组下一次取指 setup 豁免和 34.5 ns 固定延迟。检查 Gowin 报告中的活动约束、RTL 映射、PLL 输出时钟及布局一致性。不能证明的引脚保留，模型异常、求解失败或位置漂移使构建失败。
6. **F** 通过 [build.ps1](../../script/fpga/build.ps1) 的独立分析入口调用 [自动证明](../../script/fpga/auto_proof.py)和[固定布局重建](../../script/fpga/auto_sta.py)。[回归](../../tests/asic/auto_sta_test.py)重新读取最终网表生成规则，重放证明，检查实例改名、过宽豁免及 RF 使能损坏反例。正常发布构建的默认约束保持原样。

| 配置 | PC 选中引脚 / 候选 | ID 选中引脚 / 候选 | 同目标原规则前 25 条命中 PC 规则 |
|---|---:|---:|---:|
| RVI | 67 / 692 | 7 / 80 | 18 |
| RVI + IRQ | 64 / 748 | 6 / 125 | 25 |
| RVC S36 | 77 / 1,122 | 5 / 395 | 0 |
| RVC + IRQ | 100 / 1,495 | 95 / 830 | 0 |

选中数是物理引脚数，不等同于被排除的完整路径数。PC 与 ID 的证明分别覆盖不同的终点及采样边沿。这里没有进行任意 RTL 的全芯片时序例外完备性证明。

## 资源及验证范围

每格为 CPU / 整机。按原项目口径，FF 使用逻辑 FF，IRQ 两组另有 1 个输入 I/O FF。CPU CLS 计入与外围共享的 CLS，整机取 Gowin 报告。

| 配置 | LUT | FF | ALU | CLS | BSRAM | DSP |
|---|---:|---:|---:|---:|---:|---:|
| RVI | 303 / 516 | 49 / 177 | 32 / 67 | 186 / 328 | 2 / 8 | 0 / 0 |
| RVI + IRQ | 324 / 551 | 64 / 191 | 32 / 67 | 221 / 371 | 2 / 8 | 0 / 0 |
| RVC S36 | 400 / 630 | 50 / 178 | 32 / 67 | 257 / 401 | 2 / 8 | 0 / 0 |
| RVC + IRQ | 550 / 802 | 66 / 193 | 32 / 67 | 362 / 501 | 2 / 8 | 0 / 0 |

本轮仅执行 FPGA 综合、布线、STA 和形式化回归，未重新仿真、跑分、评估 ASIC 或上板。

## 复现

在实验工作树根目录使用 PowerShell 7，目标目录须为新目录。每个输入目录须保留板级项目、RTL、初始化文件、CST、SDC 和完整的原始 PNR 输出。

```powershell
$source = '../../asic_worktree/build'
$names = 'asic_v619_soc','asic_v619_irq_soc','asic_v619_rvc_f2_soc','asic_v619_rvc_d_irq_soc'
foreach ($name in $names) {
  ./script/fpga/build.ps1 -AutoStaSource "$source/$name" -AutoStaOutput "build/control/$name" -AutoStaBaseline
  ./script/fpga/build.ps1 -AutoStaSource "$source/$name" -AutoStaOutput "build/automatic/$name"
}
./script/fpga/build.ps1 -AutoStaSource "$source/asic_v619_rvc_d_irq_soc" -AutoStaOutput build/board20/asic_v619_rvc_d_irq_soc -AutoStaBoardClock
$targets = (Get-ChildItem build/automatic -Directory).FullName
python -B tests/asic/auto_sta_test.py $source @targets
python -B tests/asic/rvc_sat_sta_test.py "$source/asic_v619_rvc_f2_soc"
```

本地控制组输出位于 `build/ref` 和 `build/ref_irq`，自动组位于 `build/all`，20 MHz 复测见 `build/confirm20`。每次探测在输出目录保存 `summary.json`、SDC 和 Gowin 报告。自动组另保存 `proof/phase.smt2`、`pc.smt2`、`decode.smt2` 及两份引脚清单。重放阶段证明时前面的 sat 表示非空见证，最后一项须为 unsat。构建成功表示完成测量，频率未通过时会告警，应以报告违例数验收。
