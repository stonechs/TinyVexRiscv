# AsicNano V6.0.39 固定 186 CLS 的 27 MHz 时序实验

2026-12-30，实验分支 `exp/asic6039-pc27`，基线为本地 AsicNano 的 [V6.0.39](asic_v6.0.39.md)（`734cec52fd0ca40f8e469fe7668a141da42a61a1`）。目标是仅用可验证的 PC 取址例外和布线选项达到 27 MHz。

**27 MHz 未通过。** 默认两项例外使建立违例从 7 个降至 4 个。调整布线扇出后最少仍有 2 个。设置 route_maxfan 为 6 后，最高通过的测试点为 25.75 MHz。默认布线参数在 25.62 MHz 通过，但时钟最差余量从 +0.189 ns 降至 +0.012 ns，本轮只做时序诊断时曾建议保留旧版。后续已合入 [V6.0.40](asic_v6.0.40.md)，默认仍按 25.62 MHz 验收。

## 固定条件与结果

Tang Nano 4K，GW1NSR-LV4CQN48PC6/I5，Gowin Education 1.9.11.03，PC13，IRQ 关闭，place 2 / route 1。核对生成 RTL、寄存器堆初始化、CST、去头部注释的 VO 及位置记录。749 个固定实例和随 LUT 放置的 MUX 位置均保持一致。每行重新布线，改变 SDC 也可能改变走线，不能把 Fmax 差值全部归因于逻辑例外。

| 约束 | 目标 MHz | Gowin Fmax MHz | 高扇出表 sys_clk 最差余量 ns | 建立 TNS ns | 建立 / 保持违例 |
|---|---:|---:|---:|---:|---:|
| 正式版 | 27 | 26.161 | −1.231 | −3.341 | 7 / 0 |
| A，仅 pick | 27 | 26.715 | −1.378 | −2.708 | 4 / 0 |
| B，仅外设反馈 | 27 | 26.366 | −1.117 | −2.490 | 5 / 0 |
| A+B，实验默认 | 27 | 26.953 | −1.373 | −2.526 | 4 / 0 |
| A+B，route_maxfan 9 | 27 | 27.049 | −0.770 | −0.890 | 2 / 0 |
| A+B+C | 27 | 26.996 | −1.117 | −1.728 | 4 / 0 |
| A+B+C，route_maxfan 6 | 27 | 27.108 | −0.897 | −1.148 | 2 / 0 |
| A+B | 26.50 | 26.527 | −0.559 | −0.559 | 1 / 0 |
| A+B，route_maxfan 6 | 26.00 | 26.504 | −0.196 | −0.196 | 1 / 0 |
| A+B，route_maxfan 6 | 25.80 | 26.216 | −0.040 | −0.040 | 1 / 0 |
| A+B，route_maxfan 6 | 25.75 | 26.016 | +0.049 | 0 | 0 / 0 |
| A+B | 25.80 | 27.024 | −0.270 | −0.270 | 1 / 0 |
| A+B | 25.63 | 26.329 | −0.384 | −0.384 | 1 / 0 |
| 正式版 | 25.62 | 26.038 | +0.189 | 0 | 0 / 0 |
| A+B，实验默认 | 25.62 | 26.382 | +0.012 | 0 | 0 / 0 |

固定 route_maxfan 为 6 时，25.75 MHz 通过，25.76 MHz 有 1 个建立违例，最差余量 −0.015 ns。默认布线参数下 A+B 通过的最高实测点是 25.62 MHz。25.63、25.64、25.65、25.66、25.68、25.70、25.75、25.80、25.85、25.90、25.95、26.00、26.05、26.15、26.50、27.00 MHz 都出现建立违例。A+B+C 在 25.62 MHz 仍有一个建立违例（−0.045 ns），仅供对照。各频点独立布线，未测点不能按余量插值。

## 如何判定

- [约束生成器](../../script/asic/state6_timing.py)从网表重新查找引脚，最终布线后再生成并核对 SDC、实际激活的规则、时钟沿、例外预算与违例端点。新规则只影响到 IRAM AD、PC 基址 D 的建立检查。保留保持检查、真实寄存器写回、MUX 选择、IRAM 使能及取指到译码的半周期检查。
- A 从状态位 0 启动，只经过 9 个 PC 增量 MUX 的 I0 数据脚。枚举指令位 [6,4,3,2] 的 16 种组合。普通情况下在 PC 槽内逐脚验证输入与状态位 0 无关。间接跳转类 1001 另查 EX 的 000100 转入重定向 MEM 的 000011，再把相应 MUX 输出视作任意值，核对它不能影响取指地址。依赖该架构在 EX 到 MEM 期间保持指令的约定。
- B 只选同时连接寄存器堆写回和地址逻辑、且在 PC 槽内不可能影响地址的外设寄存器。本版命中 Timer 的 28 个计数位及一个读选择信号。GPIO 没有对应路径，不生成 GPIO 例外。
- C 沿用 A 的判据检查另 6 个 I1 数据脚，仅在 `--pc-rules offsets` 下打开。三个选项均不依赖固定的 MUX 序号。变异测试覆盖实例改名、数据门控失效、JALR 旁路、重定向状态改变和 Timer 接入真实 PC 路径。
- A+B 的 27 MHz 首条详细路径为状态位 0 经 pcAdd、upperFill、wideMux_49/I1、wideMux_50/I1 和进位链到 IRAM AD[10]，余量 −0.032 ns。C 处理这类数据脚后首条变为状态位 5 经取指使能、im、pick 和加法器到 IRAM，涉及 EX 转 MEM，保留检查。
- 27 MHz 的 A+B 高扇出表中 useA 为 −1.373 ns。调整 route_maxfan 为 9 后首条详细路径为 +0.034 ns，但总建立负余量仍有 −0.890 ns。默认详细表未列出这两个违例的完整起终点。不能据此认定是同一条假路径，也不能仅凭 Fmax 或前 25 条路径签收。未整体屏蔽 useA 或状态位路径。

## 资源与回归

| CPU / 整机 | V6.0.39 | 实验默认 |
|---|---:|---:|
| CLS | 186 / 328 | 186 / 328 |
| LUT | 303 / 516 | 303 / 516 |
| FF | 49 / 177 | 49 / 177 |
| ALU | 32 / 67 | 32 / 67 |
| MUX | 98 / 122 | 98 / 122 |
| LUT + ALU + MUX | 433 / 705 | 433 / 705 |
| DSP | 0 / 0 | 0 / 0 |
| BSRAM | 2 / 8 | 2 / 8 |

CPU 按位置审计估算，独占 168 个 CLS，另共享 18 个。整机取布线报告。RTL 仿真跑分 JSON 和三库 Yosys + ABC 评估 JSON 均与正式版逐字节相同。

| 短测 | 周期 | 退休指令 | 每 MHz | 25.62 MHz 折算 | 报告 Fmax 折算，正式版 → 实验 |
|---|---:|---:|---:|---:|---:|
| CoreMark Zmmul -O3 | 700598 | 250881 | 1.427352 | 36.57 | 37.17 → 37.66 |
| Dhrystone 100 次，DMIPS | 73826 | 36213 | 0.770937 | 19.75 | 20.07 → 20.34 |

在通过的 25.75 MHz 频点，短测折算为 36.75 CoreMark、19.85 DMIPS。Fmax 列按通过构建的报告值 26.038 和 26.382 MHz 换算，仅供比较。板级 PLL 仍为 27 MHz，未做带延时仿真或上板验证。未将任何位流作为 27 MHz 交付件。

| 工艺 | 寄存器堆单列，CPU / 整机 GE | 寄存器堆展开，CPU / 整机 GE |
|---|---:|---:|
| Nangate45 | 1635 / 3236 | 15300 / 16902 |
| SAED32 RVT SS | 1504 / 2945 | 11229 / 12676 |
| SKY130 HD | 1699 / 3267 | 15563 / 17134 |

两种口径都排除 6 个 SP、GW_JTAG、PLLVR。寄存器堆单列时不含 32×32 RF。

默认构建通过乘移、分支、访存、PMB、加载器、JTAG、PC13 和时序脚本变异测试。反馈控制覆盖 10 个状态、29 个转移。布线后功能仿真通过反馈与写回 1094 次、跳转 6 次、访存 35 次、立即数 2048 次和 IRAM 取指 100 次检查。其他布线候选只核对映射与静态时序。

## 复现与归档

在实验工作树根目录执行 [V6.0.39 回归命令](asic_v6.0.39.md#验证与复现)。完整构建和独立固定布局复跑的 25.62 MHz 二进制位流 SHA256 均为 `d13fdcd55ea6536a60423410892b0a178743480ad2ba4c24ee542fb98f8af3bb`。25.75 MHz 两次独立布线的二进制位流 SHA256 均为 `a65747564dab812720dd7ccc7e31e05783ebf1a3a7e075601398ac669cb711ce`。默认 27 MHz 两次独立布线的二进制位流 SHA256 均为 `a85ab6e36c38f97652b246e4d03b2e580793564a5f1dc8d3594b5413d9b0fff3`。

以下每个试验使用新目录。27 MHz 的命令有意保留验收门槛，生成报告后应返回非零并显示 `Timing failed`。单项对照可改用 `--pc-rules pick` 或 `--pc-rules peripherals`。

```powershell
$out = 'build/asic_v6039_soc'
python -B script/asic/route_state6.py $out build/recheck25 --mhz 25.62
python -B script/asic/route_state6.py $out build/recheck_best --mhz 25.75 --route-maxfan 6
python -B script/asic/route_state6.py $out build/recheck27 --mhz 27
python -B script/asic/route_state6.py $out build/recheck27fan9 --mhz 27 --route-maxfan 9
python -B script/asic/route_state6.py $out build/recheck27fan6 --mhz 27 --pc-rules offsets --route-maxfan 6
```

本地记录保留在 `build/asic_v6039_soc`、`build/verifybest`、`build/verify27`、`build/rt1_9_ab27`、`build/rt1_6_abc27` 的 `impl/pnr/MuraxV4.tr`。实验提交为 `c7ae83a8`、`122ffa6f` 和 `40b5464b`。下文的本地路径均相对于实验工作树。

## 追加核查两组 27 MHz 报告中的 useA

2026-12-30，以本实验分支 `c7ae83a8` 的 A+B（route_maxfan 9）及 A+B+C（route_maxfan 6）为输入。仅在实验构建目录追加诊断约束和仿真激励，没有修改 RTL 或默认 SDC。CPU / 整机仍为 186 / 328 CLS。

**不能把两个违例认定为两条经过 useA 的假路径。** Gowin 的端点汇总、网络最差余量和具体路径是三种不同的统计。两份布线分别有两个建立违例。扇出参数为 9 时，useA 的最差余量与 sys_clk 最差余量还有 0.038 ns 的差别。参数为 6 时两者相同，也没有给出第二个端点的身份。两份报告均未列出这两个负余量端点的完整起终点。不能由 TNS 相减倒推出路径。

| 27 MHz 原始报告 | A+B，扇出 9 | A+B+C，扇出 6 |
|---|---:|---:|
| sys_clk 最差余量，ns | −0.770 | −0.897 |
| useA 网络最差余量，ns | −0.732 | −0.897 |
| 建立 TNS，ns | −0.890 | −1.148 |
| 建立 / 保持违例 | 2 / 0 | 2 / 0 |

### 同布线逐组检查

在每组原 SDC 后单独追加 `set_multicycle_path 1 -setup` 分组，只对原来按单周期检查的路径使用，检查 Gowin 例外表中实际的 Setup Relationship。这里 1 保留原来的沿关系。各列分别比对自己的原始二进制位流和从 `(DELAYFILE` 开始的 SDF 正文。下表分组匹配，原 TNS 和违例数也未改变。排除所有改变走线的对照。表中是每组报告的首条建立余量，单位 ns。

| 分组 | 预算 | 扇出 9 | 扇出 6 |
|---|---:|---:|---:|
| 状态 Q 经 useA/I0 到 PC D 或 IRAM AD | 18.518 | +1.896 | +2.091 |
| 状态 Q 经 useA/I1 到同一目的组 | 18.518 | +2.055 | +1.874 |
| 全部状态 Q 到同一目的组，含其他支路 | 18.518 | +0.034 | +0.074 |
| IRAM DO 经 useA 到 PC D 或 IRAM AD | 37.037 | +12.442 | +12.289 |
| RF DO 经 useA 到状态 D | 37.037 | +9.240 | +9.450 |
| 状态 Q 经 useA 到状态 D | 37.037 | +12.969 | +13.343 |
| 状态 Q 或 RF DO 经 useA 到流水、数据 RAM 和外设组 | 37.037 | +13.759 | +13.704 |

I2 没有状态 Q 到取址端的报告路径。I3 已由 V6.0.39 的 EX 门控例外处理。原有 IRAM DO 到 EX 组和 RF DO 到取址组沿用 1.5 周期，原报告中两组最差建立余量分别为 +15.856 / +16.420 ns 和 +31.912 / +31.543 ns。这些数覆盖整组。没有把 1.5 周期例外改写成单周期。

状态 Q 到取址的最慢详细路径经过取指使能、rs、im、pick 和进位链到 IRAM AD[12]。扇出 9 对应状态位 5，扇出 6 对应状态位 2。两条都没有经过 useA。汇总中的负余量在上述逐组路径中没有复现，原因尚未证实。即使诊断性地对扇出 6 的整个 useA/F 到取址组忽略建立检查，保持位流和 SDF 不变，原 TNS 仍为 −1.148 ns，仍有两个建立违例。该诊断例外不进入设计。

### 哪些路径在功能上可达

[操作数选择](../../src/fazy/scala/FazyDatapath.scala#L182)在 PC 槽用 useA 选 JALR 的 RS1。[状态机](../../src/fazy/scala/FazyDatapath.scala#L331)用状态位 5 标识串行执行，用位 2 标识 EX 入口。在 JALR 的 EX 到 MEM 转换中，状态 000100 → 000011，位 0 上升、位 2 下降。useA 所在 LUT 的 INIT 为 0x8F88。实测其 I3..I0 从 0000 变成 0011，在 I3、I2 均为 0 时，输出是 I0 与 I1 的逻辑与。这两个输入都参与真实的 JALR 地址计算。

以 [routed_pc_tb.v](../../tests/asic/routed_pc_tb.v) 为基础，分别设置 `ori x5,x0,63` 或 `ori x5,x0,2047`，接 `jalr x5,1(x5)`。在两个原始 VO 上做 Icarus 功能仿真。沿用测试平台模拟同步 IRAM 输出，观察实际 IRAM 的 CE、AD 和 RF 写入。取址前分别短暂强制拉低 useA 或仅拉低 gowinLut_91 的输出，采样下降沿前释放并验证地址恢复。两例链接写回值均为 8。

| 布线与目标端 | 正常 MEM 取址 | 仅清 ALU 左输入 bit 2 | 清 useA |
|---|---:|---:|---:|
| 扇出 9，IRAM AD[7] | 0x0040 | 0x003C | 0x0000 |
| 扇出 6，IRAM AD[12] | 0x0800 | 0x07FC | 0x0000 |

因此 useA 经 gowinLut_91、wideMux_35 和 addSubBit_2 传到高位地址的进位影响真实存在。功能仿真证明数据可传播，没有测量实际传播时间，也没有证明两个汇总负余量属于这两条路径。

在串行乘移指令退出时，位 5 到 useA/I1 的取址支路可以单独区分。保持指令的主操作码为 0x13 或 0x33。在 PC 槽令位 5 和位 2 为 0，将 useA 视为任意输入，用 `state6_timing.Net.trace` 检查 11 个 PC D 和四个 RAM 的 56 个 AD 引脚，两类操作码下均无一个依赖 useA。相同条件下 0x67 仍有 55 个可能依赖的引脚。该结论局限于指令保持且没有重定向的串行退出，不适用于位 2 触发的 JALR，也不适用于所有位 5 的路径。扇出 9 的位 5 经 I1 路径余量为 +2.055 ns，无法解释汇总负余量。

### 复查入口

原始目录为 `build/rt1_9_ab27` 和 `build/rt1_6_abc27`。追加分组的目录前缀分别为 `build/u9_` 和 `build/u6_`，后缀依次为 `inputs`、`filepc`、`fileiaddr`、`filerfD`、`filestateD`、`fileregs`。每份 `impl/pnr/MuraxV4.tr` 的 3.7 节列出分组，3.8 节列出实际激活的 SDC。以下为该网表的 I0 分组示例，I1 对照只更换输入脚。

```tcl
set_multicycle_path 1 -setup -from [get_pins {murax/system_cpu/execute_FazyShift_state_*/Q}] -through [get_pins {murax/system_cpu/execute_FazySrc_useA_s0/I0}] -to [get_pins {murax/system_instructionRam/ram_ram_*/AD* murax/system_cpu/FazyFetch_base*/D}]
```

本地复查仿真使用 `pwsh -File build/test_useA.ps1`，激励保存在 `build/test_useA7.v` 与 `build/test_useA12.v`。诊断产物仅保留在实验目录。未做 SDF 回标或上板测试。27 MHz 继续按未通过处理。

## SDF 重建与 AD3 违例定位

2026-12-30，基线 `122ffa6f`。本节补齐上次未定位的端点。保持两份 27 MHz 原布线，CPU / 整机 186 / 328 CLS，未改变产品 RTL、默认 SDC、CST 或 PLL。目标是核查功能可达性，没有发布新版本。

**两条都是特定于 RF 第二读口 DO[4] 到指令 RAM AD[3] 的功能假路径。** 它们共享起点，是两个不同的取址端点。Gowin 确实对这两个物理端点给出了负余量。不能因此排除整个 useA 网络，也不能仅据此验收 27 MHz。

### 起点和终点

起点均为 `murax/system_cpu/RegFilePlugin_regFile_RegFilePlugin_regFile_0_0_s0/DO[4]`，即 RS2[4]。上升沿从 CLKB 发出，下降沿采样。两组均使用 18.518 ns 建立关系，到达要求为 18.381 ns。

| 布线 | 主要控制支路 | 取址终点 | 物理位置 | 到达 ns | 建立余量 ns |
|---|---|---|---|---:|---:|
| A+B，扇出 9 | left | ram_ram_1/AD[3] | R11C3[0][A] | 19.151 | −0.770 |
| A+B，扇出 9 | left | ram_ram_0/AD[3] | R11C6[0][A] | 18.501 | −0.121 |
| A+B+C，扇出 6 | useA | ram_ram_1/AD[3] | R11C3[0][A] | 19.277 | −0.897 |
| A+B+C，扇出 6 | useA | ram_ram_0/AD[3] | R11C6[0][A] | 18.633 | −0.252 |

原始建立 TNS 分别为 −0.890 和 −1.148 ns，与各行显示值之和均相差 0.001 ns，符合报告舍入精度。另两个地址端点 ram_ram_3、ram_ram_2 的余量分别为 +0.210、+0.876 ns（扇出 9）和 +0.083、+0.749 ns（扇出 6）。

按 [操作数选择](../../src/fazy/scala/FazyDatapath.scala#L182) 追踪，RS2[4] 参与移位方向判断。两组都经过 left_s2。扇出 9 经 left_s1、left_s0 进入 gowinLut_91/I2，扇出 6 经 useA_s6、useA_s0 进入 gowinLut_91/I0。之后共享 wideMux_35、addSubBit_2/SUM、system_ramBus_cmd_payload_address_2_s0/F。CPU 使用字节地址，32 位指令按字对齐，4 个 8 位 SP 的 AD[3] 对应地址 bit 2。

### 为什么上次没有找到

SDF 的 INTERCONNECT 只列出共享地址 bit 2 的 6 个负载，分别是两个数据 RAM、四个指令 RAM。Gowin 详细 STA 的该网扇出为 10。只按逻辑 RAM 的 AD[3] 匹配无法独立列出额外的 4 个逻辑区检查。两者都使用相同的逻辑端点名，但 SP 的建立时间为 0.043 ns，逻辑区检查为 0.400 ns，最后一段布线延时也不同。仅凭 SDF 无法重建这 4 个检查的最终物理连线。

对两个原始 SDC 分别只追加以下单周期分组。刻意不写 `-to`，让 Gowin 按公共地址节点列出所有剩余端点。该命令没有放宽预算。

```tcl
set_multicycle_path 1 -setup -from [get_pins {murax/system_cpu/RegFilePlugin_regFile_RegFilePlugin_regFile_0_0_s0/DO[4]}] -through [get_pins {murax/system_ramBus_cmd_payload_address_2_s0/F}]
```

两组的 BIN、去生成时间的 VO 与 SDF、建立 TNS 和端点数都与各自原版相同。报告 3.7 节 `Timing Path Constraint[5]` 直接给出上表四个负余量。核对每组原始最差 25 条普通建立路径，用 SDF 最大延时逐段累加与 Gowin 数据路径对照，最大绝对差 0.031 / 0.043 ns。用 SDF 算至公共地址 LUT，再代入 STA 的最后一段物理布线和要求时间，四条负路径分别重建为 −0.783、−0.133、−0.910、−0.265 ns，最大差 0.013 ns。最终结论采用 Gowin 原始精度的分组报告。

### 功能判定和边界

- CPU 执行普通 EX 或乘移迭代时，RS2[4] 可以影响 ALU，但四块指令 RAM 的 CE 均为 0，取指结果保持。
- 取指槽内，令状态位 5、2 均为 0，其他指令位和数据位保持自由，网表依赖分析证明 RS2[4] 不能影响地址 bit 2。JALR 仍须使用 RS1 和立即数。之前强制改变整个 useA 的仿真有效，不能用本结论覆盖那条真实路径。
- 加载器接管时，地址来自加载器。两组各检查 loader、state[5]、state[2] 的 8 种组合，均满足 IRAM 禁读或地址独立于 RS2[4]。
- 在原始布线 VO 上复用真实四块 SP 的启动测试。每组 100 次取指时分别把 RS2[4] 置 0、1，地址 bit 2 不变。另 100 次禁读时在下降沿扰动共享地址 bit 2，IRAM 输出保持。两份仿真均有 48 次 x28 写入检查。仿真为功能级，未做 SDF 回标、异步毛刺或实板验证。

诊断分组不能作为交付约束。共享地址节点还驱动数据 RAM。直接把经过此节点的路径改成两拍会改变布线，且可能放宽数据 RAM 检查。对照 `u9_aux3` 和 `u6_aux3` 分别仍有 2、3 个建立违例，位流及 SDF 均已变化，不能用于证明原布线过时序。正式版和实验默认约束都没有加入这一改法。

### 复现

对原版 `build/rt1_9_ab27` 和 `build/rt1_6_abc27` 各取新目录，只复制 rtl、顶层 Verilog、寄存器堆初始化、工程文件和 build_gowin.tcl。在 rtl/murax_tangnano4k_jtag.sdc 末尾追加上面的分组，分别运行 `gw_sh.exe build_gowin.tcl`。本地对应探针目录为 `build/u9_r4a` 和 `build/u6_r4a`。

```powershell
python -B tests/asic/iram_ad3_audit.py build/rt1_9_ab27 build/u9_r4a
python -B tests/asic/iram_ad3_audit.py build/rt1_6_abc27 build/u6_r4a
```

[审计脚本](../../tests/asic/iram_ad3_audit.py) 只适用于这两组冻结网表。将第二组探针换为已改变走线的 `build/u6_aux3`，会按预期拒绝。仿真沿用 [test_shift.ps1](../../script/asic/test_shift.ps1) 中的工具和环境变量，在各原版构建目录下执行，`$root` 指向实验工作树。

```powershell
& "$suite/bin/iverilog.exe" -g2012 -DSYNTHESIS -s iram_ad3_tb -o ad3.vvp impl/pnr/MuraxV4.vo "$ide/simlib/gw1n/prim_sim.v" "$root/tests/asic/routed_iram_tb.v" "$root/tests/asic/iram_ad3_tb.v" gw_jtag.v
& "$suite/bin/vvp.exe" ad3.vvp
```
