# AsicNano V6.0.39 分阶段时序约束与验证报告

2026-12-30，正式分支 `AsicNano` 合入时序实验 `7d974a28`。以 [V6.0.38](asic_v6.0.38.md) 的 `c28e2ac8` 为基线，默认 PC13、IRQ 关闭的构建从参考网表生成 25.62 MHz 约束。保留 RTL、寄存器堆初始化、CST 和板级 PLL。

## 结果

Tang Nano 4K，GW1NSR-LV4CQN48PC6/I5，Gowin Education 1.9.11.03，PC13、IRQ 关闭、32 位计时器，place 2 / route 1。对照数据来自实验分支 `exp/asic6038-sta`，各行均重新综合、布线。正式版默认构建复现了 25.62 MHz 结果。比较物理坐标和去时间戳的 VO，749 个固定实例以及随 LUT 放置的 MUX 位置不变。改 SDC 会影响布线，不能将余量差完全归因于排除假路径。

| 约束方案 | sys_clk MHz | Gowin HTML Fmax MHz | 高扇出表 sys_clk 最差余量 ns | 首条详细建立余量 ns | 建立 / 保持违例 |
|---|---:|---:|---:|---:|---:|
| V6.0.38 | 25.00 | 25.917 | +0.180 | +0.708 | 0 / 0 |
| 移除原串行例外 | 25.00 | 23.492 | −1.283 | −1.283 | 17 / 0 |
| 重构后 | 25.00 | 25.845 | +0.086 | +0.654 | 0 / 0 |
| V6.0.38 | 25.60 | 26.105 | −0.119 | +0.378 | 1 / 0 |
| 重构后 | 25.60 | 26.038 | +0.008 | +0.328 | 0 / 0 |
| V6.0.38 | 25.62 | 25.797 | −0.253 | +0.134 | 1 / 0 |
| 重构但保留 useA 的 EX 支路 | 25.62 | 25.977 | −0.006 | +0.269 | 1 / 0 |
| **重构后** | **25.62** | **26.038** | **+0.189** | **+0.313** | **0 / 0** |
| 重构后 | 25.63 | 26.122 | −0.002 | +0.368 | 1 / 0 |
| 重构后 | 25.65 | 26.748 | −0.078 | +0.800 | 1 / 0 |
| 重构后 | 26.00 | 25.765 | −0.619 | −0.174 | 2 / 0 |
| 重构后 | 27.00 | 26.161 | −1.231 | −0.594 | 7 / 0 |

本轮最终规则通过的最高测试点为 25.62 MHz。保持首条余量 +0.708 ns。还试了 25.64、25.70、25.72、25.75、25.80、25.84、25.90、26.20、26.50 MHz，均有建立违例。不同频率重新布线，结果不保证单调。25.62 MHz 的首条详细建立路径从状态位 0 到 IRAM AD[10]，仍按 19.516 ns 半周期检查。正式构建 `build/asic_v6039_soc`、实验候选 `build/pin3` 和独立重建 `build/verify25.62` 的二进制位流 SHA256 均为 `592B2461AD96C929728A42CEA25B0946D11DD8BF22C24D3C37DBBCC803B2CCB8`。

## 约束与适用范围

[默认构建](../../script/asic/build.ps1)保留两次布局布线。第一轮使用 V6.0.38 的 25 MHz 参考配置，核对参考网表和坐标指纹。第二轮在[紧凑布局](../../script/asic/compact_state6.py)上应用从参考网表推导的约束，布线后再次从最终网表生成规则，比较 SDC 和实际激活的约束，检查时钟沿、预算和违例端点。参考布局仍然锁定特定器件和映射，独立时序检查可以复用到兼容的网表。

[生成和审计脚本](../../script/asic/state6_timing.py)按映射后网表解析同步端点、LUT 真值表、专用 MUX 及加法进位，重新查找例外引脚。通用时序检查不比较整份网表哈希。独立的[固定布局构建](../../script/asic/route_state6.py)核对输入和实际位置。若改变架构、指令存储器接口、状态编码或时钟关系，仍须重审。新 RTL 如果改变物理实例，旧的紧凑布局也需要另行适配。

- 保留上升沿到上升沿的整周期检查，保留 MEM 到 RF 写口、下一 PC、IRAM 地址与使能，以及取指到译码和 RF 读地址的半周期检查。沿用板级 JTAG 跨时钟例外和原数据 RAM DO 到 IRAM AD 的 34.5 ns 限制。
- 三组多周期采用 setup 2、hold 1。25.62 MHz 实际报告中的建立关系为 58.548 ns，保持关系为 −19.516 ns。IRAM DO 到 EX 结果和总线端点、RF DO 到取指地址和 PC、PC 基址到六位状态 D 均在 1.5 周期后使用。PC 槽内状态 D 只能是空闲或 EX，取决于取指响应有效位。RF 在发射上升沿读取，紧随的下降沿 EX 禁止 CPU 取指。加载器模式下另查地址只来自加载器。未采用 atto 的 RF DO 到 RF DI 例外，该设计未报告对应路径。
- 仅排除到 IRAM AD 或 PC 基址 D 的特定建立路径。脚本发现两处在 PC 槽内输出恒零的串行输入，且检查 PMB 的 readPending、mmioRead 不能经写回反馈影响取指地址。真实写回、移位反馈、PC 选择和保持检查均保留。
- `useA` 控制 ALU 是否取 RS1。对当前网表的 I3 输入，指令 bit 2 为 1 时，输入本身恒零，涵盖 JALR。bit 2 为 0 时，在 PC 槽把 useA 当作完全自由的信号，对每个取指地址端点都没有影响。低两位的第二操作数与初始进位为零，加法不向 bit 2 进位。脚本按 Gowin ALU_MODE=2 的真值传播，包含该进位。只排除状态 Q 经过这一已证明的输入到取指地址的建立路径。
- 25.62 MHz 中间版与 25.63 MHz 最终版的高扇出表都列出 useA 负余量。Gowin 默认详细表没有给出相应的负余量端点。在中间版上用单周期分组单独列出状态经 useA 到取指地址的路径，位流、SDF 不变，报告最差 +3.051 ns。不能将原来的 −0.006 ns 直接归因于 I3，更不能把最终 −0.002 ns 当作已证明的假路径。未豁免这些违例。这里的逻辑证明基于同步采样，未验证异步毛刺。

## 资源、跑分和验证

| CPU / 整机 | V6.0.38 | V6.0.39 |
|---|---:|---:|
| CLS | 186 / 328 | 186 / 328 |
| LUT | 303 / 516 | 303 / 516 |
| FF | 49 / 177 | 49 / 177 |
| ALU | 32 / 67 | 32 / 67 |
| MUX | 98 / 122 | 98 / 122 |
| LUT + ALU + MUX | 433 / 705 | 433 / 705 |
| DSP | 0 / 0 | 0 / 0 |
| BSRAM | 2 / 8 | 2 / 8 |

CPU 为位置审计估算，含 168 个独占和 18 个共享 CLS，整机取布线报告。RTL 短测的结果 JSON 与基线相同。CoreMark Zmmul -O3 为 700598 周期，1.427352/MHz，Dhrystone 100 次为 73826 周期，0.770937 DMIPS/MHz。按 25.62 MHz 折算为 36.57 CoreMark、19.75 DMIPS。

同一 RTL 重跑三套 Yosys + ABC 面积评估，全部 area.json 与基线相同。以下为整数 GE，排除 6 个 SP、GW_JTAG 和 PLLVR。

| 标准单元库 | RF 单列 CPU / 整机 | RF 展开 CPU / 整机 |
|---|---:|---:|
| Nangate45 | 1635 / 3236 | 15300 / 16902 |
| SAED32 RVT SS | 1504 / 2945 | 11229 / 12676 |
| SKY130 HD | 1699 / 3267 | 15563 / 17134 |

## 验证与复现

按[环境说明](../environment.md)在工作树根目录执行。使用新的构建目录。显式指定 `-Ff50 state6` 时仅构建未压缩的 25 MHz 对照版。

```powershell
./script/asic/build.ps1 -SkipArea
./script/asic/firmware.ps1 -CoreMarkO3
$out = 'build/asic_v6039_soc'
$env:MAKEFLAGS = 'VM_PARALLEL_BUILDS=0'
python -B script/asic/benchmark.py $out --coremark-o3
./script/asic/test_shift.ps1 -Design $out
./script/asic/test_pc_width.ps1 -PcWidth 13 -Design $out
python -B tests/asic/feedback_guard.py
python -B script/asic/state6_timing.py check $out --mhz 25.62
python -B tests/asic/state6_timing_test.py $out
foreach ($lib in 'nangate45','saed32','sky130') {
  python -B script/asic/nangate45.py $out --tech $lib
}
```

单独检查约束可运行 `python -B script/asic/state6_timing.py emit $out --mhz 25.62`。扫频可运行 `python -B script/asic/route_state6.py $out build/asic_v6039_check25.63 --mhz 25.63`。每次应选择新目录，时序不通过时脚本保留报告并返回非零退出码。

正式版重新运行全部回归，乘移、分支、访存、PMB、加载器、JTAG、PC13、反馈控制和网表变异检查通过。反馈控制覆盖 10 个状态和 29 个转移。五项布线后功能仿真通过，包括反馈和寄存器堆写入 1094 次检查、跳转 6 次写回、访存 35 次写回、立即数 2048 次写回、实际 IRAM 取指 100 次。

正式构建的 RTL、SDC、位置审计 CSV、时序路径及二进制位流与实验版逐字节一致。VO 和 SDF 在移除生成时间注释后也一致。用同一参考布局运行 `python -B script/asic/compact_state6.py build/asic_v6039_soc_guide build/asic_v6039_control25 --stage C`，不传 `--timing-mhz`，得到与 V6.0.38 相同的 25 MHz 约束、位置、时序路径及二进制位流。

以正式版为输入复测 25.63 MHz 和 27 MHz，分别有 1 个和 7 个建立违例。脚本均按预期拒绝，两个频点的位流分别与实验工作树中的相应候选一致。板级 PLL 仍为 27 MHz，未进行带延时仿真或实板验证。
