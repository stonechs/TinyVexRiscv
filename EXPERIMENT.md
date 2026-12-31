# AsicNano V6.0.39 固定 186 CLS 的 27 MHz 时序实验

2026-12-30，实验分支 `exp/asic6039-pc27`，基线为本地 AsicNano 的 [V6.0.39](docs/asic_reports/asic_v6.0.39.md)（`734cec52fd0ca40f8e469fe7668a141da42a61a1`）。目标是仅用可验证的 PC 取址例外和布线选项达到 27 MHz。

**27 MHz 未通过。** 默认两项例外使建立违例从 7 个降至 4 个。调整布线扇出后最少仍有 2 个。设置 route_maxfan 为 6 后，最高通过的测试点为 25.75 MHz。默认布线参数在 25.62 MHz 通过，但时钟最差余量从 +0.189 ns 降至 +0.012 ns，建议保留正式版。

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

- [约束生成器](script/asic/state6_timing.py)从网表重新查找引脚，最终布线后再生成并核对 SDC、实际激活的规则、时钟沿、例外预算与违例端点。新规则只影响到 IRAM AD、PC 基址 D 的建立检查。保留保持检查、真实寄存器写回、MUX 选择、IRAM 使能及取指到译码的半周期检查。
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

在本实验工作树根目录执行 [V6.0.39 回归命令](docs/asic_reports/asic_v6.0.39.md#验证与复现)。完整构建和独立固定布局复跑的 25.62 MHz 二进制位流 SHA256 均为 `d13fdcd55ea6536a60423410892b0a178743480ad2ba4c24ee542fb98f8af3bb`。25.75 MHz 两次独立布线的二进制位流 SHA256 均为 `a65747564dab812720dd7ccc7e31e05783ebf1a3a7e075601398ac669cb711ce`。默认 27 MHz 两次独立布线的二进制位流 SHA256 均为 `a85ab6e36c38f97652b246e4d03b2e580793564a5f1dc8d3594b5413d9b0fff3`。

以下每个试验使用新目录。27 MHz 的命令有意保留验收门槛，生成报告后应返回非零并显示 `Timing failed`。单项对照可改用 `--pc-rules pick` 或 `--pc-rules peripherals`。

```powershell
$out = 'build/asic_v6039_soc'
python -B script/asic/route_state6.py $out build/recheck25 --mhz 25.62
python -B script/asic/route_state6.py $out build/recheck_best --mhz 25.75 --route-maxfan 6
python -B script/asic/route_state6.py $out build/recheck27 --mhz 27
python -B script/asic/route_state6.py $out build/recheck27fan9 --mhz 27 --route-maxfan 9
python -B script/asic/route_state6.py $out build/recheck27fan6 --mhz 27 --pc-rules offsets --route-maxfan 6
```

本地记录保留在 `build/asic_v6039_soc`、`build/verifybest`、`build/verify27`、`build/rt1_9_ab27`、`build/rt1_6_abc27` 的 `impl/pnr/MuraxV4.tr`。实验提交可用 `git log -1 --oneline -- script/asic/state6_timing.py` 查询。
