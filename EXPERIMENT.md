# AsicNano 六位状态寄存器实验

2026-12-30，分支 `exp/asic6036-state6`。基线为 [AsicNano V6.0.36](docs/asic_reports/asic_v6.0.36.md) 的 `fc83de2f0392f587e5c626cb185d5b01d3b4cdb0`。在 PC13、IRQ 关闭、32 位计时器及 PMB 外设配置下，检查合并控制状态能否节省一个 FF，并保持 25 MHz 和两项跑分。

## 状态与接口约定

原来 EX 有效位、phase 和乘移计数器占 1 + 1 + 5 个 FF。现由一个 6 位状态寄存器驱动 EX、MEM、重定向和乘移计数。PC 保留 11 位，累加器及写回保留 32 位，CPU 合计 49 FF。

| 编码 | 含义 | 下一步 |
|---|---|---|
| `000000` | 空闲或复位 | 译码发射后进入 EX |
| `000010` | 普通 MEM | 下降沿提交并顺序取指 |
| `000011` | 重定向 MEM | 同一下降沿提交并取目标地址 |
| `000100` | EX 首拍 | 可等数据命令被接受，完成后进入 MEM 或开始迭代 |
| `1xxxxx` | 乘移迭代 | 低五位覆盖全部 32 个计数值，包括高半乘法收尾 |

没有 `000001` 等待重定向状态。EX 结束前 IRAM 保持当前指令。MEM 的读响应必须在下降沿写回前有效，重定向目标必须在该沿被接受。下一上升沿根据译码发射进入 EX 或空闲。若目标请求被拒绝，随后没有保留目标的重试机会。普通顺序取指在空闲态仍能按原 PC 加 4 再次请求。

本板的 RAM、GPIO 和 Timer 都按固定时延返回。加载器接管时顶层同时复位 CPU，CPU 调试 JTAG 输入固定为零。将 CPU 接到可延迟响应的总线或允许调试暂停阻止重定向取指时，请使用 `-Ff50 acb`。保留该配置的延迟读和拒绝重定向测试。实验只切换默认 PC13、IRQ 关闭的构建入口。

## FPGA 与跑分

Gowin Education 1.9.11.03，GW1NSR-LV4CQN48PC6/I5。下表按 CPU / 整机排列。CPU 用层级综合报告、布线后 MUX 和位置统计，整机用布线报告及网表。CPU CLS 包括共用位置，属于估算。

| 指标 | V6.0.36 | 六位状态 | 变化 |
|---|---:|---:|---:|
| FF | 50 / 178 | 49 / 177 | −1 / −1 |
| LUT | 308 / 519 | 303 / 516 | −5 / −3 |
| ALU | 32 / 67 | 32 / 67 | 0 / 0 |
| MUX | 98 / 122 | 98 / 122 | 0 / 0 |
| LUT + ALU + MUX | 438 / 708 | 433 / 705 | −5 / −3 |
| CLS | 204 / 346 | 204 / 343 | 0 / −3 |
| DSP | 0 / 0 | 0 / 0 | 0 / 0 |
| BSRAM | 2 / 8 | 2 / 8 | 0 / 0 |

CPU 独占 CLS 从 179 降到 176，共用从 25 增至 28。整机 343 个 CLS 中有 5 个位置未归属。整机 Fmax 从 25.507 提高到 25.747 MHz。25 MHz 建立裕量由 +0.398 提高到 +0.581 ns，两版建立及保持违例均为零。板级 PLL 仍为 27 MHz，未做 27 MHz 验收或上板。

| RTL 短测 | V6.0.36 周期 | 六位状态周期 | 退休指令 | 每 MHz | 25 MHz 折算 | 新 Fmax 折算 |
|---|---:|---:|---:|---:|---:|---:|
| CoreMark Zmmul `-O3`，1 次 | 700598 | 700598 | 250881 | 1.427352 | 35.68 | 36.75 |
| Dhrystone 100 次，DMIPS | 73826 | 73826 | 36213 | 0.770937 | 19.27 | 19.85 |

## 时序复核

不套用旧版计数器和 phase 的例外。首轮未排除串行路径时为 20.612 MHz，54 个建立违例。布线网表中 `system_fetchRamEnable_s2` 对状态位 5 和 2 求 NOR。PC 占用加法器时此信号为 1，`execute_FazySrc_rs_s3` 的 I3 为 1，真值表 000D 使其输出为 0。下一级 `rs_s0` 的 I3 为 0，真值表 1000 使输出与 I0 无关。`rs_s1/F` 仅驱动该 I0。

因此仅排除从六位状态 Q 经 `execute_FazySrc_rs_s1/F` 到 IRAM 地址或 PC 基址 D 的建立路径。保留状态到 PC 选择、重定向、乘移反馈和保持检查。自动布局 2、布线 1 为 24.151 MHz。将 PC 选择与操作数选择的四个 LUT 固定到 R12C13、R12C14 后通过 25 MHz。最终首条建立路径从状态位 0 到 IRAM AD[10]，数据延迟 19.395 ns，按半周期检查。[构建检查](script/asic/ff50.py)验证网表指纹、六个状态 FF、例外生效、关键 LUT 位置及违例数。

## 标准单元 GE

Yosys + ABC，各库按各自 NAND2 折算。单列时不含 32×32 寄存器堆及同步读口，展开时映射成标准单元。两种方式均不计 6 个 SP、GW_JTAG 和 PLLVR。结果只用于面积比较。

| 工艺与寄存器堆 | V6.0.36 CPU / 整机 | 六位状态 CPU / 整机 | 变化 |
|---|---:|---:|---:|
| Nangate45 单列 | 1656 / 3258 | 1635 / 3236 | −21 / −22 |
| SAED32 RVT SS 单列 | 1537 / 2978 | 1504 / 2945 | −33 / −33 |
| SKY130 HD 单列 | 1679 / 3247 | 1699 / 3267 | +20 / +20 |
| Nangate45 展开 | 15270 / 16871 | 15300 / 16902 | +30 / +31 |
| SAED32 RVT SS 展开 | 12134 / 13581 | 11229 / 12676 | −905 / −905 |
| SKY130 HD 展开 | 15578 / 17148 | 15563 / 17134 | −15 / −14 |

寄存器堆的逻辑容量未变。展开后的数字包含整个寄存器堆及读写逻辑重新映射的影响，不能把全部 GE 差额归给一个 FF。

## 验证与复现

在空的实验构建目录执行。默认与显式 `state6` 构建产生相同 RTL 和布线网表主体。三库输入的 SHA256 与默认构建逐项一致。

```powershell
./script/asic/build.ps1 -SkipArea
./script/asic/firmware.ps1 -CoreMarkO3
$env:MAKEFLAGS = 'VM_PARALLEL_BUILDS=0'
python -B script/asic/benchmark.py build/asic_v6036_soc --coremark-o3
./script/asic/test_shift.ps1
./script/asic/test_pc_width.ps1 -PcWidth 13
python -B tests/asic/feedback_guard.py
./script/asic/build.ps1 -Ff50 state6 -SkipArea
foreach ($lib in 'nangate45','saed32','sky130') {
  python -B script/asic/nangate45.py build/asic_v6036_soc_ff50_state6 --tech $lib
}
./script/asic/build.ps1 -Ff50 acb -SkipArea
./script/asic/test_pc_width.ps1 -PcWidth 13 -Design build/asic_v6036_soc_ff50_acb
```

- 新配置通过 916 个乘积、198 次移位时长、全部 32 个迭代状态、10240 次分支和 40960 次比较与逻辑检查。共享 PC 序列的 20 个后继均在 MEM 取到，含 7 次重定向。BEQ 和 JAL 各覆盖 4096 个偏移，PC13 测试 240 条指令、200 次写回、0 次重试。
- 通过 EX 命令等待、20 次加载通道检查、PMB、加载器、JTAG 及五项布线后功能仿真。布线后检查覆盖反馈、PC、存取、立即数和实际 IRAM，未做带延时仿真。
- 对照配置 `acb` 保持 V6.0.36 网表指纹。7 项兼容测试通过，包含共享 PC 的 14 次重试、8192 次直接跳转重试及 20 次 Load 共 80 拍等待。
- 实验保存在本地分支 `exp/asic6036-state6`。以 `git log -1 -- EXPERIMENT.md` 定位提交。构建、逐项日志及面积 JSON 留在实验工作树的 `build/`，主分支及远端不变。
