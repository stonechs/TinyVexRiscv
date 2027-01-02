# V6.1.9 RVI + IRQ 取指时序实验

2027-01-02 · Tang Nano 4K · GW1NSR-LV4CQN48PC6/I5 · Gowin Education 1.9.11.03

**本轮通过的最高约束为 26.3 MHz。** 完整重建后，Gowin HTML 报告 Fmax 26.907 MHz，建立和保持违例均为 0。最小裕量只有 0.010 ns。27 MHz 目标尚差 0.348 ns。现有 PLL 仍为 20 MHz，未上板。

## 基线与方法

实验分支 `exp/asic619-irq27` 从 `2fcde1a325d877ce841ff76d37d80eb79e78c525` 分出。使用正式工作树已有的 V6.1.9 PC13、Zmmul、无压缩、开启中断的板级工程 `build/asic_v619_irq_soc`。该工程包含工作树中的 20 MHz PLL 改动，仅靠上述提交不能重建该输入。对照采用[同一轮自动时序证明](asic_v6.1.9_autosta.md)。两组均使用 place 2、route 1。所有数据均为 FPGA 结果，未改变 ASIC 的综合输入。

假设是把乘移状态、PC 控制和两级取指地址选择靠近共享加法器，缩短上升沿到下降沿的连线。基线报告的首条路径从 state[5] 经 pcAdd、upperFill、操作数选择、共享加法器、中断地址选择、加载器选择到 IRAM bank 0 的 AD[12]。27 MHz 下只有 18.518 ns。固定原布局只换 RAM 位置，仍不能消除长距离的控制连线。

| 方案 | 约束 MHz | 报告 Fmax MHz | sys_clk 最差 ns | 首条建立 ns | 保持 ns | 违例端点 建立 / 保持 |
|---|---:|---:|---:|---:|---:|---:|
| 自动约束基线 | 27 | 22.104 | −4.890 | −4.101 | +0.596 | 55 / 0 |
| 固定逻辑，仅重排 RAM | 27 | 23.204 | −4.219 | −3.029 | +0.596 | 44 / 0 |
| 重排 RAM 后放开逻辑位置 | 27 | 23.713 | −3.648 | −2.566 | +0.558 | 26 / 0 |
| 将 PC 控制靠近加法器并成对放置两级地址选择 | 27 | 27.909 | −3.335 | +0.603 | +0.709 | 4 / 0 |
| 调整 RF 和指令 RAM 的相对位置 | 27 | 27.471 | −0.697 | +0.318 | +0.708 | 2 / 0 |
| 最终布局，27 MHz 复核 | 27 | 27.659 | −0.348 | +0.442 | +0.708 | 3 / 0 |
| 最终布局，26.5 MHz | 26.5 | 26.823 | −0.462 | +0.228 | +0.708 | 3 / 0 |
| 最终布局，26.4 MHz | 26.4 | 28.646 | −0.510 | +1.485 | +0.708 | 4 / 0 |
| **最终布局，26.3 MHz 完整重建** | **26.3** | **26.907** | **+0.010** | **+0.429** | **+0.708** | **0 / 0** |

最终布局将 state[5]、pcAdd 两级和 useA 集中在 R12C12。地址 bit 2 的中断选择及加载器选择放在 R9C20 同一个 CLS 的两个 LUT。IRAM bank 0 至 3 依次使用 BSRAM_R10 的 4、5、7、6 号位置。两块数据 RAM 使用 0、1，两块 RF 使用 3、2。

26.3 MHz 首条建立路径从 state[5] 经 fetchRamEnable、im、pick、位选择、加法器 bit 3 至 5、IRQ PC 选择及加载器选择，到 IRAM bank 2 AD[6]。数据延迟 18.557 ns，半周期预算 19.011 ns。useA 网裕量 +0.041 ns。27 MHz 同布局首条建立路径有 +0.442 ns，但 useA 网裕量为 −0.322 ns，仍有其他更差的端点。重新执行 27 MHz 构建时脚本按预期拒绝验收。

Gowin 的 HTML Fmax 和前 25 条路径没有覆盖所有违例。验收同时检查全局违例数、sys_clk 最差裕量和首条建立、保持路径。多轮 SDF 对照提示 32 扇出的 useA 与取指低位选择是瓶颈之一。SDF 相关性不能证明某条路径为假，本实验未新增豁免。改变约束可能改变路由，每一行均重新布线。

## 资源和功能

| 版本及层级 | LUT | 逻辑 FF | ALU | CLS | BSRAM | DSP |
|---|---:|---:|---:|---:|---:|---:|
| 原 CPU | 324 | 64 | 32 | 221 | 2 | 0 |
| 优化 CPU | 324 | 64 | 32 | 234 | 2 | 0 |
| 原整机 | 551 | 191 | 67 | 371 | 8 | 0 |
| 优化整机 | 551 | 191 | 67 | 371 | 8 | 0 |

整机另有 1 个 I/O FF。这里的 CPU 为整机内的 CPU 层级，包含共用 CLS。CPU 独占从 193 降到 180，与外围共用从 28 增到 54，合计增加 13。整机按 Gowin 报告统计。优化后从 DB 定位到 367 个 CLS，另有 4 个无法归属。

完整重建的 26.3 MHz 位流与仅重新布线的候选去注释后相同。SDC 对比自动约束基线只修改了系统时钟周期。通过阶段、取指和译码的联合证明回放、内部实例改名、过宽例外反例及 RF 发射破坏测试。无中断 RVI、RVC + IRQ 均被此布局的配置检查拒绝。

Icarus Verilog 运行中断固件，低电平对照没有中断，GPIO 回环 1,024 次中断进入、MRET 返回及恢复全部通过，移位和乘法 EPC 各 512 次。为隔离输出，测试时将自测产物目录指定为实验工程下的 `irq_selftest`。Verilator 跑分时 IRQ 输入保持低，优化前后 `o3_results.json` 逐字节相同。下列短测只测每 MHz 效率，总分按频率折算。Fmax 列仅作参考，该频率本身未验收。

| 测试 | 周期 | 退休指令 | 每 MHz | 20 MHz | 26.3 MHz | 报告 Fmax 26.907 MHz |
|---|---:|---:|---:|---:|---:|---:|
| Zmmul CoreMark -O3 | 700,598 | 250,881 | 1.427352 | 28.55 | 37.54 | 38.41 |
| Dhrystone 100 次 | 73,826 | 36,213 | 0.770937 DMIPS | 15.42 | 20.28 | 20.74 |

## 复现

从实验树根目录运行，要求源工程保留原始 RTL、RAM 初始化、Gowin 工程、布线网表和数据库。每次使用新的输出目录。

```powershell
$root = '../../asic_worktree/build'
$src = "$root/asic_v619_irq_soc"
$out = 'build/verified/asic_v619_irq_soc'
./script/fpga/build.ps1 -AutoStaSource $src -AutoStaOutput $out -AutoStaIrqMHz 26.3
python -B tests/asic/auto_sta_test.py $root $out
python -B script/fpga/cls_audit.py "$out/impl/pnr" "$out/cls.csv"
./script/fpga/test_irq_firmware.ps1 -Design $out
Copy-Item -LiteralPath "$root/asic_v619_soc/firmware_o3" -Destination "$out/firmware_o3" -Recurse
python -B script/fpga/benchmark.py $out --coremark-o3
```

[布局文件](../../script/fpga/rvi_irq.cst)仅用于这个版本的 IRQ 实验。启用时保留原板级引脚，替换 806 个实例的位置约束。脚本检查配置、完整实例集、去注释后的网表及 939 条 DB 位置记录。RTL 或 Gowin 版本变化时需要重新核对布局。SDC 由现有证明流程重新生成，不依赖这份位置表。普通构建、无中断 RVI 和 RVC 保持原入口。约束高于板上 PLL 输出时会出现 TA1123 提示。若验收失败，脚本保留报告并报错退出。
