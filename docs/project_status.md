# 项目状态

## 2027-01-02 V6.1.9 无中断 RVC 交付件

[本地交付目录](../dist/V6.1.9/)保留 Gowin 工程和 Verilog 两个 ZIP，另提供 S36 独立译码器和 SHA-256。两个包的 `RV32C/` 都附带 Scala 原版、BDD-STA 化简版、RF 初值和消费端 SAT 记录。Gowin 仍只读取 F2.v 和 gw_jtag.v。压缩指令证明覆盖 28,460 个正常编码，保留 C.NOP，排除 362 个 HINT、0x0000 和 C.EBREAK。独立译码器的 33 位输入为两个半字与半字选择，55 位输出见 boundary.json。

在本机已有的 V6.1.9、20 MHz 工作树执行 `./script/fpga/build.ps1 -CompressedEnable -SkipArea`、`python -B script/fpga/package_rvc.py --release` 和 `python -B tests/asic/rvc_d6_test.py`。该配置与 25 MHz 自动时序分析分开。发布检查使用本地 SAED32 库的默认与 E_post 配置，库文件不随包分发。解包重建的整机 Fmax 为 21.639 MHz（HTML），建立和保持违例均为 0，去除生成时间注释后的位流与原构建一致。两份分层 RTL 均通过 Icarus 仿真，独立译码器编译通过。本轮未上板。

[GitHub Release](https://github.com/stonechs/TinyVexRiscv/releases/tag/asic-v6.1.9) 使用上述无中断 S36 构建。发布检查对同一份 BDD-STA 输入运行 SAED32 RVT SS 两种配置。RF 单列时，默认配置的 CPU / 整机为 1,722 / 3,214 GE，E_post 为 1,679 / 3,152 GE。RF 展开时分别为 11,454 / 12,947 GE 和 11,352 / 12,825 GE。两组均排除 6 个 SP、GW_JTAG 和 PLLVR。RF 单列时的布线前估算为默认 41.01 / 41.16 MHz、E_post 41.12 / 41.27 MHz。两组均有部分负载超出查表范围，不能用于时序签核。

## 2027-01-02 V6.1.9 RVC + IRQ 25 MHz 实验

`exp/asic619-rvcirq25` 在复制的工程内直接判断两个半字上的 MRET，复用 RVI 自动 SAT 并调整取指布局。完整重建通过 25 MHz 检查，Fmax 19.804 → 25.014 MHz，建立 / 保持裕量 +0.012 / +0.563 ns。CPU / 整机从 550 / 802 降至 502 / 748 LUT，从 362 / 501 降至 327 / 469 CLS。中断仿真和时序回归通过。PLL 保持 20 MHz，未上板。详见[实验报告与复现步骤](asic_reports/asic_v6.1.9_rvc_irq25.md)。

## 2027-01-02 V6.1.9 RVC S36 25 MHz 布局实验

`exp/asic619-rvc25` 复用 RVI 自动 SAT 时序分析。调整 8 块 RAM 的位置并使用 route 1，其他逻辑位置保持不变。25 MHz 下整机报告 Fmax 从 23.926 提至 25.104 MHz，最差裕量 +0.083 ns，建立和保持零违例。CPU / 整机维持 257 / 401 CLS。仅无中断 RVC 通过，PLL 仍为 20 MHz，未上板。详见[实验报告与复现步骤](asic_reports/asic_v6.1.9_rvc25.md)。

## 2027-01-02 V6.1.9 RVI + IRQ 取指布局实验

`exp/asic619-irq27` 固定 PC 控制、地址选择和存储块位置，保持原 RTL 和自动时序例外。27 MHz 下建立违例端点从 55 降至 3，仍差 0.348 ns。`-AutoStaIrqMHz 26.3` 完整重建后零违例，最差裕量 +0.010 ns。CPU 含共享 CLS 从 221 变为 234，整机维持 371。PLL 仍为 20 MHz，未上板。见[实验记录](asic_reports/asic_v6.1.9_irq27.md)。

## 2027-01-02 V6.1.9 RVI 27 MHz 布局实验

`exp/asic619-rvi27` 只调整六块 BSRAM 的物理位置。RTL、SDC 和逻辑布局不变。整机 Fmax 从 26.051 提升到 27.491 MHz，27 MHz 下建立和保持均零违例，sys_clk 最差裕量 +0.090 ns。CPU / 整机仍为 186 / 328 CLS。自动证明和两项 RTL 跑分回归通过。PLL 仍为 20 MHz，未上板。详见[实验结果与构建命令](asic_reports/asic_v6.1.9_rvi27.md)。

## 2027-01-02 V6.1.9 固定布局自动时序例外实验

在 `exp/asic619-autosta` 上使用四份现有的 20 MHz 板级构建，加入自动阶段证明、引脚搜索、SDC 生成和位置核对。RVI / RVI + IRQ 在 27 MHz 目标下分别报告 26.051 / 22.104 MHz，RVC / RVC + IRQ 在 25 MHz 目标下分别报告 23.926 / 19.804 MHz。四组均有建立违例，保持违例为 0。RVC + IRQ 按 20 MHz 复测仍有 3 个建立违例端点。详见[复现命令、例外范围及布线结果](asic_reports/asic_v6.1.9_autosta.md)。实验仅供分析，未改正式构建的默认时钟或 RTL。

<a id="clock20"></a>
## 2027-01-02 AsicNano V6.1.9 FPGA 系统时钟 20 MHz

[板级 PLLVR](../src/board/tangnano4k/rtl/top.v) 保留 27 MHz 晶振输入。鉴相频率 27 / 9 = 3 MHz，主输出 3 × 40 = 120 MHz，VCO 频率 120 × 8 = 960 MHz。系统从专用 CLKOUTD 取 120 / 6 = 20 MHz，周期 50 ns。参考[器件手册表 3-20](https://cdn.gowinsemi.com.cn/DS861E.pdf#page=65)和[时钟指南第 5.2 节](https://cdn.gowinsemi.com.cn/UG286.pdf#page=56)。Scala 和 CoreMark 的时钟参数同步更新。旧版下载件保持原样。

Gowin Education 1.9.11.03，Tang Nano 4K，PC13。资源为 CPU / 整机，Fmax 取整机布线后 HTML 摘要，验收以 20 MHz 的建立与保持检查为准。

| 配置 | LUT | FF | ALU | CLS | BSRAM | DSP | Fmax MHz | 建立 / 保持裕量 ns |
|---|---|---|---|---|---|---|---:|---|
| RVI | 303 / 516 | 49 / 177 | 32 / 67 | 186 / 328 | 2 / 8 | 0 / 0 | 26.084 | +5.832 / +0.708 |
| RVC S36 | 400 / 630 | 50 / 178 | 32 / 67 | 257 / 401 | 2 / 8 | 0 / 0 | 21.639 | +1.895 / +0.709 |
| RVI 中断版 | 324 / 551 | 64 / 191 | 32 / 67 | 221 / 371 | 2 / 8 | 0 / 0 | 22.144 | +2.421 / +0.596 |

运行 `./script/fpga/build.ps1 -SkipArea`，分别不加开关、加 `-CompressedEnable`、加 `-InterruptEnable`。正式输出为 `build/asic_v619_soc`、`build/asic_v619_rvc_f2_soc`、`build/asic_v619_irq_soc`。中间参考布局沿用原有约束。三个最终网表均核对 PLL、时钟端点和时序，建立及保持违例均为 0。S36 保留原有反馈路径 SAT 证明和单独的下一次取指建立豁免。RF 读地址按 25 ns 半周期验收，裕量 +5.002 ns。V6.1.8 采用 20 ns 诊断预算，裕量变化来自预算调整。

- 使用 Verilator 和 Gowin 原厂 PLLVR 模型仿真，输入周期 37.038 ns，锁定后输出周期 50.004 ns，高低电平各 25.002 ns。未上板。RVC 工程包解压后重新构建，去除时间戳后布线网表一致，时序检查通过。
- 无中断 RVI、RVC 的 Zmmul CoreMark `-O3` 单次短测均为 700,598 周期，1.427352 分/MHz，按 20 MHz 折算 28.55 分。Dhrystone 100 次均为 73,826 周期，0.770937 DMIPS/MHz，折算 15.42 DMIPS。RVC 五项定向测试、RVI 中断固件 1,024 次进入和返回、Yosys RVI 综合及 JTAG 三组仿真通过。
- 同时启用 `-CompressedEnable -InterruptEnable` 的实验版仅供功能测试。现有流程未审计 RVC 的 MRET 时序，按 20 MHz 普通约束检查有 153 个建立违例，最差 −20.633 ns，请勿将该位流用于上板。未新增时序豁免。本轮未复测 ASIC 和 nextpnr 布线。

## 2027-01-02 AsicNano V6.1.8 独立 S36

已合入 `4322ff56`，构建入口位于 [script/fpga/qcore](../script/fpga/qcore)。同一独立接口下，Gowin CPU 由 528 降到 424 LUT，50 FF、32 ALU 不变。六项 SAT 和两项短测通过。[验证报告](asic_reports/asic_v6.1.8_qcore.md)列出 B、C、D 各步结果。中英文 README、处理器对比及两张宣传图已区分独立核与 SoC 内 CPU。ASIC 横向比较仍用通用映射。

## 2027-01-02 AsicNano V6.1.8 英文宣传图

[压缩指令与实板数据](AsicNano_v6.1.8_reddit.png)和[四款 CPU 的七组配置对比](AsicNano_v6.1.8_reddit_comparison.png)均为 2000 × 1600 PNG，附同名 SVG。前者引用 [S36 整机实现](asic_reports/asic_v6.1.8.md)、[实板验证](asic_reports/asic_v6.1.8_board.md)和 [Nangate45 B 方案](asic_nangate45.md)。后者采用[独立 CPU 通用映射](AsicNano_cpu_comparison.md)。按原报告核对图中数据，未重新综合或跑分。

## 2027-01-01 AsicNano V6.1.8 的 Nangate45 压缩指令评估采用原 B

仅对 Nangate45 的 `c2-bdd-sta` 启用四处 `opt -full`。保留 BDD 前端、全加器绑定、ABC 配方和自动驱动修复，无需 Espresso。以 S36 默认入口复测，RF 单列时 CPU / 整机为 1846 / 3488 GE，展开时为 15507 / 17148 GE。SAT 和四组 ABC 等价检查通过。中间 Verilog 与之前的仿真输入一致，沿用已有跑分。整机仍有 9 项复位移除违例和 5 个未约束端点。见[面积、布线前时序和复现命令](asic_nangate45.md)。未改 RTL、FPGA 或发布件。

## 2027-01-01 AsicNano 33 输入与 72 位译码边界无关项复核

[真值表、输入投影及联合 SAT 复核](asic_reports/asic_v6.1.8_window.md)覆盖两个半字方向。atto 的 439 个正常压缩及原生子组可复用完整 86 位输出对应的行内输入规则，仅按 54 位控制线省略输入时有 195 个冲突子组。以 AsicNano 自身的消费端复核后，完整受保护域的 72 位物理输入保留数之和从 1,587 降至 1,547。附 902 行符号真值表、反例及查询工具。本次仅更新分析资料，正式映射入口不变。

## 2027-01-01 S36 压缩展开在映射前完成 BDD 化简

V6.1.8 的 ASIC 自动选源更新为 `c2-bdd-sta`，保留 `c2-dc` 和 `c2-ge` 对照。本轮仅验收 Nangate45。单列 RF 的 CPU / 整机为 1892 / 3544 GE，展开为 15556 / 17208 GE。实测中间 RTL 仿真周期不变。整机仍有 9 项复位移除违例和 5 个未约束端点。见[方法、对照与复现命令](asic_nangate45.md)。未改版本、板级逻辑或发布件。

## 2027-01-01 ASIC 映射移除 `-full`

公共脚本四处改用 `opt`。V6.1.8 的 `c2-dc` 和实验 C 均复测三库，单列 RF 的 CPU 和整机 GE 均增加。Nangate45 的 `c2-dc` 为 2028 / 3680 GE。V6.1.8 RVI 配合同版板级外壳的 SKY130 综合通过。见[面积、时序与 ABC 输入核查](asic_nangate45.md)。下方旧记录对应修改前的脚本。

## 2027-01-01 压缩版 ASIC 综合启用逐位无关项

基于 V6.1.8，S36 默认使用 `c2-dc`，`--source c2-ge` 可重建原评估。补回 C2 的低立即数依赖后，对 28,460 个正常压缩编码启用 91,534 个逐位无关项。三库转换输入相同，消费端 SAT、全加器验证和 ABC 等价检查通过。Nangate45 自动修复后 CPU / 整机单列 RF 为 1854 / 3495 GE，展开为 15553 / 17195 GE。CoreMark `-O3` 700,598 周期，Dhrystone 100 次 73,826 周期。见[三库对照和时序限制](asic_nangate45.md)。FPGA、现有发布件和版本号不变，本次未上板。

## 2027-01-01 FPGA 和 ASIC 构建目录拆分

V6.1.8 保持 RTL 和版本号。板级构建入口为 [script/fpga/build.ps1](../script/fpga/build.ps1)，旧入口保留转发。独立 ASIC 评估见 [script/asic/evaluate.ps1](../script/asic/evaluate.ps1)。两套开放库及许可见 [third_party/asic](../third_party/asic/README.md)，SAED32 仅本地使用。

在 `build/split_check` 从 Scala 重新生成 C2 并完成 F2/S36 证明和 Gowin 布线，CPU / 整机 400 / 630 LUT、50 / 178 FF、32 / 67 ALU、0 / 0 DSP、2 / 8 RAM、257 / 401 CLS，23.757 MHz。以同配置 V6.1.8 的现有板级构建复测三套工艺库。单列 RF 时 CPU / 整机 Nangate45 为 1854 / 3496 GE，SAED32 为 1644 / 3113 GE，SKY130 为 1882 / 3519 GE。RF 展开后分别为 15524 / 17165、11430 / 12900、15824 / 17460 GE。Nangate45 单列 RF 的同步建立边界仍为 108.920 / 110.066 MHz，整机复位移除违例与未约束端点仍见[原报告](asic_reports/asic_v6.1.8_ng45.md)。本轮未上板或重跑跑分。

## 2027-01-01 Nangate45 默认自动修复

AsicNano V6.1.8 的分层 RTL 和 C2 评估默认执行映射后修复，同时支持 RF 单列及展开。RF 单列时 CPU / 整机为 1854 / 3496 GE，默认 SRAM 预算下 OpenSTA 同步建立边界为 108.92 / 110.07 MHz。已对照未修复基线并评估 SRAM 读通路。未更改 RTL、位流或固件。整机异步复位及未约束端点仍需单独收敛。[选项](asic_nangate45.md)和[验证报告](asic_reports/asic_v6.1.8_ng45.md)。

## 2027-01-01 SAED32 面积与时序评估

以 AsicNano V6.1.8 `b71bfab3` 为基准，日常只跑默认配置，指定或发布时同跑 E_post。默认重新映射，E_post 复用 `93a2c4eb` 实验网表重新估算时序。CPU / 整机单列 RF 从 1644 / 3113 降到 1593 / 3047 GE，最紧半周期路径延迟均增加。另验证 V6.0.40 普通及 IRQ 构建。详见[流程、覆盖与估算限制](asic_reports/asic_v6.1.8_timing.md)。未更改 RTL、FPGA 布局与交付包，未发布。

## 2027-01-01 AsicNano V6.1.8

从 `bc04ab47` 合入 S36，PC13 无中断压缩版 CPU / 整机 400 / 630 LUT、257 / 401 CLS。23.75 MHz 建立和保持违例均为零，RF 裕量仅 +0.002 ns。布线前后 SAT、Load 符号扩展反例、仿真、237 份固件、跑分和交付包重建通过，保留两项既有豁免。三库 Yosys C2-GE 复测与 V6.1.7 相同。未上板。见[验证报告](asic_reports/asic_v6.1.8.md)与[本地交付](../dist/V6.1.8/)。


## 2027-01-01 V6.1.7 配对 SAT 与 400 LUT

基于 `exp/asic617-phase` 的 `00cedc20`，P、R、S35、S36 均达到 CPU / 整机 400 / 630 LUT。S36 为 257 / 401 CLS，RF 最深 8 级，20 ns 裕量 +0.207 ns，整机摘要 16.302 MHz。四组布线后功能、237 份固件签名和 -O3 跑分与基线一致。扩展译码 159 LUT，仍差 4 个，CPU CLS 仍差 7 个。未优化布局，未上板或合入正式版本。见[分步测量与复现记录](asic_reports/asic_v6.1.7_exact.md)。


## 2027-01-01 V6.1.7 指令分类与跨译码边界共享

在 `exp/asic617-phase` 上从 `6c718429` 继续。J1 的 CPU / 整机为 406 / 636 LUT、258 / 405 CLS，RF 8 级，20 ns 裕量 +1.206 ns。L 为 401 / 631 LUT、264 / 407 CLS。H、J1、L、L1 的 237 份固件签名和跑分与基线一致，保留两项历史豁免。本轮未改物理参数，未合入正式版。见[对照和复现记录](asic_reports/asic_v6.1.7_cross.md)。

## 2027-01-01 V6.1.7 阶段无关项与 6 / 7 / 8 位状态实验

从 `1484b1d3` 在 `exp/asic617-phase` 独立测量 A～F。C、D 的扩展译码为 163 LUT，CPU / 整机 410 / 640 LUT、259 / 401 CLS，RF 8 级，20 ns 约束差 0.096 ns。功能回归与跑分通过。E、F 物理拆分未改善面积，保留正式设计。见[独立测量与复现命令](asic_reports/asic_v6.1.7_phase.md)。

## 2027-01-01 AsicNano V6.1.7

正式分支合入 E 方案（1071cd49）。PC13 无中断压缩构建采用 F2-E，译码 143 LUT，RF 最长 8 级，CPU / 整机 414 / 644 LUT、263 / 410 CLS。23.75 MHz 建立和保持违例均为零，RF 裕量 +0.027 ns。SAT、仿真、跑分和交付包重建通过，237 份固件结果与历史回归一致，保留两项豁免。相对原 F2，证明排除 364 个编码，其中 65 个存在观察差异。未上板。见[验证报告](asic_reports/asic_v6.1.7.md)和[本地交付](../dist/V6.1.7/)。

## 2027-01-01 AsicNano V6.1.6 F2 联合投影 C、D、E

在 `exp/asic616-f2dc` 上从 `fe46fee8` 继续实验。C、D 各 149 个译码 LUT，E 为 143 个，RF 最深 8 级。E 的 CPU / 整机为 414 / 644 LUT、263 / 410 CLS。相同 16 MHz 约束下布线、SAT 和功能跑分通过。原编码范围复查与 A+B 一致，65 个放宽编码存在观察差异。未调整布局策略，未合入正式版。见[独立测量及验证边界](asic_reports/asic_v6.1.6_f2_cde.md)。

## 2027-01-01 AsicNano V6.1.6 F2 译码实验

实验分支 `exp/asic616-f2dc` 从 `034c7647` 重建 F2。原范围重搜 157 LUT，放宽 364 个编码后 A 为 150 LUT，最小输入投影 B 仍为 150 LUT。四组布线后仿真和跑分通过。原范围逐项复查发现 A 与 B 均对 0x0000、C.EBREAK 有差异，B 另有 63 个 HINT 观察点差异。保留实验，未调整布局或合入正式版。见[独立对照与验证范围](asic_reports/asic_v6.1.6_f2dc.md)。

## 2027-01-01 AsicNano V6.1.6

正式分支合入 `f418810d` 和 `4cbf62b4`。PC13 无中断 F2 构建自动证明 18 个经过引脚并生成约束，CPU / 整机保持 268 / 414 CLS。沿用下一次取指的独立建立豁免后，23.75 MHz 建立和保持违例均为零，25 MHz 未通过。RTL、布线后仿真、SAT 回归、跑分和交付包重建通过。未上板。见[正式验证和约束边界](asic_reports/asic_v6.1.6.md)及[交付包](../dist/V6.1.6/)。

## 2027-01-01 AsicNano V6.1.5 压缩指令回归

基于硬件标签 `asic-v6.1.5`（`a1b8a3f2`）重编并对比 237 份固件。C2 与 F2 的状态、用例号、周期全部一致，各通过 235 份，保留 ma_data 和 fence_i 两项原始失败。新增 Zca 专项覆盖低、高半字各 3127 个用例。C2 的 27 项有界证明通过。未上板，未变更硬件或版本标签。见[范围、豁免与复现](asic_reports/asic_v6.1.5_isa.md)。

## 2027-01-01 AsicNano V6.1.5

合入至 `1617e13d`。PC13 无中断压缩版用 Gowin F2，译码 158 LUT，CPU / 整机 268 / 414 CLS，整机 Fmax 20.136 MHz，板载 27 MHz 未满足。ASIC 采用分层 C2 与全加器、SAT 映射，SAED32 单列 RF 为 1644 / 3113 GE。三库复测、SAT、仿真、跑分和工程包重建通过，未上板。见[验证报告](asic_reports/asic_v6.1.5.md)和[交付包](../dist/V6.1.5/)。

## 2027-01-01 AsicNano V6.1.4 ASIC 面积 A～F

`exp/asic614-ge` 从 `247b60df` 运行[无关项和标准单元映射实验](asic_reports/asic_v6.1.4_ge.md)。SAED32 寄存器堆单列时，CPU / 整机从 C2 的 1868 / 3399、F2 的 1931 / 3497 降至 F 的 1680 / 3211 GE。相同后端下，冻结 F2 输出的多级对照为 1731 / 3262，C2 为 1644 / 3113 GE。三库、两种 RF 口径见[实测表](asic_reports/asic_v6.1.4_ge.csv)。已做译码和全加器 SAT、组合映射等价及中间 Verilog 仿真，跑分周期不变。未验证物理时序或实板，未合入。

## 2026-12-31 AsicNano V6.1.4 无关项 A～F

`exp/asic614-dc8` 从 `a41d9d1f` 开展[分步实验](asic_reports/asic_v6.1.4_dc8.md)。A 保留全编码检查，167 LUT。B 起限定 PC13、RVC 开、IRQ 关的支持编码，未支持的 DIV 存在行为差异。F2 译码 158 LUT、读地址 8 级、CPU / 整机 429 / 659 LUT、268 / 414 CLS，RF25 裕量 +0.094 ns，整机 Fmax 20.136 MHz。七份独立布线通过 SAT、功能和跑分，三库 GE 见[实测表](asic_reports/asic_v6.1.4_dc8.csv)。未做物理调优、未上板或合入。

## 2026-12-31 AsicNano V6.1.4 读地址限制为 8 级

`exp/asic614-joint8` 从 `2ea8692c` 开展 [keep 与 D6 联合实验](asic_reports/asic_v6.1.4_joint8.md)。27 份新布线通过功能仿真和 SAT。单独折叠高半字时 RF25 超时 1.397 ns。推荐 c20，译码 170 → 169 LUT，读地址 9 → 8 级，CPU / 整机 440 / 670 LUT、277 / 422 CLS，RF25 裕量 +1.290 ns，整机 Fmax 18.684 MHz。跑分周期不变，三库 GE 见[实测表](asic_reports/asic_v6.1.4_joint8.csv)。未调物理布局、未上板、未合入正式分支。

## 2026-12-31 AsicNano V6.1.4 选择性 keep

`exp/asic614-keep` 从 `7f3f7077` 开展[选择性 keep 实验](asic_reports/asic_v6.1.4_keep.md)。A～D 和 E 的 49 个候选逐组综合、布线和仿真。只加属性最低 181 LUT，E43 保护 102 个节点，CPU / 整机 454 / 686 LUT、281 / 430 CLS。另接 D6 后 A 为 174 LUT，E10 为 172 LUT 但读地址超时 1.198 ns。三套库共 24 次标准单元映射与布尔版 GE 一致。保留正式 D6 的 170 LUT，未做物理调优或上板。详见[实测表](asic_reports/asic_v6.1.4_keep.csv)。

## 2026-12-31 AsicNano V6.1.4 字段 LUT 布尔表达式还原

`exp/asic614-c4bool` 基于 `bf3d9449`。将 D2 保留的 116 个 C4 原语逐节点改为普通布尔表达式。完整译码 218 LUT，CPU / 整机 482 / 720 LUT、308 / 449 CLS，整机 16.403 MHz。六组独立布线和固件仿真、18 次标准单元映射、SAT 与局部真值表遍历见[实验报告](asic_reports/asic_v6.1.4_c4_boolean.md)。保留正式 D6，未做物理调优或上板。

## 2026-12-31 AsicNano V6.1.4 通用 F/G 接入 D3～D6

实验分支 `exp/asic614-lut`，基于 `09c49e28`。[分步报告](asic_reports/asic_v6.1.4_bdd_lut.md)与[实测 CSV](asic_reports/asic_v6.1.4_bdd_lut.csv)覆盖 17 组常规布线。F、G 由 211 个完整译码 LUT 降至 188、183，仍高于同源重建的正式 D6 的 170。G 最终 CPU / 整机 454 / 692 LUT、296 / 432 CLS，整机 Fmax 16.080 MHz。保留正式 D6。未做物理调优、ASIC 评估或上板。

## 2026-12-31 AsicNano V6.1.4 多级 BDD + SAT 实验

实验分支 `exp/asic614-bdd` 基于 `cdf74390`，硬件对照为 `8e2236f1`。[逐步实验报告](asic_reports/asic_v6.1.4_bdd.md)记录以 BDD 计算节点关心集、SAT 合成局部替代的 A～H 流程。G 的 CPU / 整机为 476 / 720 LUT、309 / 450 CLS，译码 211 LUT，Fmax 16.102 MHz。对照 C2 的 233 LUT 与 D6 的 170 LUT。已完成 9 组布线、三库共 27 组面积评估、编辑回放和等价验证。当前保留 D6 默认构建，未合入正式分支。

## 2026-12-31 AsicNano V6.1.4 通用译码实验

本地实验分支 `exp/asic614-unified` 基于 `8e2236f1`。[A～H 流程及逐步测量](asic_reports/asic_v6.1.4_unified.md)覆盖 10 组 Gowin 布线和三库 GE。A、G、G+、D6 译码分别为 233、337、222、170 LUT。38 项功能仿真通过，四组布线网表跑分相同。独立 ASIC 入口复现 A、G、G+ 的九份报告。建议保留现有 D6，未变更默认构建。所有版本的全局 Fmax 均未达到 25 MHz。

## 2026-12-31 AsicNano V6.1.4

基于 `4972e565`，适配 [@tansiret 的 PR #1](https://github.com/stonechs/TinyVexRiscv/pull/1)。`-OssCad` 生成 PC13 无中断默认版或压缩版 FPGA 网表，复位语义与 Gowin 一致。六组 JTAG 仿真、原有两种 Gowin 构建、RVC 回归、两项跑分和交付包重建通过。实验性 `-OssRoute` 仍有 27 MHz 时序违例，已确认失败时拒绝输出正式位流。未上板。见[验证报告](asic_reports/asic_v6.1.4.md)和[交付包](../dist/V6.1.4/)。

## 2026-12-31 AsicNano V6.1.3 D6 网表面积评估

D6 压缩构建改用最终 `D6.v` 做 ASIC 评估。可通过 `--source rtl` 重现 C2 对照。[三种工艺回归](asic_reports/asic_v6.1.3_d6_area.md)与适配后两项固件仿真通过。单列寄存器堆时，D6 的 CPU / 整机在 Nangate45 为 2074 / 3732 GE，SAED32/28 RVT 为 1943 / 3509 GE，SkyWater 130 HD 为 2098 / 3691 GE。未更改 FPGA 交付件。

## 2026-12-31 AsicNano V6.1.3 压缩构建默认采用 D6

2026-12-31，基于 `df466fc1` 发布本地 [V6.1.3](asic_reports/asic_v6.1.3.md)。`-CompressedEnable` 在 PC13 无中断时默认走 D6，`-RvcLegacyE` 保留旧版。实测完整译码 170 LUT，CPU / 整机 441 / 671 LUT、275 / 425 CLS。16 MHz 验收通过，整机 Fmax 18.420 MHz，未满足板载 27 MHz。默认及 E 版仿真、两项跑分、中间 Verilog 校验和独立重建通过。交付包位于 `dist/V6.1.3`。

## 2026-12-31 AsicNano D3 至 D6 自动联合化简

2026-12-31，`exp/asic612-auto-d` 基于 `9c6a45cb`。[D3 至 D6 自动联合化简](asic_reports/asic_v6.1.2_auto_d.md) 在 Scala C2 和自动 D2 之后按布尔函数提取交换边界。D3、D4、D5、D6 实测 180、176、175、170 个译码 LUT。最终 CPU / 整机为 441 / 671 LUT、275 / 425 CLS，读地址等效 25.610 MHz，整机 18.420 MHz。固定普通布线，保留 57 个逻辑输出和 276 处连接。实验未调整物理布局。2026-12-31，本地 `AsicNano` 从 `ffa5bd8a` 快进至 `5f3bc362`，合入可选 RVC 及自动化流程，版本文件为 6.1.2。170 LUT 对应 D6 专用流程，默认构建不启用该流程。D6 已通过消费端等价检查、布线网表仿真及两项跑分，整机未达到 25 MHz。

## 2026-12-31 AsicNano C2 乘法译码迁入 Scala

2026-12-31，`exp/asic612-scala-c2` 基于 `87eb6f5e`。[C2 乘法译码迁入 Scala](asic_reports/asic_v6.1.2_scala_c2.md)。独立 `-RvcStep m` 和自动化构建使用相同的展开指令译码。真值表仅负责三个字段，禁止修改乘法控制。默认压缩基线 RTL 与迁移前逐字节一致。无表 C2、C4、D1、D2 分别为 233、182、181、181 个译码 LUT。形式化、四组 RTL 和网表功能仿真、两项跑分通过。RF25 对照按 16 MHz 验收，独立入口的板级 27 MHz 未通过。

## 2026-12-31 AsicNano 自动译码 C 阶段

2026-12-31，`exp/asic612-auto-c` 基于 `919e24c0`。[自动译码 C 阶段](asic_reports/asic_v6.1.2_auto_c.md) 从原始 RTL 生成 C4、D1、D2 中间 RTL。完整译码由无表 206 降至 181 LUT，CPU / 整机为 452 / 682 LUT、286 / 432 CLS，读地址等效 25.102 MHz，整机 17.637 MHz。六组常规布线、消费端等价、独立联合掩码复核、RTL 与网表仿真、CoreMark -O3 和 Dhrystone100 通过。未做物理布局优化，未合入正式分支。

## 2026-12-31 AsicNano 自动提取译码 A、B

2026-12-31，`exp/asic612-auto-ab` 基于 `f2996e29`。[Scala RTL 译码自动提取 A、B](asic_reports/asic_v6.1.2_auto_ab.md) 可用 `./script/fpga/extract_decode.ps1` 构建。自动提取 72 路输出、68 个不同函数、252 处直接连接、35 组消费端及六阶段有效条件。等价、联合掩码、改名与新增消费端测试、混合 RVC 回归、两项跑分及 Gowin 纯综合通过。CPU / 整机综合为 474 / 711 LUT。未执行布局布线或合入正式分支。

## 2026-12-31 AsicNano V6.1.2 译码 D1 至 D6

2026-12-31，`exp/asic612-rtl-d` 基于 `6886f91f`。[译码 D1 至 D6](asic_reports/asic_v6.1.2_rtl_d.md) 在 37 个 RTL 字段和 57 路网表输出上提取联合无关项。d6rf5 完整译码 170 LUT，CPU / 整机 441 / 671 LUT、275 / 425 CLS，读地址等效 25.610 MHz，整机 18.420 MHz。相比无表原版少 36 个译码 LUT。16 组阶段等价与 32 项网表仿真通过，三个时序负对照另列。仅实验网表，未做物理优化，未合入正式版。

## 2026-12-31 AsicNano V6.1.2 译码 C1 至 C4

2026-12-31，`exp/asic612-rtl-c` 基于 `b9b9a2e3`。[C1 至 C4 译码实验](asic_reports/asic_v6.1.2_rtl_c.md) 在 V6.1.2 的 ahi_ref 上分别测试寄存器地址分时、EX 互斥、立即数与操作数共享、LUT4 多级分解。组合项 mul-lutifs 将译码 204 降至 182 LUT，CPU / 整机 453 / 683 LUT，RF 等效 27.293 MHz，整机 16.804 MHz。未达到 170 LUT，未超过原 73 输出方案的面积成绩。仅在实验工作树测量，不调整布局或正式版本。

[无真值表对照补测](asic_reports/asic_v6.1.2_rtl_c.md#无真值表与真值表的直接对照) 从 V6.1.2 原版直接生成。同配置下原版、仅 C4、C2 + C4 的译码分别为 206、192、182 LUT，CPU / 整机分别为 476 / 715、464 / 691、453 / 683 LUT。真值表单项净省 12 / 24 LUT，组合净省 23 / 32 LUT。整机 Fmax 分别为 18.214、17.126、16.804 MHz。

## 2026-12-31 AsicNano V6.1.2 从 RTL 提取译码输出

2026-12-31，`exp/asic612-rtl-ab` 基于 `e34e7da1`。[RTL 输出及阶段有效条件](asic_reports/asic_v6.1.2_rtl_ab.md) 从 V6.1.2 的 ahi_ref 提取。纯指令 72 位、66 个不同函数，按阶段互斥可分配 51 路，允许反相为 49 路。含阶段边界 83 个函数，扣除 10 个纯状态函数后为 73 个，分时 58 路。两套全域函数校验、阶段联合扰动检查、独立复跑与 2,048 组 RTL 对照通过。仅完成 A、B，未修改硬件或测量面积收益。

## 2026-12-31 AsicNano V6.1.2 Espresso 联合化简

2026-12-31，`exp/asic612-espresso` 基于 `7ddcc96d`。[Espresso 73 路联合化简](asic_reports/asic_v6.1.2_espresso.md) 的独立映射最小 243 LUT，未通过 RF25。保留上轮多级网络并替换四个函数后仍是 182 LUT，CPU / 整机 451 / 680 LUT、284 / 435 CLS，译码等效 27.882 MHz，整机 16.104 MHz。距 170 LUT 仍差 12。十份网表 SAT 及 20 项布线仿真通过，参考 RTL 跑分已复测。未调整物理布局策略，未改正式设计或上板。

## 2026-12-31 AsicNano V6.1.2 全输入域联合化简

2026-12-31，`exp/asic612-symbol` 基于 `0b598560`。[73 输出全输入域化简](asic_reports/asic_v6.1.2_symbol.md) 取消 59 类限制。严格等价 186 LUT，使用已证无关项时 182 LUT 通过 RF25，183 LUT 版 CPU / 整机 452 / 681 LUT、283 / 426 CLS，译码等效 27.512 MHz。最小 180 LUT 未通过 RF25，未达 170。八份网表的 SAT 和 16 项仿真通过，参考 RTL 跑分已复测。未上板，未改正式设计。

## 2026-12-31 AsicNano V6.1.2 半字交换后译码

2026-12-31，`exp/asic612-word` 基于 `e925c432`。[73 位译码实验](asic_reports/asic_v6.1.2_word.md) 在交换后消去 PC[1]，按低两位分域。逐位等价 163 + 34 = 197 LUT，CPU / 整机 466 / 695 LUT、295 / 444 CLS，译码等效 25.637 MHz。只放宽 C.J 和 C.JAL 三个位可到 196 LUT。两版独立 SAT 及布线网表仿真通过，参考 RTL 跑分已复测。含交换未达 170 LUT。未上板，未合入正式分支。

## 2026-12-31 AsicNano V6.1.2 分阶段 MUX 复用

2026-12-31，`exp/asic612-phase` 基于 `aa5b8eb8`。[分阶段 MUX 实验](asic_reports/asic_v6.1.2_phase.md) 把 ID、EX、MEM 及后级选路纳入真值表。42 个方案含对照，另复建两次。xbcq 纯译码 204 → 170 LUT，含阶段控制 227 → 242 LUT，CPU / 整机 487 / 723 LUT、312 / 448 CLS。三拍形式化、四项仿真及跑分通过。实验豁免 SYSTEM 与 C.EBREAK。整机面积增加，保留原版，未上板。

## 2026-12-31 AsicNano V6.1.2 MUX 选择复用

2026-12-31，`exp/asic612-mux` 基于 `53cbb858`。[选择信号实验](asic_reports/asic_v6.1.2_mux.md) 保留共享数据通路，42 份不同 RTL 及 3 次复建。sel_A 严格等价，纯译码 204 → 201 LUT，未达 170。CPU / 整机 473 / 707 LUT、295 / 441 CLS。27 项局部形式化、四项仿真、同固件跑分通过。整机多用 5 LUT、4 CLS，保留原版。未上板。

## 2026-12-31 AsicNano V6.1.2 消费端无关项检查

2026-12-31，`exp/asic612-care` 基于 `a7918386`。[A 至 F 报告](asic_reports/asic_v6.1.2_care.md) 覆盖 139 个消费端位及 59 类编码，共 60 组常规布线。通过审计的最小译码为 203 LUT，未达 170。CPU / 整机为 477 / 713 LUT，高于原版 469 / 702。候选通过局部形式化、仿真和跑分，建议保留原版。未改动默认设计，未上板。

## 2026-12-31 AsicNano V6.1.2 译码联合化简

2026-12-31，`exp/asic612-dc` 基于 `155b7ed3`。[C 至 F 实测](asic_reports/asic_v6.1.2_dc.md) 采用常规布局。译码 209 → 204 LUT，未达 170。CPU / 整机 469 / 702 LUT、303 / 437 CLS，译码等效 26.801 MHz，整机 16.068 MHz。严格等价、27 项局部形式化、四项仿真、跑分与独立重建通过。未上板，未合入基线。

## 2026-12-31 AsicNano V6.1.2 译码实验

[RF25 对照与复现](asic_reports/asic_v6.1.2_rf25.md)。在 `exp/asic612-rf25` 中使用 `-CompressedEnable -RvcRf25`。CPU / 整机 276 / 427 CLS，20 ns 读地址约束裕量 +3.858 ns，整机 Fmax 18.382 MHz。译码等价、27 项局部形式化、布线网表功能仿真和跑分通过，未上板。

## 2026-12-31 AsicNano V6.1.2 压缩指令基线 E

[方案 E](asic_reports/asic_v6.1.2_rvc_e.md) 的设计提交 `6e6f6a27` 已合入本地 `exp/asic610-rvc`，版本标签 `asic-v6.1.2`。无 IRQ 的 `-CompressedEnable` 构建沿用 D 的 RTL，自动执行 16 MHz 约束审计和布局压紧。CPU / 整机从 302 / 449 降至 276 / 427 CLS，Fmax 17.239 MHz。压缩指令默认关闭。保留旧构建，未合入正式 AsicNano 或推送。详见[版本表](../EXPERIMENT.md)。

## 2026-12-31 AsicNano V6.1.1 压缩指令基线 D

设计提交 `09f11f4f`，本地标签 `asic-v6.1.1`。`exp/asic610-rvc` 已选用[方案 D](asic_reports/asic_v6.1.1_rvc_d.md)。默认关闭压缩，显式开启后直接采用半字选择和译码融合。16 MHz 下 CPU / 整机为 476 / 715 LUT、50 / 178 FF、302 / 449 CLS，最差建立裕量 +0.938 ns。25 MHz 下仍有 56 个建立违例。两项跑分保持原周期，未上板，未合入正式分支。

## 2026-12-30 AsicNano V6.1.0 RVC 实验

仅在 `exp/asic610-rvc` 实现[可选压缩指令和双半字取指](asic_reports/asic_v6.1.0_rvc.md)。关闭时 RTL 与 V6.0.41 默认版 SHA-256 相同。开启后 16 MHz 通过，CPU / 整机 320 / 460 CLS，50 / 178 FF。CoreMark -O3 与 Dhrystone 100 次均保持原周期，指令空间减少 28.33% 和 29.39%。整机 RTL 175 项通过，2 项原有豁免。局部形式化 27 项通过。25 MHz 仍有建立违例，未上板，未合入正式分支。

## 2026-12-30 AsicNano V6.0.41

[四组指令验证与项目豁免](asic_reports/asic_v6.0.41_isa.md)基于 `67643c1e` 默认 PC13 版。整机 RTL 与实板各 109 个固件通过，`ma_data` 和 `fence_i` 两项按项目范围豁免。严格模式保留两项原始失败。CPU 的 15 项 EX 到 MEM 局部形式化检查通过。ACT4 和 riscv-dv 使用子集，未完成官方认证。已恢复默认 SRAM 位流。

[可选外部中断](asic_reports/asic_v6.0.41.md)。默认关闭，25.62 MHz 时序通过。PC13 加 `-InterruptEnable` 后使用六位状态、单 EPC 和共享同步器，CPU / 整机分别为 64 / 192 FF、224 / 371 CLS。21.75 MHz 通过，25 MHz 未通过。中断定向仿真通过，IRQ 拉低时跑分周期不变。PLL 保持 27 MHz。[实板跑分和中断测试](asic_reports/asic_v6.0.41_board.md)完成，两个正式位流共 20 次跑分与 RTL 一致，独立回环位流共验证 5120 次中断。SRAM 已恢复默认版，未写 Flash。

## 2026-12-30 AsicNano V6.0.40

[正式版验证报告](asic_reports/asic_v6.0.40.md)。从 `734cec52` 快进合入至 `40b5464b`。默认启用 PC 数据脚和 Timer 反馈的网表检查，另附 AD3 诊断工具。CPU / 整机保持 186 / 328 CLS、49 / 177 FF。默认 25.62 MHz 零违例，Gowin 报告 Fmax 26.382 MHz，扇出 6 的单独构建通过 25.75 MHz。跑分和三库 GE 与上一版一致。27 MHz 默认参数有 4 个建立违例，另两组分别有 2 个，未豁免 AD3，未上板。

## 2026-12-30 AsicNano V6.0.39 的 SDF 与 AD3 端点定位

[重建、同布线分组与仿真](asic_reports/asic_v6.0.40_timing.md#sdf-重建与-ad3-违例定位)。补齐上次未定位的两个端点。两份 27 MHz 报告都从 RS2[4] 到指令 RAM 1、0 的 AD[3]。扇出 9 走 left，扇出 6 走 useA。网表依赖分析和两组实际 SP 功能仿真支持判定这两个特定地址检查为功能假路径。没有整体排除 useA，未改设计及默认约束。27 MHz 仍未通过 STA。

## 2026-12-30 AsicNano V6.0.39 的 useA 复核

[同布线分组与 JALR 仿真](asic_reports/asic_v6.0.40_timing.md#追加核查两组-27-mhz-报告中的-usea)。两个 27 MHz 候选各有两个建立违例。逐组检查状态经 useA 到取址的最差余量分别为 +1.896 和 +1.874 ns。两组 JALR 在布线网表上均能通过 bit 2 影响更高位地址。汇总中的负余量端点尚未定位，保留原约束，未上板。

## 2026-12-30 AsicNano V6.0.39 固定布局 27 MHz 实验

[实验记录](asic_reports/asic_v6.0.40_timing.md)。仅在实验分支 `exp/asic6039-pc27` 增加 PC 数据脚和 Timer 反馈约束。RTL 和 749 个固定实例位置不变，CPU / 整机 186 / 328 CLS。默认 25.62 MHz 回归通过。route_maxfan 为 6 时复测通过 25.75 MHz，报告 Fmax 26.016 MHz，最差余量 +0.049 ns。27 MHz 最少仍有 2 个建立违例。跑分和三库 GE 与正式版相同，未上板。

## 2026-12-30 AsicNano V6.0.39

[分阶段时序约束与验证](asic_reports/asic_v6.0.39.md)。合入 `7d974a28`，默认紧凑构建从参考网表生成时序例外并在布线后复核。CPU / 整机仍为 186 / 328 CLS、49 / 177 FF。25.62 MHz 建立和保持通过，Gowin 报告 Fmax 26.038 MHz。RTL、PC13、网表变异和五项布线后功能检查通过，跑分周期和三库 GE 保持不变。25.63 MHz 存在一个未确定的建立违例，板级 PLL 仍为 27 MHz，未上板。

## 2026-12-30 AsicNano V6.0.38

[紧凑布局与验证](asic_reports/asic_v6.0.38.md)。合入 `237b37b3`，默认 PC13、IRQ 关闭的构建先生成参考布局，再合并 PC 触发器、配对单 LUT 并调整共享位置。CPU / 整机从 204 / 343 降至 186 / 328 CLS，FF 保持 49 / 177。整机 25.917 MHz，25 MHz 建立和保持通过，跑分周期和三库 GE 与 V6.0.37 一致。RTL、PC13 和五项布线后功能回归通过。未上板，未验收 27 MHz。

## 2026-12-30 AsicNano V6.0.37

[六位流水状态寄存器](asic_reports/asic_v6.0.37.md)。合入 `56aac9ae`，默认 PC13、IRQ 关闭的板级构建使用 `state6`。MEM 当拍完成，重定向无重试，可变延迟接口保留 `-Ff50 acb`。CPU / 整机为 49 / 177 FF、303 / 516 LUT、204 / 343 CLS。整机 25.747 MHz，25 MHz 建立和保持通过，跑分周期不变。RTL、布线后功能和三库 GE 已复核，未上板。

## 2026-12-30 AsicNano V6.0.36

[Timer 和 GPIO 直连 PipelinedMemoryBus](asic_reports/asic_v6.0.36.md)。参考 Atto V7.1.8 的 `ca6d69c0`，连续 MMIO 命令间隔从 3 拍降到 2 拍，CoreMark 和 Dhrystone 各少 1 拍。CPU / 整机为 308 / 519 LUT、50 / 178 FF、204 / 346 CLS。整机 25.507 MHz，25 MHz 建立、保持通过。已复核 RTL、布线后功能、三套库 GE，未上板。

## 2026-12-30 AsicNano V6.0.35

[50 FF 方案与验证报告](asic_reports/asic_v6.0.35.md)。合入实验 `7590b085`，默认 PC13、IRQ 关闭构建改用 A+C+B。CPU / 整机为 50 / 178 FF、298 / 525 LUT、200 / 353 CLS。25 MHz 建立和保持均通过，Fmax 为 25.012 MHz。两项 RTL 跑分周期与 V6.0.34 相同。三套库的寄存器堆单列结果均下降，SAED32 寄存器堆展开后增加 136 GE。板级 PLL 仍为 27 MHz，本版未上板。

## 2026-12-30 AsicNano SKY130 HD 面积评估

[新增 SkyWater 130 nm 映射](asic_sky130.md)。V6.0.33 与 V6.0.34 分别使用已验证的 PC13、IRQ 关闭构建运行 Yosys + ABC，CPU / 整机在寄存器堆单列时均为 1,750 / 3,355 GE，展开时均为 15,630 / 17,240 GE。默认 FPGA 构建及 RTL 未改，未做 SKY130 时序签核。

## 2026-12-30 AsicNano V6.0.34 实板验证

[发布位流实板记录](asic_reports/asic_v6.0.34.md#实板验证)对应 `9df2ee1e`。Tang Nano 4K 仅写 SRAM 并校验。标称 27 MHz 下 CoreMark 和 Dhrystone 各 5 次与 RTL 一致，480 次乘法及 768 次移位比较通过。仅 25 MHz 通过静态时序验收，27 MHz 对照仍有 6 个建立违例。未写 Flash。

## 2026-12-29 AsicNano 开发复盘

新增[从 Murax 到 181 个 CPU CLS](AsicNano_development_retrospective.md)，按 Git 历史、历版报告和 V6.0.34 发布提交 `9df2ee1e` 的布线网表梳理开发过程。保留 25 MHz 验收与 27 MHz 未通过的边界，未改设计或交付件。 同步提供[英文版](AsicNano_development_retrospective.en.md)，保留全部 13 张表及原始报告链接。

## 2026-12-29 AsicNano V6.0.34

正式分支合入 `d065372c`，CPU / 整机降至 181 / 331 CLS，25 MHz 建立和保持零违例，最差建立余量 +0.466 ns，报告 Fmax 27.635 MHz。跑分与双库 GE 不变。未加入 lane 诊断例外。板级 PLL 为 27 MHz，该频率仍有 6 个建立违例，未上板。[验证报告](asic_reports/asic_v6.0.34.md) · [交付件](https://github.com/stonechs/TinyVexRiscv/releases/tag/asic-v6.0.34)

## 2026-12-29 AsicNano V6.0.33 时序与 CLS 实验

调整 PC 寄存器与 Load 数据选择等逻辑的位置，CPU / 整机 181 / 331 CLS。25 MHz 下原约束零违例，最差建立余量 +0.466 ns，报告 Fmax 27.635 MHz。27 MHz 按最终位置另跑仍有 6 个建立违例，诊断用 lane 例外未加入构建。回归通过，跑分和两库 GE 不变，未上板。详见[实验报告](asic_reports/asic6033-timing.md)。

## 2026-12-29 AsicNano V6.0.33

正式分支合入 `8eb935ea`，使用 `-Compact25` 复现 CPU / 整机 188 / 337 CLS，25 MHz 建立和保持零违例，报告 Fmax 26.354 MHz。回归通过，跑分及两套标准单元库的 GE 不变。板级 PLL 仍为 27 MHz，该频率未通过时序检查，未上板。详见[版本报告](asic_reports/asic_v6.0.33.md)。

## 2026-12-29 AsicNano V6.0.32 布局实验

新增可选 `-Compact25` 入口，调整 15 个 LUT 和 2 个 FF 的物理位置。CPU / 整机从 196 / 344 降至 188 / 337 CLS。25 MHz 建立和保持零违例，最差建立余量 +0.450 ns，报告 Fmax 26.354 MHz。27 MHz 另跑仍有 20 个建立违例。跑分和两套标准单元库的 GE 不变，未上板。详见[布局实验报告](asic_reports/asic6032-cls190.md)。

## 2026-12-29 AsicNano V6.0.32

采用写回 LUT 复用，保留移位方向和 Load 译码优化。新增 `-Reuse25` 入口，先按 27 MHz 生成布局，固定逻辑位置后按 25 MHz 布线验收。CPU / 整机 196 / 344 CLS、294 / 521 LUT、52 / 180 FF。25 MHz 建立和保持零违例，最差建立余量 +0.056 ns。27 MHz 参考工程有 4 个建立违例。原板级 PLL 未改，未上板。两项跑分周期不变。详见[版本报告](asic_reports/asic_v6.0.32.md)。

## 2026-12-29 AsicNano V6.0.31 写回复用实验

在独立实验树中恢复原写回 LUT 复用，保留另三项优化。仅排除 readPending 经 wideMux_54/I1 的建立路径，27 MHz 仍有 10 个建立违例，25 MHz 有无新增约束均为 25.050 MHz、201 / 350 CLS。功能回归通过，保留上轮绕行版。见[复用对照](asic_reports/asic6031-reuse.md)。

## 2026-12-29 AsicNano V6.0.31 时序实验

实验分支 `exp/asic6031-fmax` 基于 `c69ff35d`。原 25 MHz 详细表中 10 条负余量路径受串行反馈选择互斥限制，未新增时序例外。相同 27 MHz 分阶段约束下，布局 2、布线 1 的 Fmax 从 19.463 提升至 27.049 MHz，CPU / 整机 CLS 从 199 / 345 变为 201 / 354。布线 2 达 27.191 MHz，两次均无建立和保持违例。回归通过，跑分周期不变。默认板级约束仍未通过，未上板。详见[时序分析](asic_reports/asic6031-fmax.md)。

## 2026-12-29 AsicNano V6.0.31

合入反向移位方案 C。六种移位指令最多 17 拍 EX，CoreMark Zmmul -O3 为 1.427350/MHz，Dhrystone 为 0.770927 DMIPS/MHz。CPU / 整机 201 / 348 CLS、292 / 517 LUT、52 / 180 FF。功能回归通过。25 MHz 分阶段约束下布局 2、布线 1 的 Fmax 为 19.391 MHz，14 条建立违例，未上板。详见[版本报告](asic_reports/asic_v6.0.31.md)和[实验对比](asic_reports/asic6030-rev.md)。

## 2026-12-29 AsicNano V6.0.30

正式分支合入 `801c4e3b`，简化指令译码和减法控制。25 MHz 分阶段约束、布局 2 布线 1 下，CPU / 整机为 188 / 335 CLS、281 / 510 LUT、52 / 180 FF，Fmax 25.458 MHz，建立和保持均通过。正式版复核 RTL、网表、PC13、布线后 JALR、共享 PC 和延迟 Load。沿用相同 RTL 的完整回归、跑分与 GE。布线 2 有一条建立违例，默认板级 27 MHz 仍未通过，未上板。详见[版本报告](asic_reports/asic_v6.0.30.md)和[实验对比](asic_reports/asic6029-cls.md)。

## 2026-12-29 AsicNano V6.0.29

正式分支合入 `108aa835`，共享 Load 选择器与乘移反馈。25 MHz 分阶段约束下，CPU / 整机为 189 / 338 CLS、281 / 508 LUT、52 / 180 FF。两种布线 Fmax 为 25.451 和 25.552 MHz，跑分周期不变。正式版复核 RTL、网表、PC13、布线后 JALR 和延迟 Load。完整回归与 40,716 个事件比对通过。默认板级 27 MHz 约束未通过，未上板。详见[版本报告](asic_reports/asic_v6.0.29.md)和[实验对比](asic_reports/asic6028-cls.md)。

## 2026-12-29 AsicNano V6.0.28

正式分支合入 A+B+C（`2c2ca361`）。CPU / 整机为 52 / 180 FF、195 / 347 CLS，默认布线 Fmax 25.028 MHz，第二种布线 25.574 MHz。25 MHz 下均无违例，默认建立余量 0.023 ns。正式版复核 RTL、网表、PC13、共享 PC 和布线后 JALR，沿用同一 RTL 的 20 项回归、跑分和 GE。独立集成时须提供下降沿寄存的取指响应有效位。未上板。详见[版本报告](asic_reports/asic_v6.0.28.md)和[实验对比](asic_reports/asic6027-ff.md)。

## 2026-12-29 AsicNano V6.0.27

正式分支已合入乘法结束判断与 PC 输入配对优化（`a368e9a2`）。CPU / 整机从 199 / 351 降到 197 / 346 CLS。默认布线 Fmax 25.987 MHz，第二种布线 26.436 MHz，均通过 25 MHz。正式版复核 RTL、网表、PC13 和布线后 JALR，沿用同一 RTL 的 20 项回归、跑分和 GE。SAED32/28 寄存器堆展开后增加 210 GE。未上板。详见[版本报告](asic_reports/asic_v6.0.27.md)和[实验对比](asic_reports/asic6026-cls.md)。

## 2026-12-29 AsicNano V6.0.26

本地正式分支已合入方案 B（`aa8d5e70`）。默认 13 位 PC、IRQ 关闭，在 25 MHz 分阶段约束下重新布线，CPU / 整机为 199 / 351 CLS，Fmax 25.286 MHz。默认布线通过，第二种布线未通过。合入后复核 RTL、网表和 PC 定向仿真，沿用相同 RTL 的跑分与 GE。未上板。下方为合入前的实验记录。详见[版本报告](asic_reports/asic_v6.0.26.md)。

## 2026-12-29 AsicNano V6.0.25 结果寄存器与逻辑复用

T 方案保存在本地实验提交 `5ad4c8fe`。本分支将逻辑运算 LUT 放到结果 FF 之前，`0fa63ffe` 版本 CPU / 整机 206 / 349 CLS，两种布线通过 25 MHz。再合并乘法与移位计数初值后为 199 / 351 CLS，默认布局 2、布线 1 通过，布线 2 未通过。两版跑分均与正式版一致。详见[实验与验证报告](asic_reports/asic6025-reuse.md)。未合入正式分支。

## 2026-12-29 保留 T 方案

本实验分支保留 T 方案源码，供继续研究。按位逻辑在 MEM 执行，分支判等和 MUL 提前结束共用加法结果判零，TOP_BIT 屏蔽首拍临时值。默认 13 位 PC、IRQ 关闭，CPU / 整机为 224 / 362 CLS。T 已补跑完整回归，20 项检查全部通过，其中包含 5 项布线后功能仿真。详见[实验报告](asic_reports/asic6025-memshift.md)。正式分支未变。

## 2026-12-29 AsicNano V6.0.25 共用判零实验

分支判等和 MUL 首拍共用加法结果判零，屏蔽下一拍反馈的 T 方案比前一轮 AX 少 8 / 12 LUT，但 CPU / 整机为 224 / 362 CLS，仍高于正式版 211 / 353。两种布线均通过 25 MHz，定向仿真和两项跑分通过。继续保留正式 RTL。详见[追加实验](asic_reports/asic6025-memshift.md)。

## 2026-12-29 AsicNano V6.0.25 数据通路实验

仅在 `exp/asic6025-memshift` 验证。按位运算移到 MEM、先选移位方向及两项组合的 CPU / 整机分别为 214 / 366、211 / 357 和 214 / 359 CLS，均未优于基线 211 / 353。三组跑分周期一致，组合通过 20 项回归。保留基线 RTL 和增强的写回检查。详见[实验报告](asic_reports/asic6025-memshift.md)。

## 2026-12-29 AsicNano V6.0.25

PC 可在构建时配置为 6 至 32 位。默认 13 位生成的 RTL 与 V6.0.24 逐字节一致。修正宽 PC 下的 LUI、AUIPC 和可选取指越界检查，按位宽复用偏移选择器。全部 27 种位宽通过定向仿真。相同 25 MHz 分阶段约束下，默认版和 22 位版的 CPU / 整机分别为 211 / 353 和 232 / 379 CLS，均无建立或保持违例。两种跑分周期相同。板级 27 MHz 约束未通过，未做实板验证。详见[版本报告与构建方法](asic_reports/asic_v6.0.25.md)。

## 2026-12-29 AsicNano V6.0.24

正式分支将第五轮硬件提交 `fca9a9fb` 定为 V6.0.24，默认构建目录随 `VERSION` 更新为 `build/asic_v6024_soc`。沿用第五轮 25 MHz 验证结果，CPU / 整机为 211 / 353 CLS。未纳入第六轮实验，未修改 RTL、约束或 27 MHz PLL。见[版本报告](asic_reports/asic_v6.0.24.md)。

## 2026-12-29 AsicNano CPU CLS 第五轮实验

基于 `6af56089`，乘法共用选位索引判断结束，符号位减法复用 position 的零判断，顺序取指偏移 MUX 的零输入改接 B[15..23]。在布局 2 下，CPU 含共享位置的估算从 214 降到 211 CLS，整机从 356 降到 353 CLS，CPU / 整机 LUT 从 272 / 502 降至 270 / 497。默认布线 1 的 Fmax 为 25.028 MHz，建议在 25 MHz 评估时用布线 2，Fmax 为 26.076 MHz，建立余量 +0.825 ns。两轮独立生成和三种布局布线均通过 25 MHz 检查。默认工程及 27 MHz PLL 未改，未做实板验证。

新增乘法选位、排空和减法逐拍断言。CoreMark Zmmul -O3 和 Dhrystone 100 次的周期不变，40716 条仿真事件与第四轮一致。寄存器堆单列时，CPU 在 Nangate45 增加 11 GE、在 SAED32/28 减少 24 GE。详见[第五轮报告](asic_reports/asic6023-cls5.md)。

## 2026-12-29 AsicNano CPU CLS 第四轮实验

基于 `6b3a29ba`，右移反馈增加复用写回位 1、2，写回位 8..15 复用高半字选择信号。默认布局 2、布线 1，CPU 含共享位置的估算从 215 降到 214 CLS，整机从 358 降到 356 CLS。LUT、FF、ALU、MUX 不变，整机 Fmax 由 25.009 升至 25.231 MHz。布局 2、布线 2 同为 214 / 356 CLS，达到 25.465 MHz。两次 Scala 生成一致，25 MHz 建立和保持零违例，未做 27 MHz 签核和实板测试。

CoreMark Zmmul -O3 和 Dhrystone 100 次的仿真周期不变。单列寄存器堆时 CPU 增加 29 GE（Nangate45）和 48 GE（SAED32/28）。该方案适用于 FPGA 打包优化，ASIC 面积仍以第三轮更小。详见[第四轮报告](asic_reports/asic6023-cls4.md)。

## 2026-12-29 AsicNano CPU CLS 第三轮实验

在 `a57d4683` 上复用加法器 B[30:25] 的 LUT 传递分支和 JAL 偏移位，增加一个共享控制 LUT。默认布局 2、布线 1 下，含共享位置的 CPU 估算从 218 降到 215 CLS，整机从 363 降到 358 CLS。两次生成 RTL 一致。25 MHz 建立和保持零违例，Fmax 25.009 MHz，建立余量仅 +0.008 ns。板级 PLL 仍为 27 MHz，未做实板验证。

新增 8192 个带重试的直接跳转测试。相同固件下 CoreMark Zmmul -O3 和 Dhrystone 周期不变。Nangate45 和 SAED32/28 的映射收益有差异，详见[第三轮报告](asic_reports/asic6023-cls3.md)。

## 2026-12-29 本地 AsicNano 合入两轮 CLS 优化

在 `6c2149a0` 上合入 `ad46bd5c` 和 `d4a1cda4`。第一轮调整非零判断，第二轮复用 20 个写回 LUT 作为右移反馈。附带 CLS 统计脚本和反馈断言。保留原有 V6.0.23 标签及发布产物，未发布新版本。

沿用 25 MHz 分阶段约束、布局 2、布线 1，CPU 含共享位置的估算值依次为 233、232、218 CLS，整机为 380、371、363 CLS。合入版建立与保持零违例，Fmax 25.234 MHz，跑分周期和 40,716 条事件与上轮一致。板级 PLL 仍为 27 MHz，未做 27 MHz 签核或实板测试。详见[第一轮报告](asic_reports/asic6023-cls.md)和[第二轮报告](asic_reports/asic6023-cls2.md)。

## 2026-12-29 下降沿取指版 CPU CLS 第二轮

从 `ad46bd5c` 分出 `exp/asic6023-cls2`，改用 20 个已有写回 LUT 的输出为右移和高半乘法提供反馈。布局 2、布线 1、25 MHz 分阶段约束下，CPU 含共享位置从 232 降到 218 CLS，整机从 371 降到 363 CLS，LUT / FF / ALU / MUX 数量不变。Fmax 25.234 MHz，零违例。完整回归通过，跑分周期不变，未上板。SAED32/28 单列寄存器堆时 CPU 增加 6 GE，另三种映射均下降。见[实验报告](asic_reports/asic6023-cls2.md)。

## 2026-12-28 下降沿取指版 CPU CLS 实验

从 `e55e3af8` 分出 `exp/asic6023-cls`。将非零检测改为分段归约，CPU LUT 保持 271，专用 MUX 从 146 降到 137。25 MHz 分阶段约束下，布局 0、布线 1 的 CPU / 整机 CLS 从 240 / 383 降至 232 / 380，布局 2、布线 1 从 233 / 380 降至 232 / 371。CPU 为含共享位置的估算。推荐后者，Fmax 25.681 MHz，零违例。完整回归通过，跑分不变，未上板。SAED32/28 展开寄存器堆后增加 322 GE。见[实验记录](asic_reports/asic6023-cls.md)。

## 2026-12-28 本地 AsicNano 合入下降沿取指版

从正式分支 `f07b3726` 合入 `exp/asic6023-iram` 截至 `a07101c0` 的 4 个提交。包括指令 RAM 下降沿取指、乘数选位自动映射、Load 低字节选择和乘移计数优化。保留原有 V6.0.23 发布标签和发布产物，未发布新版本。下文各实验的分支范围为当时的记录。

合入的源码与[组合方案验证报告](asic_reports/asic6023-yrx.md)相同。25 MHz 分阶段约束下为 383 CLS，建立和保持均无违例。默认板级 PLL 仍为 27 MHz，27 MHz 时序尚未通过，未上板。原有 `build/asic_v6023_soc` 仍是合入前的产物，复现时使用干净工作树。

## 2026-12-28 下降沿取指版优化 Load 与乘移逻辑

基于 `3216541a`，默认配置在 25 MHz 分阶段约束、布局 0 和布线 1 下，CPU / 整机的 LUT+ALU+MUX 从 476 / 764 降至 449 / 741，CLS 从 247 / 394 降至 240 / 383。CPU CLS 含共用位置。独立重布线得到 29.170 MHz，建立与保持均零违例。跑分和 40,716 条事件一致。Nangate45 和 SAED32/28 单列寄存器堆时 CPU 分别增加 45 和 49 GE。按 FPGA 优先标准选用，仅限下降沿取指分支。板级 PLL 仍为 27 MHz，未通过 27 MHz 签核，未上板。见[实现和验证报告](asic_reports/asic6023-yrx.md)。

## 2026-12-28 下降沿取指版的乘法选位改用自动映射

实验分支 `exp/asic6023-auto-mux` 从 `f10d6f0a` 分出。原约束下 16 个固定选择 MUX 全部消失，整机 Fmax 从 14.272 提至 16.832 MHz，CLS 从 402 降至 390。CPU 的 LUT+ALU+MUX 从 493 降至 476，整机从 785 降至 764。独立功能回归和随机轨迹比对通过，27 MHz 仍有 165 个建立违例。见[实验记录](asic_reports/asic6023-auto-mux.md)。

## 2026-12-28 下降沿取指版的乘法选择器时序例外

基于 `30d17263`，仅排除 16 个固定选择 MUX 的 I0。Gowin 重新布线后 Fmax 从 14.272 到 17.295 MHz，整机 CLS 从 402 到 411，27 MHz 仍有 165 个建立违例。逻辑网表未变。见[时序对照](asic_reports/asic6023-iram-sta.md)。

## 2026-12-28 AsicNano V6.0.23 下降沿取指实验

实验分支 `exp/asic6023-iram` 直接利用指令 RAM DO。CPU 55 FF、261 LUT、200 MUX，整机 182 FF、494 LUT、224 MUX、402 CLS。功能回归通过，CoreMark 和 Dhrystone 补取空拍清零。首次功能修正后的整机 Fmax 为 14.272 MHz，27 MHz 仍有建立违例，按要求留待后续优化。正式版未改动。见[实验记录](asic_reports/asic6023-iram.md)。

## 2026-12-28 AsicNano V6.0.23 恢复 V6.0.21 硬件设计

从 `asic-v6.0.21` 恢复乘移计数和乘数选位逻辑，保留 V6.0.22 历史。生成的 RTL、两库 GE 和仿真跑分与 V6.0.21 一致。CPU 252 LUT、66 FF，整机 480 LUT、193 FF、406 CLS，Fmax 27.300 MHz。相对 V6.0.22，寄存器堆单列时两库 GE 均下降，SAED32 展开时增加 550 GE。详见[验证报告](asic_reports/asic_v6.0.23.md)。未上板。

## 2026-12-28 ASIC V6.0.22 CPU 248 LUT、整机 475 LUT

从 `6b22800a` 合入统一计数和乘数选位方案。正式版与实验 RTL 逐字节一致。相对 V6.0.21，CPU 减少 4 LUT，整机减少 5 LUT，增加 5 CLS。CPU 66 FF、整机 193 FF，均无 DSP。整机 411 CLS，Fmax 27.676 MHz。跑分周期不变，专项、10 万拍随机对照、布线后功能检查及两库 GE 评估完成。未上板。见[版本报告](asic_reports/asic_v6.0.22.md)。

## 2026-12-28 V6.0.21 基线独立实验 exp/asic6021-lut

实验分支将乘移计数改为剩余步数，并按组选择高 16 位乘数。CPU 252 → 248 LUT、整机 480 → 475 LUT、406 → 411 CLS，Fmax 27.300 → 27.676 MHz。仿真跑分和周期不变，专项及布线后功能检查通过。RF 单列在两套库下均增加 GE。详见[实验记录与逐实例清单](asic_reports/asic6021-lut.md)。实验完成后，248 LUT 方案于同日合入 V6.0.22。

## 2026-12-28 ASIC V6.0.21 CPU 252 LUT、整机 480 LUT

简化比较极性、逻辑结果位 0 和分支反相选择。相比 V6.0.20，CPU 减少 2 LUT，整机减少 5 LUT 和 2 CLS，全局 Fmax 从 27.089 升至 27.300 MHz。CPU 66 FF、整机 193 FF，均无 DSP。两版仿真跑分相同，新增 28,672 次结果检查、10 万拍随机对照和布线后专项通过。RF 单列时 CPU 和整机各减少 17 GE（Nangate45）或 30 GE（SAED32 RVT SS）。见[验证报告](asic_reports/asic_v6.0.21.md)。未上板。

## 2026-12-28 ASIC V6.0.20 CPU LUT 静态分解

逐项核对 V6.0.19 和 V6.0.20 的 503 个 CPU LUT 实例。逐位实例化的 120 个 LUT4 不变，其余逻辑从 129 增至 134。乘法排空、符号修正和跳转使能三个局部改写通过 352 组真值表检查，资源及时序收益尚未综合验证。见[分解和建议](asic_reports/asic_v6.0.20_cpu_lut.md)及[逐实例清单](asic_reports/asic_v6.0.20_cpu_lut.csv)。未改 RTL 或版本号。

## 2026-12-28 ASIC V6.0.20 整机 485 LUT、193 FF、408 CLS

基于 V6.0.19（`f790dc4d`）优化 RAM 写入和 JTAG 加载器。CPU 层级 249 → 254 LUT、66 FF，整机 506 → 485 LUT、195 → 193 FF、413 → 408 CLS。Fmax 27.089 MHz，27 MHz 最小建立余量 0.122 ns。同固件短测、RTL 和布线后回归、加载器挂起条件归纳检查及两库 GE 复算通过。未上板，未做 ASIC 时序分析。详见[验证报告](asic_reports/asic_v6.0.20.md)。

## 2026-12-28 ASIC V6.0.19 CPU 达到 249 LUT

基于 V6.0.18（`f2c88ba2`），CPU 从 271 降至 249 LUT，整机从 528 降至 506 LUT，保持 66 和 195 FF。默认版 413 CLS，Fmax 28.227 MHz，27 MHz 最小建立余量 1.611 ns。两项同固件短测、10 万拍对照和 RTL、布线后回归通过。两库 GE 下降。额外测试的 20 位计时器配置未达 27 MHz。未上板，未做 ASIC 时序分析。见[验证报告](asic_reports/asic_v6.0.19.md)。

## 2026-12-28 ASIC V6.0.18 CPU LUT 静态分析

核对 V6.0.17 与 V6.0.18 的 575 个 CPU LUT 实例，分解 33 LUT 的净节省和新增的 74 个专用选择器。分支和乘法共用的 16 个 LUT 有一种 14 LUT4 的等价表达式，已按网表 INIT 穷举分组输入，实际资源与时序尚待综合布线。见[分配和建议](asic_reports/asic_v6.0.18_cpu_lut.md)及[逐实例清单](asic_reports/asic_v6.0.18_cpu_lut.csv)。未改 RTL 或版本号。

## 2026-12-28 ASIC V6.0.18 专用选择器压缩 CPU LUT

基于 V6.0.17（`65b76bbc`），CPU 从 304 降到 271 LUT，整机从 556 降到 528 LUT，分别保持 66 和 195 FF。整机 412 CLS，Fmax 27.047 MHz，27 MHz 最小建立余量 0.065 ns。同固件短测、10 万拍对照、RTL 和布线后网表回归通过。两库组合 GE 均增加。见[验证报告](asic_reports/asic_v6.0.18.md)。未上板，未进行 ASIC 时序分析。

## 2026-12-28 ASIC V6.0.17 乘移控制和操作数选择

基于 V6.0.16（`309f2df3`），CPU 从 314 降到 304 LUT，整机从 565 降到 556 LUT，分别保持 66 和 195 FF。整机 402 CLS，Fmax 31.567 MHz。两项同固件短测、10 万拍对照、RTL 与布线网表回归通过。两库 GE 均已复算，寄存器堆展开时 Nangate45 增加 5.67 GE。见[验证报告及复现命令](asic_reports/asic_v6.0.17.md)。未上板，未进行 ASIC 时序分析。

## 2026-12-28 ASIC V6.0.16 写回和操作码位复用

CPU 从 72 降到 66 FF，整机从 202 降到 195 FF。CPU 和整机分别增加 15、11 LUT，整机增加 2 CLS。Fmax 为 29.953 MHz，满足 27 MHz。两项同固件短测、10 万拍对照、各项 RTL 及布线网表回归通过。随后完成两套库 GE 评估与复算，SAED32 展开寄存器堆后总 GE 上升。见[验证报告及复现命令](asic_reports/asic_v6.0.16.md)。未上板，未进行 ASIC 时序分析。

## 2026-12-28 ASIC V6.0.15 低立即数选择和乘移计数复用

相对 V6.0.14，CPU 从 308 降到 299 LUT，整机从 566 降到 554 LUT，CLS 从 404 降到 399。Fmax 为 30.294 MHz，满足 27 MHz。两项同固件短测、10 万拍逐周期对照、立即数穷举及布线网表功能仿真通过。随后完成 Nangate45 和 SAED32 RVT SS 的 GE 评估与复算。见[报告与复现命令](asic_reports/asic_v6.0.15.md)。未上板，未评估 ASIC 时序。

## 2026-12-28 ASIC V6.0.14 SAED32 RVT SS

已用 SAED32 RVT SS 对 V6.0.13 和 V6.0.14 做[面积对比](asic_saed32.md)。寄存器堆单列时 CPU 减少 4.18%，包含标准单元寄存器堆时增加 3.14%。两种结果都通过原库逐项复算。新选项 `--tech saed32` 独立输出，默认 Nangate45、RTL 和位流保持不变。未做 ASIC 时序评估。

## 2026-12-28 ASIC V6.0.14 面积评估

默认构建新增 Yosys + Nangate45 面积评估，已对 V6.0.13 和 V6.0.14 的默认整机 RTL 完成 CPU、整机双层级映射与面积复核。[结果与复现方法](asic_nangate45.md)同时记录寄存器堆两种实现。沿用已有 FPGA 布线和跑分数据，RTL 与版本不变。未进行 ASIC 布局布线及实板验证。

## V4.8

固定未连接的旧调试注入状态，布线选项 2。全局 27.238 MHz，1485 LUT。见 [报告](v4_reports/official_v48.md)。

## 2026-12-21 V4.7

写数据分级复制、移位因子行列译码及有符号比较共用借位已合入。默认构建和测试详见 [V4.7](v4_reports/official_v47.md)。尚未上板，36 ns 定向约束未完全满足。

## 2026-12-21 脚本目录迁移

版本脚本及配套源码移至 `script/`，共享链接器保留在 `tools/`。V4.6.2 完整构建及布线通过。

## 2026-12-21 V4.6.2（area）

正式采用 14 位跳转目标。整机 1643 LUT、578 FF、196 ALU，Fmax 24.922 MHz。CoreMark、Dhrystone 和乘移仿真通过，27 MHz 约束未满足，尚未上板。高位跳转目标会回绕。见 [资源报告](../script/release_v462/resources.md)。

## 2026-12-21 14 位跳转目标实验

减少 36 ALU、18 FF，增加 11 LUT。Fmax 24.922 MHz，基准周期不变。布局约束有调整，未上板。默认保持 32 位。见 [实验记录](architecture_reports/target14_study.md)。

## 2026-12-21 EX 乘移实验

EX 计算方案布线 1680 LUT、627 FF、232 ALU，Fmax 26.080 MHz。CoreMark、Dhrystone 和乘移测试通过，周期与 V4.6.1 相同。默认保留 MEM 计算。未上板。见 [实验记录](architecture_reports/mul_ex_study.md)。

## 2026-12-26 V4.6.1（area）

裁剪整个 Mailbox，基准计时复用 Timer A，测试结果写入预留的 32 字节数据 RAM。USER1 在程序结束后复位 CPU 并读回。整机 1632 LUT、596 FF、232 ALU，Fmax 26.272 MHz。完整构建、基准、乘移和 USER1 串行仿真通过。未上板。见 [V4.6.1](v4_reports/official_v461.md)。

## V4.6 Mailbox 裁剪实验

移除 Mailbox 独立计数，基准计时改用 Timer A。整机节省 32 FF、32 ALU、7 LUT，布线 Fmax 为 24.963 MHz。定向计时与中断仿真通过，CoreMark 和 Dhrystone 回归通过。未上板。详见 [实验记录](../EXPERIMENT.md)。

## 2026-12-21 V4.6（area）

乘法与移位共用乘法器，CPU 综合 LUT 减少 12.33%。完整构建、CoreMark、Dhrystone 和移位乘法专项仿真通过。36 ns 定向约束下 Fmax 25.976 MHz，27 MHz 未满足。未上板。见 [V4.6](v4_reports/official_v46.md)。

## 2026-12-19 V4.4 单板验证

SRAM 校验、USER1 定向读写恢复和 USER2 状态均通过。CoreMark 板测 CRC 通过，269334 周期。见 [单板记录](v4_reports/board_v44.md)。

## 2026-12-19 V4.4（area）

合入 CPU ALU 与三类 RAM 位置约束，Fmax 27.194 MHz，WNS +0.265 ns。CoreMark CRC 通过，269334 周期。尚未上板。见 [V4.4 报告](v4_reports/official_v44.md)。

## 2026-12-19 V4.3.1

USER2 改为系统时钟扫描，整机节省 225 FF，布线 Fmax 25.337 MHz。JTAG 仿真和 CoreMark CRC 通过，27 MHz 未满足，尚未上板。见 [分析](architecture_reports/user2_system_clock.md)。

## 2026-12-19 V4.3

area 分支合入 APB 原选择信号加掩码 OR。布线 Fmax 27.028 MHz，CoreMark CRC 通过，APB 等价仿真 20000 拍通过。未上板。见 [V4.3 报告](v4_reports/official_v43.md)。

## 2026-12-19 V4.2.3

合入 GPIO 1 位、原预分频与 Timer A。布线 24.709 MHz，CoreMark CRC 通过，269334 拍。未上板。见 [V4.2.3 报告](v4_reports/official_v423.md)。

## 2026-12-19 V3.1

默认构建合入快速总线命中判断和加载保持控制。Gowin 布线 Fmax 27.262 MHz，27 MHz 约束下 Setup WNS +0.356 ns。CoreMark 单轮 CRC 通过，269334 拍。尚未上板。见 [V3.1 报告](legacy_reports/official_v31.md)。

## 2026-12-19 V3.0.2

主线合入分支条件简化。正式布线 25.039 MHz，CoreMark CRC 通过，269334 拍。27 MHz 约束尚未满足，未上板。见 [V3.0.2 报告](legacy_reports/official_v302.md)。

## 2026-12-18 V3.0.1

默认启用静态分支预测和 Load MEM→EX 旁路。CoreMark CRC 通过，3.7129/MHz；布线 Fmax 23.308 MHz，未满足 27 MHz。详见 [V3.0.1 报告](../EXPERIMENT.md)。

2026-12-18 CoreMark 上游源码纳入 `third_party/coremark`，Dhrystone 使用仓库内 `tests/dhrystone` 源码。统一构建入口与参数说明见 [基准测试构建](benchmarks.md)。

2026-12-18 V2.9.3 进一步精简 CoreMark 非计时 main，Clang `-O3 -flto` 允许循环展开，CRC 通过，322380 拍，3.1019 CoreMark/MHz。详见 [V2.9.3 报告](legacy_reports/official_v293.md)。

## 2026-12-18 V2.9.3

恢复 `cmd.ready` 原始逻辑，保持 Load 快速旁路关闭。验证见 [V2.9.3 报告](legacy_reports/official_v293.md)。

## 2026-12-18 V2.9.2

默认构建关闭 Load MEM→EX 快速旁路，保留 ALU、写回缓冲旁路及 `cmd.ready` 简化。验证见 [V2.9.2 报告](legacy_reports/official_v292.md)。

## 2026-12-18 V2.9.1

默认构建合入 `cmd.ready` 简化，保留 V2.9 的完整 Load 旁路和原始 RS1 匹配。布线 Fmax 25.190 MHz，27 MHz 约束未满足。详见 [V2.9.1 报告](legacy_reports/official_v291.md)。

## 2026-12-18 V2.9

主线采用两拍移位及全部 Load MEM→EX 旁路，关闭静态分支预测。RS1 显式末级 MUX 实验未合入。构建与验证见 [V2.9 报告](legacy_reports/official_v29.md)。

正式提交 `1f61c64`。交付目录禁用 Git 换行转换，以保留 SHA256 校验对应的原始字节。

## 2026-12-18 V2.6 基线加两拍移位

默认构建切换为 V2.6 最终配置，合入 V2.8 两拍移位。Gowin 布线 Fmax 27.063 MHz，RTL 回归与 CoreMark CRC 通过。详见 [配置与验证](architecture_reports/shift_v26.md)。尚未上板，未分配新版本号。

## 2026-12-18 V2.8

主线新增 EX/MEM 两拍先粗后细推断移位，连续独立移位可重叠处理。布线得到 1989 LUT、1230 FF、23.308 MHz，未满足 27 MHz 约束。V2.7 构建与交付件保留。见 [V2.8 配置](legacy_reports/official_v28.md)。

## 2026-12-18 V2.7

主线合入 Load 格式化结果直连和两级桶形移位，Shift 旁路关闭。RTL 回归通过，CoreMark 为 3.1042/MHz。布线 Fmax 25.055 MHz，未满足 27 MHz 约束。见 [V2.7 配置与验证](legacy_reports/official_v27.md) 和 [交付件](../dist/V2.7/README.md)。尚未上板。

## 2026-12-17 V2.3 正式版本

采用三级流水、简单 ALU 与写回缓冲旁路、8 KiB 指令 RAM 和 4 KiB SP 数据 RAM。已生成 [V2.3 交付件](../dist/V2.3/README.md)。Dhrystone RTL 仿真为 52,019 拍，1.0941 DMIPS/MHz。布线 Actual Fmax 25.734 MHz，27 MHz 下 setup slack -1.822 ns。原记录 27.029 MHz 有误。访存、加载边界及 JTAG RTL 仿真通过，单板回读失败。见 [V2.3 配置](legacy_reports/official_v23.md)。



## V2.2 交付

已生成 [dist/V2.2](../dist/V2.2/README.md)，包含 Gowin 工程、位流、下载与调试脚本、Dhrystone 固件及 SHA256 清单。交付件在独立副本中重建得到 25.361 MHz，Dhrystone RTL 仿真为 50,919 拍。校验值、工程路径和脚本语法检查通过。位流尚未写入单板。

## 2026-12-17 V2.2 正式三级流水

正式版本定为 V2.2，构建与测试使用 `-V22` 或 `-Optimized`。默认 JTAG 构建采用三级流水、独立 I/D RAM、完整数据旁路、单项 RAS 和取指时序优化。Dhrystone 编译预设使用 RV32I、O3、禁内联、字符串字操作及链接松弛。布线结果为 25.361 MHz，RTL 仿真为 1.1178 DMIPS/MHz。字节字符串基线为 0.9451 DMIPS/MHz。构建方式和测量条件见 [正式配置](legacy_reports/official_harvard.md)。

## 2026-12-17 预测请求修正

正式 JTAG 构建在私有 SBT 源码副本中将预测请求条件改为 `decode.arbitration.isFiring`。译码停顿期间不重复发送跳转预测请求。上游工作树和既有版本交付件保持不变。该修正不包含 JALR 或分支旁路切断方案。

在独立副本中完成 V2.1 RTL 生成、JTAG 仿真、主机测试及 10,000 组 ALU 测试，均通过。预测补丁单测通过。未重新综合布线或上板，既有 V2.1 交付件未更新。

2026-12-16，Murax 默认 VexRiscv，Tang Nano 4K。

- JTAG 同步加载和 USER2 调试已在单板验证。
- JTAG 位流关闭配置安全位，Gowin SRAM Program and Verify 返回成功。未写 Flash。
- Dhrystone 2.1 裸机版本已在 8 KiB RAM 上完成 50,000 次运行，自检通过。标称 27 MHz 下约 8.24 DMIPS。
- JTAG 联合仿真、主机单测和 Dhrystone 固件构建通过。布线后系统时钟 Fmax 为 43.277 MHz。
- 当前板卡运行 Dhrystone 完成后的等待循环。测量方法见 [dhrystone.md](benchmark_reports/dhrystone.md)。
- 仍需独立测量板载时钟频率，并进一步验证 JTAG 异步跨域的物理时序。

## 数据旁路实验

开启四项数据旁路的独立 JTAG 位流已通过综合、仿真和单板验证。同一 Dhrystone 镜像测得 12.33 DMIPS，比默认配置提高 49.68%。当前板卡运行旁路版，未写 Flash。详见 [dhrystone_bypass.md](benchmark_reports/dhrystone_bypass.md)。

## 两级流水实验

两级无旁路版本已通过 RTL 回归、布线和单板 Dhrystone 自检。27 MHz 标称频率下测得 10.657 DMIPS。当前板卡运行两级版，未写 Flash。详见 [dhrystone_two_stage.md](benchmark_reports/dhrystone_two_stage.md)。

## 两级有旁路

两级有旁路版实测 13.635 DMIPS，0.50501 DMIPS/MHz。仿真和单板自检通过，Fmax 27.334 MHz，时序余量较小。当前板卡运行该版 Dhrystone，未写 Flash。见 [dhrystone_two_stage_bypass.md](benchmark_reports/dhrystone_two_stage_bypass.md)。

## 两级有旁路桶形移位

桶形移位版实测 13.696 DMIPS，0.50727 DMIPS/MHz，比轻量移位版提高 0.446%。RTL 回归和单板自检通过，未写 Flash。见 [dhrystone_two_stage_barrel.md](benchmark_reports/dhrystone_two_stage_barrel.md)。

## 两级有旁路硬件乘除法

硬件乘除版已通过 RTL 回归、SRAM 校验和 Dhrystone 自检。RV32IM 实测 13.907 DMIPS，0.51507 DMIPS/MHz，比 RV32I 版提高 1.99%。见 [dhrystone_two_stage_muldiv.md](benchmark_reports/dhrystone_two_stage_muldiv.md)。

## 关闭数据总线请求流水级

两级有旁路乘除法版关闭 pipelineDBus 后，LW 仿真 Execute 从 3 拍缩为 2 拍。相同 RV32IM 固件实板测得 16.348 DMIPS，0.60548 DMIPS/MHz，较原版提高 17.55%。Fmax 27.304 MHz，余量较小。见 [dhrystone_direct_dbus.md](benchmark_reports/dhrystone_direct_dbus.md)。

## 当前 JTAG 构建配置

默认使用两级流水、数据旁路、直接 D-Bus（pipelineDBus=false）和 RV32I 软件乘除法。使用 ./script/jtag_port/build.ps1 构建。

## 两级关闭数据旁路实验

保持 pipelineDBus=false 和 RV32I，四项旁路均关闭。相同 100 次 Dhrystone RTL 自检通过，耗时 127,320 拍，较 V1.0 的 96,219 拍增加 32.33%。仅完成 RTL 仿真，未综合或上板。见 [实验报告](benchmark_reports/dhrystone_two_stage_no_bypass_direct.md)。

## 关闭取指注入级实验

异步读寄存器堆下关闭 injectorStage 后，Dhrystone 100 次自检通过，耗时 87,720 拍。同步读直接关闭版本未通过。详见 [实验报告](benchmark_reports/dhrystone_no_injector.md)。

## 同步寄存器堆、关闭注入级

使用 SYNC、readInExecute=true，保留数据旁路。Dhrystone 100 次自检 87,720 拍，访存和 JTAG 仿真通过。见 [实验报告](benchmark_reports/dhrystone_no_injector.md)。

同步无注入级版已完成 Gowin 综合布线，Fmax 26.367 MHz，27 MHz 时序未满足。RTL 回归通过，未上板。详见 [实验报告](benchmark_reports/dhrystone_no_injector.md)。

## 无旁路、无注入级

同步寄存器堆版本 Dhrystone 100 次自检通过，101,321 拍，约 0.5617 DMIPS/MHz。访存和 JTAG 仿真通过。见 [报告](benchmark_reports/dhrystone_no_bypass_no_injector.md)。

## V1.0.1

同步寄存器堆、有旁路、无注入级为默认 JTAG 构建。RTL 回归及 SRAM 校验通过，板上 Dhrystone 自检通过，43,900,020 拍。27 MHz 标称折算 17.502 DMIPS。Fmax 26.367 MHz，27 MHz 时序未满足。详见 [V1.0.1](legacy_reports/v1.0.1.md)。


## JTAG 版移除 UART

V1.1 交付目录为 [dist/V1.1](../dist/V1.1/README.md)，包含 Gowin 工程、位流、下载脚本和 Dhrystone 镜像。验证范围见 [V1.1 报告](legacy_reports/v1.1.md)。

2026-12-16，保留 GPIO、定时器、调试邮箱和 JTAG。移除 UART 控制器、APB 地址映射、中断连接及 SoC UART 端口。旧的独立点灯工程仍使用上游 Murax，未修改。RTL 仿真 Dhrystone 100 次通过，87,720 拍。JTAG 联合仿真和主机单测通过。Gowin 布线完成，26.575 MHz Fmax，27 MHz 时序仍未满足。未进行单板下载。详见 [UART 裁剪报告](architecture_reports/uart_trim.md)。

## V2.0 无数据旁路

[V2.0 交付目录](../dist/V2.0/README.md) 已生成。Dhrystone 100 次 RTL 自检通过，101,321 拍。Gowin 布线 Fmax 27.055 MHz，27 MHz 时序余量很小。尚未写入单板。详见 [V2.0 报告](legacy_reports/v2.0.md)。

## V2.1 有旁路时序优化

恢复数据旁路并调整组合加减法进位结构。27 MHz 约束下布线 Fmax 为 27.058 MHz，setup slack 为 +0.080 ns。交付目录为 [dist/V2.1](../dist/V2.1/README.md)。详见 [V2.1 报告](legacy_reports/v2.1.md)。

## I-Bus / D-Bus 独立 RAM 实验

2026-12-16，基于 V2.1 的双 RAM 版本通过 Dhrystone 和 JTAG RTL 仿真。100 次 Dhrystone 为 82,718 拍，等频吞吐提高 6.05%。Gowin 布线 Fmax 为 27.119 MHz，BSRAM 使用 10/10，尚未上板。详见 [实验记录](../EXPERIMENT.md)。

取指提前请求及参数组合已完成 RTL 对比。修复跳转刷新时的取指延迟后，提前请求版与默认双 RAM 均为 82,718 拍。详见 [取指实验](architecture_reports/harvard_fetch.md)。

## 双 RAM 三级流水

2026-12-16，加入 MEM/WriteBack 级后 Dhrystone 100 次为 70,116 拍，等频吞吐提高 17.97%。修复 APB 响应路由后计时检查和 JTAG 仿真通过。Gowin 布线 Fmax 为 22.675 MHz，未满足 27 MHz 约束。详见 [三级流水报告](architecture_reports/harvard_three_stage.md)。

## 三级流水时序优化

2026-12-16，限制 MEM 旁路并简化取指 RAM 使能后，Gowin 布线 Fmax 达 27.021 MHz，27 MHz setup 余量 +0.030 ns。Dhrystone 100 次为 73,116 拍，各变体 Dhrystone 和 JTAG RTL 回归通过。尚未上板，后续应增加时序余量并核验时钟布线警告。详见 [时序实验报告](architecture_reports/harvard_timing.md)。

## 三级流水地址与操作数优化

2026-12-16，独立访存地址计算和 Decode 独热操作数选择的组合版达到约 27.114 MHz，Dhrystone 仍为 73,116 拍。RTL 回归及地址向量测试通过，尚未上板。详见 [实验记录](../EXPERIMENT.md)。

## 分支跳转优化实验

2026-12-17，JAL 提前跳转、目标预计算、提前取指、静态预测及 JALR 独立加法均通过 RTL 回归。见 [分析报告](architecture_reports/branch_study.md)。未上板。

## 目标预计算与静态预测组合

2026-12-17，组合版 Fmax 约 25.00 MHz，Dhrystone 68,318 拍。见 [分析](architecture_reports/target_static.md)。

## 取指 PC 独热选择合入

2026-12-17，目标预计算加静态预测版合入 PC 独热选择。布线 Fmax 27.020 MHz，LUT 1690，FF 1175。Dhrystone 68318 拍，回归通过，未上板。见 [分析](architecture_reports/target_static.md)。

## Load 快速旁路实验

2026-12-17，Load MEM→EX 旁路实验布线 Fmax 22.326 MHz，Dhrystone 65518 拍。RTL 和主机回归通过，未上板。见 [实验记录](../EXPERIMENT.md)。

## Load 旁路限制

2026-12-17，分别测试分支/JALR 等待、仅 LW 快速旁路及组合。Fmax 分别为 22.739、23.510、24.083 MHz，全部回归通过，未上板。详见 [实验记录](../EXPERIMENT.md)。

## Load 选择结构实验

2026-12-17，末级 MUX 和独热 OR 的 Fmax 分别为 24.712、22.625 MHz。两版均为 68018 拍，回归通过，未上板。见 [实验记录](../EXPERIMENT.md)。

## Load 直连末级

2026-12-17，双限制 Load 配置默认采用末级 MUX。重新布线 Fmax 24.712 MHz，Dhrystone 68018 拍，回归通过。27 MHz 时序未满足，未上板。见 [时序节点分析](architecture_reports/load_finalmux_timing.md)。

## 时序控制优化实验

2026-12-17，Loader 解耦、Load 就绪简化、分组比较和组合的 Fmax 分别为 24.454、24.224、24.603、22.847 MHz。均通过回归，未超过 24.712 MHz 基线。详见 [实验记录](../EXPERIMENT.md)。

## 分支 PC 反馈实验

2026-12-17，flat、decision、combo 分别达到 24.463、23.356、23.766 MHz，回归和定向测试通过。默认版本仍为 24.712 MHz。见 [实验记录](../EXPERIMENT.md)。

## 取指地址有效性实验

2026-12-17，基线 49ee6d4。比较 mask、split、retime 及分支反馈组合。retime 单次布线达到 27.016 MHz，1193 FF，Dhrystone 68018 拍。五版回归通过，未上板，时序裕量仅 0.023 ns。默认配置保持不变。见 [实验记录](../EXPERIMENT.md)。

## 地址比较后移与全 Load 旁路

2026-12-17，恢复全 Load 旁路后 Dhrystone 65518 拍，布线 Fmax 26.145 MHz，回归通过。27 MHz 未满足，未上板。详见 [实验记录](../EXPERIMENT.md)。

## Dhrystone 流水空洞

2026-12-17，全旁路版 65518 拍中空洞 5703 拍，受限版 68018 拍中空洞 8203 拍。完成指令序列一致。见 [空洞分析](benchmark_reports/dhrystone_bubbles.md)。

## JALR 优化分析

2026-12-17，链接松弛将 Dhrystone 周期由 65518 降至 61718，RTL 仿真通过。4 项返回地址栈在退休序列模拟中命中 1700 次返回，尚未实现 RTL。见 [分析](benchmark_reports/dhrystone_jalr_optimization.md)。

## RAS 深度实验

2026-12-17，1/2 项 RAS 布线 Fmax 分别为 25.307/23.186 MHz，基线 26.145 MHz。回归及错误预测恢复通过，未上板。见 [分析](architecture_reports/ras_depth_study.md)。

## RAS1 O3 松弛编译

2026-12-17，RV32I、O3、允许内联和链接松弛的 Dhrystone 100 次仿真为 47120 拍，约 1.2079 DMIPS/MHz。200 次为 94220 拍。见 [分析](architecture_reports/ras_depth_study.md)。

## RAS1 O3 禁内联

2026-12-17，松弛、O3 禁内联版 100 次为 60219 拍，约 0.9451 DMIPS/MHz。200 次为 120419 拍。见 [分析](architecture_reports/ras_depth_study.md)。

## RAS1 时序优化实验

2026-12-17，Load 末级选择、JALR 分组加法、取指 PC 分组递增和 RAS 直接校验均通过 RTL 回归，Fmax 分别为 23.850、18.515、23.449、23.541 MHz，均低于 25.307 MHz 基线。布局选项对照完成，未上板。保留基线作为推荐配置。见 [实验报告](architecture_reports/timing_optimizations.md)。

## 2026-12-17 V2.3 单板验证

FPGA 配置 SRAM Program and Verify 成功。Dhrystone USER1 写入后回读失败，CPU 保持暂停，STATUS=0x10。未运行 Dhrystone，未写 Flash。详见 [已知问题](known_failures.md)。

2026-12-17 只读定位发现指令 RAM lane 2 回读不稳定。交付位流对应的原始布线报告实际 Fmax 为 25.734 MHz，27 MHz 下 setup slack 为 -1.822 ns，最差路径到指令 RAM 地址。故障因果关系待确认。详见 [已知问题](known_failures.md)。

## 2026-12-17 V2.3 数据 RAM 原生双 SP

正式源码改为直接实例化两块 1024×16 Gowin SP，使用地址低两位作为字节写使能，READ_MODE=0。综合使用 8 块 BSRAM，其中 6 SP、2 SDPB。布线 Fmax 24.754 MHz，未满足 27 MHz 约束。Dhrystone RTL 100 次为 52,019 拍，访存及 JTAG 回归通过。未更新冻结的 dist/V2.3，未上板。
全部 16 种字节掩码定向测试通过。可选 Boot 仿真因耗时主动中止，未完成。27 MHz 时序未达标，暂不自动提交。

## 2026-12-17 双 SP 版本时序分析

27 MHz 约束下最差 setup slack -3.359 ns，Fmax 24.754 MHz。前 25 条 setup 路径均起于 decode_to_execute_INSTRUCTION[23]，经操作数选择、共享加减法及取指反馈，到指令 RAM、取指 PC 或地址有效寄存器。最差路径数据延迟约 40.353 ns，其中布线约 26.567 ns。建议先验证分支比较与 ALU 加法解耦、指令 RAM 地址路径布局优化。尚未实施优化。

## 2026-12-17 V2.4 正式版本

已合入 RS2 末级 MUX，构建并打包 [V2.4](../dist/V2.4/README.md)。布线 Fmax 27.023 MHz，Setup 裕量 0.033 ns；Dhrystone RTL 52,019 拍。标准回归、交付件 SHA256 和独立副本 Gowin 重建通过。未上板。关键路径与后续建议见 [V2.4 分析](legacy_reports/official_v24.md)。

## 2026-12-17 V2.4 Dhrystone 流水空洞仿真

正式工作树保持 V2.4，未合入后续 RS1 实验。使用 V2.4 生成 RTL 和 100 次 Dhrystone，测量窗口 52,019 拍，完成 47,516 条，空洞 4,503 拍，CPI 1.0948。仿真通过，未进行板级验证。

按最近完成指令归组，分支后 2,501 拍、Load 后 1,100 拍、立即数运算后 500 拍、JALR/RET 后 300 拍、寄存器运算后 100 拍，窗口边界 2 拍。结合前一拍执行级信号，观察到 1,300 拍源操作数相关停顿（其中 1,100 拍为 Load 依赖）、500 拍移位自停顿，另有 2,701 拍与分支/返回取指空档相关。邻接归组不等同于直接因果计数。CSV、测试平台和日志位于 build/v24-bubble-profile/。本次仅仿真分析，未提交已有混合修改。

## 2026-12-17 V2.4 Dhrystone GCC 内建编译实验

使用 GCC 15.2.0，将原参数中的 -fno-builtin 替换为 -ffreestanding 后的 -fbuiltin，其余保持 V2.4 配置。100 次和 50,000 次均编译成功，输出在 build/dhrystone/builtin-v24-20261217-221841/。100 次 ELF 反汇编显示 strcpy 常量调用转换为 memcpy，strcmp 仍有函数调用。尚未运行 RTL 仿真，正式交付件未改动。

2026-12-17 补充：V2.4 RTL 对 -fbuiltin 固件仿真通过。100 次循环每次退休 392 条、432 拍、40 拍空洞；原版每次 475 条、520 拍。含计时边界共 43,222 拍、39,219 条。记录位于 build/v24-builtin-profile/。

2026-12-17 验证选择性字符串内建方案：保留 -fno-builtin，编译 dhry_1.c 和 dhry_2.c 时添加 -Dstrcpy=__builtin_strcpy -Dstrcmp=__builtin_strcmp，runtime_fixed.c 单独无宏编译。GCC 15.2 编译和链接通过，尚未进行 RTL 仿真。产物位于 build/dhrystone/select-builtin-check-20261217-222552/。

2026-12-17 选择性内建固件 RTL 仿真通过，100 次主循环每次 392 条。按退休 PC 统计，软件乘法例程每轮 15 条，除法及共享无符号除法部分 24 条，strcmp 78 条。记录位于 build/v24-select-builtin-profile/。

## 2026-12-17 V2.4 正式 Dhrystone 编译预设

新增 -V24 固定预设，选择性启用 strcpy/strcmp 显式内建，其他函数保持 -fno-builtin。V2.4 回归及 50,000 次固件构建通过。100 次 RTL 测得 43,222 拍，按 1,757 Dhrystones/s 每 DMIPS 归一化为 1.3168 DMIPS/MHz，原版为 1.0941。新交付包已在 build/release_v24_selectbuiltin/ 生成并通过 29 项 SHA256 校验，原 dist/V2.4 保留。未上板。

## 2026-12-17 CPU 资源对比

Gowin GW1NSR-4C 综合层级报告中，V2.4 SoC 内 CPU 为 1,235 LUT、461 FF、236 ALU、2 BSRAM。另以 CPU 为顶层独立综合，V2.4 为 1,293 LUT、540 FF、236 ALU、2 BSRAM。上游 GenSmallest 关闭 Memory/WriteBack 级并开启必要的 earlyBranch 后，独立综合为 812 LUT、426 FF、115 ALU、2 BSRAM。均为综合映射统计，未进行布局布线。报告位于 build/v24_cpu_standalone_resource/ 和 build/smallest2_resource/。

## 2026-12-17 V2.4 CPU 逐项资源分析

完成 Smallest 两级到 V2.4 的 13 步配置综合及两项桥接核对。独立 CPU 顶层从 812/426/115 增至 1293/540/236（LUT/FF/ALU）；末组与正式 V2.4 综合计数一致。报告见 [CPU 资源分析](architecture_reports/cpu_resource_v24_vs_smallest.md)。仅综合映射，未做中间配置时序或功能验证。

## 2026-12-17 V2.4 逐项 Dhrystone 仿真

15 组同一 -V24 固件 100 次 RTL 仿真全部通过。Smallest 式两级 SoC 为 75,423 拍、0.7546 DMIPS/MHz；V2.4 为 43,222 拍、1.3168 DMIPS/MHz。已补充 [CPU 资源与性能分析](architecture_reports/cpu_resource_v24_vs_smallest.md)。未测各组布线频率或上板。

2026-12-17 已将 CPU 逐项 LUT、FF、ALU 与 Dhrystone 周期、DMIPS/MHz 合并至 [同一张表](architecture_reports/cpu_resource_v24_vs_smallest.md)，保留原始实验口径和限制说明。

2026-12-17 CPU 资源与性能表已补充各项资源的单步百分比及相对 Smallest 的累计性能提升。仅调整文档。

## 2026-12-17 V2.4 预测功能移除实验

分别关闭静态预测、1 项 RAS 及同时关闭两者，四组独立 CPU 综合及 100 次 Dhrystone RTL 仿真通过。基线 1293 LUT / 540 FF / 236 ALU、1.3168 DMIPS/MHz；同时关闭后为 1083 / 447 / 177、1.2261 DMIPS/MHz。详见 [CPU 资源与性能分析](architecture_reports/cpu_resource_v24_vs_smallest.md)。正式 RTL 未改，尚未测布线频率或上板。

## 2026-12-17 预测功能移除时序验证

四组 SoC 布局布线完成。基线、关闭静态预测、关闭 RAS、同时关闭的 clk27M Fmax 分别为 27.023、26.410、26.231、27.115 MHz。报告已补入 CPU 资源与性能分析。每组单次布线，未上板。

## 2026-12-17 V2.5 正式版本

关闭静态预测和单项 RAS，保留目标预计算与数据旁路。Gowin 布线 Fmax 27.124 MHz，100 次 Dhrystone RTL 仿真 46,420 拍、1.2261 DMIPS/MHz。交付件位于 dist/V2.5/，构建与测量见 [V2.5 配置](legacy_reports/official_v25.md)。未上板。

## 2026-12-18 V2.5 Dhrystone 指令比例

使用 V2.5 RTL 与 -V24 固件，按计时器两次读取之间的退休指令统计。100 次共 39,219 条、46,420 拍，平均 CPI 1.1836。逐条记录位于 build/v25_instruction_profile/retired.csv，RTL 仿真通过。

## 2026-12-18 V2.5 启动验证短延时

点灯汇编增加 VEX_VERIFY_SHORT_BOOT 宏，验证延时由 0x100000 缩短为 0x1000。test_v25.ps1 -Boot 编译并加载独立短镜像。回归通过，短启动 12,374 拍；不定义宏编译的 BIN 与正式 hex 一致。位流未更改。

## 2026-12-18 CoreMark 编译与裁剪

V2.5 CoreMark 使用 RV32I、-O2 -flto，默认启用链接松弛。移除 main 格式化输出，CRC 和周期经邮箱报告。松弛后 .text 7144 B，较不松弛节省 196 B；数据区含 BSS 为 2816 B。仅不松弛性能种子完成一次 Icarus RTL 仿真，CRC 通过，1094262 拍。松弛版已编译，尚未仿真。详见 [CoreMark 说明](../tests/coremark/README.md)。

## 2026-12-18 回归波形开关

V2.5 版本回归和 CoreMark 仿真默认不记录波形。需要定位时使用 -Waveform，或直接向 vvp 传入 +WAVEFORM。默认版本回归及短 loader 波形开关验证通过，默认运行未生成 VCD/FST。

## 2026-12-18 V2.5 CoreMark 松弛版仿真

使用 RV32I、-O2 -flto、链接松弛，性能种子运行 1 次。Icarus RTL 仿真 CRC 通过，计时 1,083,324 拍，约 0.9231 CoreMark/MHz。默认未记录波形。此为单次短测，未上板，未完成正式长时间 CoreMark 测试。

## 2026-12-18 主线 RS1 提前匹配

合入 cmd.ready 简化与 RS1 提前匹配，独热数据选择未启用。27 MHz 约束布线为 2053 LUT、1232 FF、346 ALU、23.901 MHz。原 V2.8 交付件保留。RTL 全量、流水、CoreMark CRC 及匹配监视通过，CoreMark 322140 拍。尚未上板。

## 2026-12-18 主线仅 LW 快速旁路

默认构建仅对 LW 启用格式化快速旁路。27 MHz 约束下 2060 LUT、1232 FF、346 ALU、24.413 MHz。全量、Boot、pipeline、CoreMark 和定向旁路监视通过，CoreMark 330650 拍。未上板。

## 2026-12-18 明文网表输出

V2.8 完整构建启用 Gowin Verilog 仿真网表，并复制到构建目录 netlist/murax_jtag_post_pnr.v。构建成功，27 MHz 约束下 Fmax 24.413 MHz。仅生成 RTL 时不输出布局布线网表。

## 2026-12-18 回退 RS1 提前匹配

主线默认恢复当拍 RS1 地址匹配，保留 ready 简化及仅 LW 快速旁路。布线 2078 LUT、1230 FF、339 ALU、22.908 MHz，低于提前匹配版 24.413 MHz。明文网表已输出。全量、Boot、pipeline、CoreMark 及定向旁路监视通过，CoreMark 330650 拍。

## 2026-12-18 恢复 V2.8 + cmd.ready 简化

恢复全 Load 快速旁路和当拍 RS1 匹配，保留 cmd.ready 简化。27 MHz 约束下布线为 2048 LUT、1230 FF、339 ALU、24.950 MHz，未满足约束。明文网表位于 build/v28_ready_restored_soc/netlist/。全量 Boot、流水、CoreMark CRC 和定向旁路监视通过；CoreMark 为 322140 拍，Dhrystone 为 41122 拍。未上板。

## 2026-12-19 取指范围检查移除实验

基于 V3.1 的独立实验保留对齐和 Loader 检查，移除 CPU 取指范围检查。综合布线通过，Fmax 24.840 MHz，27 MHz 时序未满足。CoreMark CRC 及 10004 组定向测试通过。建议保留 V3.1，详见 [实验记录](../EXPERIMENT.md)。尚未上板。

## 2026-12-19 串行总线地址命中实验

在无取指范围检查版关闭并行命中后，Fmax 为 24.247 MHz，回归通过。建议保留 V3.1 的并行命中。见 [实验记录](../EXPERIMENT.md)。

## 2026-12-19 指令 RAM 读写地址拆分

完全独立读写端口因器件不支持 DPB 而失败。改用 SDPB 分离写地址后布线为 23.397 MHz，回归通过。建议保留基线。见 [实验记录](../EXPERIMENT.md)。

## 2026-12-19 SDPB 与扁平 PC

组合实验达到 24.155 MHz，较 SDPB 基线提升 0.758 MHz。CoreMark 和定向回归通过，27 MHz 约束尚未满足。见 [实验记录](../EXPERIMENT.md)。

## 2026-12-19 V4 资源优化实验

基于 `4706f43` 分别测试五项措施。全部 CoreMark CRC 通过，均为 269334 拍。PC 加法复用节省最多资源，Loader 局部化的频率损失较小。详情见 [V4 实验报告](v4_reports/v4_resource_studies.md)。未合入 master，未上板。

## 2026-12-19 V4 组合实验

后四项与五项全开均通过 CoreMark 和定向回归。后四项资源与频率取舍更好，详见 [组合报告](v4_reports/v4_combination_studies.md)。尚未合入 master，未上板。

## 2026-12-19 V4 PC 加法复用与共享进位

组合通过布线、CoreMark 和定向测试，Fmax 23.670 MHz。详见 [组合报告](v4_reports/v4_pcadd_carry.md)。

## 2026-12-19 V4.2

默认启用 PC 加法复用与共享进位。实验布线 Fmax 23.670 MHz，1971 LUT、1181 FF、341 ALU。正式构建回归结果见 [V4.2 报告](v4_reports/official_v42.md)。

## 2026-12-19 V4.2.1

默认启用共享 MEM 旁路选择。实验参考 Fmax 24.776 MHz，CPU 1320 LUT、整机 1966 LUT。见 [版本报告](v4_reports/official_v421.md) 和 [下一轮优化](architecture_reports/v421_next_optimizations.md)。

## 2026-12-19 V4.2.2

取指最大未完成请求数设为 2，合并 MEM 写回选择，保留响应 FIFO。正式布线 Fmax 24.500 MHz，整机 1925 LUT，CoreMark CRC 通过。见 [V4.2.2 报告](v4_reports/official_v422.md)。

## 2026-12-19 V4.4.1

正式 area 版本收紧 CPU 分组至 R[2:19]C[5:31]，增加两条 36 ns 最大时延约束。正式布线 Fmax 27.116 MHz，ADB 约束 slack −0.201 ns。见 [V4.4.1 报告](v4_reports/official_v441.md)。

2026-12-19 V4.4.1 补入紧凑 JTAG，正式布线 Fmax 27.418 MHz，CoreMark CRC 和 USER1/USER2 定向仿真通过。ADB 36 ns 约束 slack −0.471 ns。见 [报告](v4_reports/official_v441.md)。

## 2026-12-20 V4.5.2 板级验证

GW1NSR-4C SRAM 校验成功，USER1 固件回读和 USER2 状态通过。CoreMark CRC 和 Dhrystone 50000 次自检通过。未写 Flash。见 [板测记录](v4_reports/board_v452.md)。

## 2026-12-21 V4.5.3

正式固件启用 GP 链接松弛。Dhrystone 100 次 40517 拍，CoreMark 269322 拍。布线 Fmax 27.064 MHz。详见 docs/v4_reports/official_v453.md。尚未上板。
