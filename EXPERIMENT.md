# AsicNano V6.0.37 布局实验：CPU 186 CLS，整机 328 CLS

2026-12-30，实验分支 `exp/asic6037-cls190`。从 [V6.0.37](docs/asic_reports/asic_v6.0.37.md) 的 `31fb51f744aa837eca12e4ee9d6469c534217531` 出发，目标是在保持 49 CPU FF、25 MHz 时序和跑分的前提下，将 CPU 从 204 降到 190 CLS。仅调整 Gowin 物理布局，不改 Scala、RTL、SDC、固件、板级 PLL 或版本号。

## 分阶段结果

采用 Tang Nano 4K、GW1NSR-LV4CQN48PC6/I5、Gowin Education 1.9.11.03、PC13、IRQ 关闭、32 位计时器。四组均使用 place 2、route 1。下面按累计改动列出选定的 A2、B2 和 C10。

| 阶段 | CPU 独占 | 与外围共享 | CPU 合计 | 整机 | 整机 Fmax（MHz） | sys_clk 最差余量（ns） | 详细首条建立（ns） |
|---|---:|---:|---:|---:|---:|---:|---:|
| V6.0.37 | 176 | 28 | 204 | 343 | 25.747 | +0.136 | +0.581 |
| A 合并 PC 触发器 | 171 | 28 | 199 | 338 | 25.786 | +0.037 | +0.610 |
| A+B 配对单 LUT | 164 | 28 | 192 | 331 | 25.579 | +0.061 | +0.453 |
| **A+B+C 调整共享位置** | **168** | **18** | **186** | **328** | **25.917** | **+0.180** | **+0.708** |

整机取 Gowin 布线报告。CPU 按 [位置审计](script/asic/cls_audit.py)估算，共享 CLS 在 CPU 合计中计一次。四组各有 5 个整机位置未归属。最终 CPU 减少 18（8.82%），整机减少 15（4.37%）。比较已定位坐标，原有 15 个位置腾空，没有新增占用位置。C 相对 B 的 CPU 合计减少 6，其中独占增加 4、共享减少 10，整机实际减少 3。

| CPU 位置分类 | 基线 | A | A+B | A+B+C |
|---|---:|---:|---:|---:|
| ALU | 17 | 17 | 17 | 17 |
| 含专用 MUX | 74 | 74 | 74 | 74 |
| 双 CPU LUT | 81 | 81 | 88 | 94 |
| 单 CPU LUT | 27 | 27 | 13 | 1 |
| 纯 CPU FF | 5 | 0 | 0 | 0 |

每个位置只计一类，单、双 LUT 类可伴随 FF。普通 CPU LUT 共 189 个，最终占 95 个位置。保留当前 ALU 和 MUX 分组后，已达到这一分组下的配对下限。改变逻辑或 MUX 分组后下限可能变化。

## 位置与时序

[布局脚本](script/asic/compact_state6.py)从默认版的 `cls.csv` 提取 749 个 LUT、FF 与 ALU 的位置，修改其中 20 个 LUT 和 12 个 FF，专用 MUX 随 LUT 放置，布线仍自动完成。脚本检查基线位置摘要、布线后网表指纹、时序约束和所有指定位置。器件、映射或工具版本改变后应重新审计。

- A 将 PC[11,12]、PC[9,6]、PC[7]、PC[4,3]、PC[2,5] 分别放进已有双 LUT 的 `R12C17[2]`、`R12C16[2]`、`R8C12[0]`、`R12C12[1]`、`R12C14[0]`。最初 PC[2,5] 的候选 `R12C16[3]` 被 Gowin 以 CT1005 拒绝。A1 虽显示 25.463 MHz，却有一个建立违例，已淘汰。
- B 合并 7 个离散 LUT，覆盖移位索引、Load 选择、反馈和控制逻辑。保留原来 4 个已约束的 LUT 位置。
- C 将字节选择、总线控制和相邻的加载器逻辑重新配对。3 个加载器 FF 随各自驱动 LUT 移动。最后腾空 `R7C20[2]`、`R8C9[0]`、`R11C20[3]`。初选 C1 为 190 / 329 CLS、25.923 MHz，C10 多省 4 / 1 CLS，sys_clk 最差余量从 +0.057 增至 +0.180 ns。

四组均为 25 MHz 建立和保持零违例。Fmax 取 HTML 汇总，sys_clk 最差余量取高扇出表，详细首条只反映列出的路径。最终详细首条建立路径从状态 bit 0 到 IRAM AD[10]，数据延迟 19.511 ns，仍按半周期检查。未新增假路径或多周期约束。板级 PLL 仍为 27 MHz，未做 27 MHz 验收、带延迟仿真或实板验证。

## 逻辑、跑分和面积

| 资源（CPU / 整机） | V6.0.37 | A+B+C |
|---|---:|---:|
| CLS | 204 / 343 | 186 / 328 |
| LUT | 303 / 516 | 303 / 516 |
| FF | 49 / 177 | 49 / 177 |
| ALU | 32 / 67 | 32 / 67 |
| MUX | 98 / 122 | 98 / 122 |
| LUT + ALU + MUX | 433 / 705 | 433 / 705 |
| DSP | 0 / 0 | 0 / 0 |
| BSRAM | 2 / 8 | 2 / 8 |

| RTL 短测 | 基线周期 | 最终周期 | 退休指令 | 每 MHz | 25 MHz 折算 | 最终 Fmax 折算 |
|---|---:|---:|---:|---:|---:|---:|
| CoreMark Zmmul `-O3`，1 次 | 700598 | 700598 | 250881 | 1.427352 | 35.68 | 36.99 |
| Dhrystone 100 次，DMIPS | 73826 | 73826 | 36213 | 0.770937 | 19.27 | 19.98 |

三库重跑 Yosys + ABC，输入哈希和映射结果与 V6.0.37 相同。下表为整数 GE，按各库 NAND2 折算，均不计 6 个 SP、GW_JTAG、PLLVR。寄存器堆单列时不计入 32×32 RF 和同步读口，展开时映射为标准单元。

| 库 | RF 单列 CPU / 整机 | RF 展开 CPU / 整机 | 相对基线变化 |
|---|---:|---:|---:|
| Nangate45 | 1635 / 3236 | 15300 / 16902 | 0 |
| SAED32 RVT SS | 1504 / 2945 | 11229 / 12676 | 0 |
| SKY130 HD | 1699 / 3267 | 15563 / 17134 | 0 |

## 验证与复现

按[环境说明](docs/environment.md)在工作树根目录执行，使用尚不存在的输出目录。A、B 可单独复现，C 直接从相同基线应用三组修改。

```powershell
./script/asic/build.ps1 -SkipArea
$guide = 'build/asic_v6037_soc'
$packed = 'build/asic_v6037_compact_soc'
python -B script/asic/compact_state6.py $guide build/asic_v6037_compact_A --stage A
python -B script/asic/compact_state6.py $guide build/asic_v6037_compact_B --stage B
python -B script/asic/compact_state6.py $guide $packed --stage C
./script/asic/firmware.ps1 -CoreMarkO3
$env:MAKEFLAGS = 'VM_PARALLEL_BUILDS=0'
python -B script/asic/benchmark.py $guide --coremark-o3
Copy-Item "$guide/firmware_o3" $packed -Recurse
python -B script/asic/benchmark.py $packed --coremark-o3
./script/asic/test_shift.ps1 -Design $packed
./script/asic/test_pc_width.ps1 -PcWidth 13 -Design $packed
python -B tests/asic/feedback_guard.py
foreach ($lib in 'nangate45','saed32','sky130') {
  python -B script/asic/nangate45.py $packed --tech $lib
}
```

默认版与候选 C10 的 RTL、寄存器堆初始化、SDC 完全一致。候选 C10 通过乘移、分支、访存、PMB、加载器、JTAG、PC13、反馈控制，以及反馈、跳转、访存、立即数和实际 IRAM 五项布线后功能仿真。脚本独立重建 A、B、C 的布局 CSV 和二进制位流分别与候选逐字节一致。C 的 VO、SDF 和 FS 只差生成时间注释。

本地归档分支为 `exp/asic6037-cls190`，可用 `git log -1 -- script/asic/compact_state6.py` 定位实验提交。候选、正式复现目录和日志保留在实验工作树的 `build/`，未合入正式分支。
