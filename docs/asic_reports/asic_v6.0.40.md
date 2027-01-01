# AsicNano V6.0.40 时序与验证报告

2026-12-30，本地 `AsicNano` 从 [V6.0.39](asic_v6.0.39.md) 的 `734cec52` 快进至 `40b5464b`，合入 `exp/asic6039-pc27` 的三个提交。版本号为 6.0.40。继承 PC13、IRQ 关闭、32 位计时器和六位流水状态寄存器配置。产品 RTL、固件、物理布局和板级 PLL 保持不变。

**默认 25.62 MHz 通过，27 MHz 仍未通过。** 默认布线报告的 Fmax 提高了 0.344 MHz，但 sys_clk 最差余量从 +0.189 ns 降至 +0.012 ns。请以实际违例端点数评估各个测试频率。未进行带延时仿真或实板验证。

## 合入范围

- `c7ae83a8` 更新[约束生成器](../../script/fpga/state6_timing.py)和[布线复核脚本](../../script/fpga/route_state6.py)。默认启用 `--pc-rules both`。本版识别 9 个 PC 增量 MUX 的 I0 数据脚和 29 个 Timer 反馈源，只豁免经过验证的取址建立路径。保留选择脚、真实写回和保持检查。没有新增 GPIO 例外。
- `122ffa6f` 记录 JALR 对 useA 的实际依赖。移位与跳转共用 ALU，不能把整条 useA 网络排除。
- `40b5464b` 增加 [SDF 与 STA 审计](../../tests/asic/iram_ad3_audit.py)和 [AD3 仿真](../../tests/asic/iram_ad3_tb.v)。两组特殊布线在 27 MHz 各有两个建立违例。起点均为 RS2[4]，终点为指令 RAM 1 和 RAM 0 的 AD[3]。功能检查证明允许取指时地址不依赖该位。这两个端点仍保留在 STA 检查中。默认 27 MHz 的四个违例没有全部按此归类。

[实验记录](asic_v6.0.40_timing.md)保留分项对照、JALR 验证和[两个端点的完整定位过程](asic_v6.0.40_timing.md#sdf-重建与-ad3-违例定位)。其中本地输出目录相对于实验工作树。

## 正式工作树复测

Gowin Education 1.9.11.03，Tang Nano 4K，GW1NSR-LV4CQN48PC6/I5，place 2 / route 1。每行单独布线，约束或路由选项变化可能引起走线变化。Fmax 取整机 Gowin HTML 报告。余量取高扇出表 sys_clk 项。

| 版本与配置 | 目标 MHz | Fmax MHz | 最差余量 ns | 建立 / 保持违例 |
|---|---:|---:|---:|---:|
| V6.0.39 默认 | 25.62 | 26.038 | +0.189 | 0 / 0 |
| **V6.0.40 默认** | **25.62** | **26.382** | **+0.012** | **0 / 0** |
| V6.0.40，扇出 6 | 25.75 | 26.016 | +0.049 | 0 / 0 |
| V6.0.39 默认参数 | 27 | 26.161 | −1.231 | 7 / 0 |
| V6.0.40 默认参数 | 27 | 26.953 | −1.373 | 4 / 0 |
| V6.0.40，扇出 9 | 27 | 27.049 | −0.770 | 2 / 0 |
| V6.0.40，额外 I1 规则和扇出 6 | 27 | 27.108 | −0.897 | 2 / 0 |

五份 V6.0.40 构建的 RTL、CST、SDC、二进制位流和 timing_paths 均与各自实验样本逐字节相同。VO 和 SDF 去除生成时间注释后也相同。正式默认版固定 749 个实例，首条详细建立路径余量 +0.564 ns，位流 SHA256 为 `d13fdcd55ea6536a60423410892b0a178743480ad2ba4c24ee542fb98f8af3bb`。25.75 MHz 为单独验证的最高通过测试点，未更改默认构建频率。三个 27 MHz 负向测试都按预期被时序检查拒绝。

## 资源与跑分

| CPU / 整机 | V6.0.39 | V6.0.40 |
|---|---:|---:|
| CLS | 186 / 328 | 186 / 328 |
| LUT | 303 / 516 | 303 / 516 |
| FF | 49 / 177 | 49 / 177 |
| ALU | 32 / 67 | 32 / 67 |
| MUX | 98 / 122 | 98 / 122 |
| LUT + ALU + MUX | 433 / 705 | 433 / 705 |
| DSP | 0 / 0 | 0 / 0 |
| BSRAM | 2 / 8 | 2 / 8 |

CPU CLS 为位置审计估算，含 168 个独占和 18 个共享位置。整机 CLS 来自布线报告。两版 RTL 仿真短测结果文件相同。

| 短测 | 周期 | 退休指令 | 每 MHz | 25.62 MHz | 25.75 MHz | 报告 Fmax 26.382 MHz |
|---|---:|---:|---:|---:|---:|---:|
| CoreMark Zmmul -O3 | 700598 | 250881 | 1.427352 | 36.57 | 36.75 | 37.66 |
| Dhrystone 100 次，DMIPS | 73826 | 36213 | 0.770937 | 19.75 | 19.85 | 20.34 |

各频率总分按仿真周期折算。CoreMark 为单次迭代，不满足官方计分时长。

## ASIC 等效门数

正式版重跑 Yosys + ABC，三份 area.json 与 V6.0.39 分别一致。表中均为整数 GE，排除 6 个 SP、GW_JTAG 和 PLLVR，单列时另排除 32×32 RF。

| 工艺 | RF 单列，CPU / 整机 | RF 展开，CPU / 整机 |
|---|---:|---:|
| Nangate45 | 1635 / 3236 | 15300 / 16902 |
| SAED32 RVT SS | 1504 / 2945 | 11229 / 12676 |
| SKY130 HD | 1699 / 3267 | 15563 / 17134 |

## 验证与复现

按[环境说明](../environment.md)使用空闲的输出目录。默认回归覆盖乘移、分支、访存、PMB、加载器、JTAG、PC13、反馈控制和时序脚本变异检查，以及五项布线后功能仿真。两组 AD3 专项仿真各验证 100 次取指和 100 次禁读保持。正式版两份扇出对照的位流与探针一致，重新运行定位脚本都能解释两个原始负余量端点。

```powershell
./script/fpga/build.ps1 -SkipArea
./script/fpga/firmware.ps1 -CoreMarkO3
$out = 'build/asic_v6040_soc'
$env:MAKEFLAGS = 'VM_PARALLEL_BUILDS=0'
python -B script/fpga/benchmark.py $out --coremark-o3
./script/fpga/test_shift.ps1 -Design $out
./script/fpga/test_pc_width.ps1 -PcWidth 13 -Design $out
python -B tests/asic/feedback_guard.py
python -B script/fpga/state6_timing.py check $out --mhz 25.62
python -B tests/asic/state6_timing_test.py $out
foreach ($lib in 'nangate45','saed32','sky130') {
  python -B script/asic/nangate45.py $out --tech $lib
}
python -B script/fpga/route_state6.py $out build/asic_v6040_check25.75 --mhz 25.75 --route-maxfan 6
```

以下为预期返回非零的 27 MHz 检查。脚本在输出目录保留原始报告。

```powershell
python -B script/fpga/route_state6.py $out build/asic_v6040_check27 --mhz 27
python -B script/fpga/route_state6.py $out build/asic_v6040_check27fan9 --mhz 27 --route-maxfan 9
python -B script/fpga/route_state6.py $out build/asic_v6040_check27fan6 --mhz 27 --pc-rules offsets --route-maxfan 6
```
