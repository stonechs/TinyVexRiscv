# AsicNano V6.1.2 压缩指令基线 E

2026-12-31。基于 [V6.1.1 压缩指令基线 D](asic_v6.1.1_rvc_d.md) 的设计 `09f11f4f`，引入 E 方案 `6e6f6a27`。本地标签 `asic-v6.1.2`。本文 A 至 E 为本轮步骤，与上一版本的 D 命名分别计数。

**推荐方案 E，CPU 276 CLS、整机 427 CLS。** 与基线相比，CPU 减少 26 个位置（8.6%），整机减少 22 个位置（4.9%）。16 MHz 建立和保持违例均为零，最差建立裕量 +2.247 ns。逻辑、跑分和 ASIC GE 保持基线水平。

## 各步骤独立测量

所有主表行都直接和同一基线比较。A 至 D 没有降低 CLS，下一步从基线独立进行。E 使用基线 RTL，单独改变布局和布线。另测 A+B、A+C 区分交互影响。

Gowin Education 1.9.11.03，GW1NSR-4C，PC13，RVC 开启，IRQ 关闭，六位状态，8 KiB 指令 RAM 和 4 KiB 数据 RAM。使用同一套 16 MHz 分阶段 SDC。place 2，除标注 route 2 外均为 route 1。Fmax 采用整机 HTML 报告。资源按 **CPU / 整机** 排列，变化量均相对第一行。

| 方案 | LUT | LUT + ALU + MUX | CLS | ΔCLS | Fmax MHz | 建立裕量 ns | 折算 CoreMark / DMIPS |
|---|---:|---:|---:|---:|---:|---:|---:|
| 原基线 | 476 / 715 | 607 / 905 | 302 / 449 | — | 16.495 | +0.938 | 23.544 / 12.717 |
| A 直接生成低位立即数 | 493 / 729 | 624 / 919 | 311 / 452 | +9 / +3 | 16.165 | +0.321 | 23.073 / 12.462 |
| B 直接生成控制信号 | 503 / 742 | 634 / 932 | 312 / 455 | +10 / +6 | 16.952 | +1.755 | 24.196 / 13.069 |
| C 独立生成寄存器地址 | 482 / 727 | 613 / 917 | 311 / 452 | +9 / +3 | 16.011 | +0.022 | 22.853 / 12.343 |
| D 半字选择融合 | 499 / 739 | 630 / 929 | 318 / 470 | +16 / +21 | 17.063 | +1.948 | 24.355 / 13.154 |
| E 仅布局 | 476 / 715 | 607 / 905 | 276 / 427 | −26 / −22 | 16.010 | +0.021 | 22.852 / 12.343 |
| **E 布局 + route 2** | **476 / 715** | **607 / 905** | **276 / 427** | **−26 / −22** | **17.239** | **+2.247** | **24.606 / 13.290** |
| A+B | 488 / 734 | 619 / 924 | 314 / 457 | +12 / +8 | 17.881 | +3.288 | 25.522 / 13.785 |
| A+C | 510 / 743 | 641 / 933 | 312 / 459 | +10 / +10 | 16.089 | +0.174 | 22.965 / 12.404 |

上述各行均为 50 / 178 FF、32 / 67 ALU、99 / 123 MUX、0 / 0 DSP Core、2 / 8 BSRAM。CPU 逻辑统计布线 VO 的 `murax/system_cpu/` 层级。整机 LUT、ALU、FF、CLS 取 PNR 报告，MUX 取 VO。CPU CLS 由布局数据库反查，包含共享位置。分数按各自报告 Fmax 折算，均未上板。

### A 至 D 的结果

- **A** 在 [FazyRvc.scala](../../src/fazy/scala/FazyRvc.scala) 中直接构造 I、S、B、J 和 U 类指令在执行及 PC 路径共用的低 5 位。原有字段仍供 RF 等模块使用，新增路径没有抵消原来的选择逻辑。高位继续沿用原有组合逻辑。
- **B** 在恢复标准指令的同时，直接生成访存类别、写回、分支和移位控制。其余执行控制仍使用标准字段。对照 A，A+B 少 5 个 CPU LUT，却多 3 个 CPU CLS，说明不能只看 LUT。
- **C** 在 [FazyRegFile.scala](../../src/fazy/scala/FazyRegFile.scala) 将实际端口地址与立即数复用字段拆开，保留 LI、MV、BEQZ、BNEZ 对零寄存器的要求。A+C 相比 A 增加 17 个 CPU LUT 和 1 个 CPU CLS。
- **D** 将高半字的正、反向选通信号用于低半字，尝试同时完成交换和原生指令选择。逻辑层级变化改善了频率，但两组半字数据都进入低位选择电路，增加映射资源。

## E 的物理布局收益

[布局脚本](../../script/asic/rvc_compact.py)读取同一基线的 `cls.csv`，保留加法进位链和专用 MUX 组，将 PC 寄存器放到有两个 LUT 且没有 FF 的可用位置，按距离配对单个 LUT，并重新组合 CPU 与外围混放的 LUT。代价函数为行列曼哈顿距离乘 4 加上 CLS 编号差的绝对值，推荐上限 26。物理位置编号 3 不用于放置 PC FF。

| 位置分类 | 原版 | E | 变化 |
|---|---:|---:|---:|
| CPU 独占 | 257 | 254 | −3 |
| CPU 和外围共享 | 45 | 22 | −23 |
| 仅外围 | 142 | 146 | +4 |
| 未定位 | 5 | 5 | 0 |
| 整机 | 449 | 427 | −22 |

调整 12 个 PC FF、22 个 CPU LUT 和 19 个外围 LUT。按已定位实例逐个比较坐标，释放了 22 个位置，没有新增位置。CPU 内含两个 LUT 或 ALU 的位置从 218 增至 240，仅含一个的从 72 降至 28，不含 CPU LUT 或 ALU 的从 12 降至 8。布线时序报告交叉核对 210 个实例，其中 135 个属于 CPU。

| 约束变体 | CPU / 整机 CLS | Fmax MHz | 建立裕量 ns |
|---|---:|---:|---:|
| 距离上限 32，保留 PC 原位置，route 1 | 284 / 433 | 16.003 | +0.007 |
| 距离上限 32，移动 PC，route 1 | 277 / 426 | 16.014 | +0.029 |
| 距离上限 32，移动 PC，route 2 | 277 / 426 | 17.125 | +2.053 |
| 距离上限 17，移动 PC，route 1 | 278 / 430 | 16.038 | +0.075 |
| 距离上限 26，移动 PC，route 1 | 276 / 427 | 16.010 | +0.021 |
| 距离上限 26，移动 PC，route 2 | 276 / 427 | 17.239 | +2.247 |

若优先整机面积，上限 32 的 route 2 还能少 1 个整机 CLS。按本轮 CPU 目标优先选择上限 26。尝试使用已有专用 MUX 的空位时，Gowin 会重新安排部分单元。例如预计 270 个 CPU CLS 的一次布局实际得到 279 个，与计划位置不符，脚本拒绝采用。

脚本复核实际位置、VO 原语端口连接和参数，重新审计分阶段约束及建立和保持检查。E 的 RTL 与原版逐字节相同。最差建立路径仍为乘移状态第 2 位到指令 RAM0 的 AD[13]。未增加假路径或多周期例外。板级 PLL 仍为 27 MHz，16 MHz 为本轮 STA 目标，未验证板级运行。

## 性能与验证

基线、A、B、C、D、A+B、A+C 和 E 使用相同的固件，Verilator 跑分结果逐字节比较。E 的两种布线共用 RTL。

| 跑分 | 周期 | 退休指令 | 乘法 | 每 MHz | 16 MHz 折算 |
|---|---:|---:|---:|---:|---:|
| CoreMark -O3 | 700598 | 250881 | 9468 | 1.427352 | 22.838 |
| Dhrystone 100 | 73826 | 36213 | 0 | 0.770937 DMIPS | 12.335 DMIPS |

[Yosys 组合等价检查](../../tests/asic/isa/rvc_decode.py)覆盖两种半字位置、任意 32 位 RAM 输出、指令展开和长度、乘法、跳转、移位、访存控制、写使能、实际消费的 RF 地址及低位立即数。六种 RTL 变体均通过。未使用的压缩指令读端口允许不同。组合等价检查的范围不包含完整状态机。

Verilator 在与 E 相同的 RTL 上运行 177 个镜像，175 个通过，沿用 `ma_data` 非对齐半字读取和 `fence_i` 哈佛架构及 PC13 限制两项豁免。64 对镜像周期一致，结果 CSV 与基线逐字节相同。27 项局部形式化检查均可达且通过。RTL 的 `rvc_iram_tb` 和 `rvc_wrap_tb` 通过。距离 26 的两种布线以及距离 32 的 route 2 分别通过 `routed_iram_tb` 和 `routed_rvc_tb`，未回标 SDF。

从本工作树独立重建原始布局再运行默认 E，得到相同的 276 / 427 CLS、17.239 MHz 和 +2.247 ns。两次 `cls.csv` 完全相同，VO 和 FS 分别仅有一行创建时间不同。核对了 1089 个原语及 1017 条 defparam。E 的 RTL SHA-256 为 `264e54845b07abb5bbd0d6eb4f2fb1314bc63a6710e8fc3fadbd082f3e0aac3d`。其他 RTL 或 Gowin 版本需要重新生成布局并验证。

## ASIC 对照

Yosys 对各独立方案的同配置 RTL 映射。每格为 CPU / 整机整数 GE。逻辑口径将寄存器堆单列，展开口径将寄存器堆映射为标准单元。两种口径均不计独立 RAM、PLL 和 JTAG 硬宏。E 只改变 FPGA 物理位置与布线，三库实测与基线相同。

| 逻辑 GE | Nangate45 | SAED32/28 RVT | SkyWater 130 nm |
|---|---:|---:|---:|
| 基线及 E | 2007 / 3682 | 1854 / 3384 | 2065 / 3712 |
| A | 2050 / 3725 | 1923 / 3454 | 2133 / 3780 |
| B | 2024 / 3699 | 1884 / 3415 | 2029 / 3676 |
| C | 2038 / 3713 | 1897 / 3428 | 2098 / 3745 |
| D | 2033 / 3707 | 1872 / 3403 | 2149 / 3795 |

| 展开寄存器堆 GE | Nangate45 | SAED32/28 RVT | SkyWater 130 nm |
|---|---:|---:|---:|
| 基线及 E | 15455 / 17130 | 11756 / 13287 | 16059 / 17705 |
| A | 15468 / 17143 | 11701 / 13232 | 16089 / 17736 |
| B | 15448 / 17123 | 11663 / 13194 | 16045 / 17691 |
| C | 15450 / 17124 | 11702 / 13233 | 15959 / 17605 |
| D | 15504 / 17179 | 11702 / 13233 | 16008 / 17655 |

## 版本合入复核

在 `exp/asic610-rvc` 按 V6.1.1、V6.1.2 分别重建无中断版本和中断版本，两轮各 5 项仿真均通过。V6.1.2 的 E 工程与原实验 `6e6f6a27` 的 RTL 和布局表逐字节相同，布线网表和位流仅创建时间不同。IRQ 版 RTL 与 V6.1.1 相同。重新编译的两份固件与原实验一致，Verilator 复测分别为 700598、73826 周期。完整 ISA 和三库 GE 采用相同 RTL 的原实验结果。

## 复现

在工作树根目录用空输出目录执行。默认关闭 RVC。指定 `-CompressedEnable` 后，无中断且未指定 `-RvcStep` 时，构建脚本会在 D 的 16 MHz 布局基础上执行 E。新增 `-InterruptEnable` 时仍采用单独的 D 中断版，不套用无中断约束。仿真所需的 ISA 镜像按[原版验证步骤](asic_v6.1.0_rvc.md)准备。

```powershell
./script/asic/build.ps1 -CompressedEnable -SkipArea
$d = 'build/asic_v612_rvc_d_soc'
$guide = 'build/asic_v612_rvc_d_phase16'
$e = 'build/asic_v612_rvc_e_soc'
./script/asic/build.ps1 -CompressedEnable -InterruptEnable -SkipArea
./script/asic/test_rvc.ps1
./script/asic/firmware.ps1 -CompressedEnable -CoreMarkO3
python -B script/asic/benchmark.py $e --coremark-o3
python -B tests/asic/isa/formal.py $e
foreach ($lib in 'nangate45','saed32','sky130') {
  python -B script/asic/nangate45.py $e --tech $lib
}
```

### 可选对照

A、B、A+B 和 A+C 分两次布局获取并应用约束，C 和 D 直接复用基线 SDC。两种流程均对最终网表重新核验时序例外。

```powershell
python -B script/asic/rvc_compact.py $guide build/asic_v612_rvc_e_route1 --route 1
foreach ($s in 'a','b','ab','ac','c','d') {
  $p = "build/asic_v612_rvc_d_${s}_soc"
  if ($s -in 'c','d') {
    ./script/asic/build.ps1 -CompressedEnable -SkipArea -RvcStep $s -RvcGuide $guide
    $r = $p
  } else {
    ./script/asic/build.ps1 -CompressedEnable -SkipArea -RvcStep $s
    $r = "build/${s}16"
    python -B script/asic/route_state6.py $p $r --mhz 16 --pc-rules rvc
  }
  python -B script/asic/cls_audit.py "$r/impl/pnr" "$r/cls.csv"
  python -B tests/asic/isa/rvc_decode.py $d $p
}
foreach ($s in 'a','b','c','d','ab','ac') {
  $p = "build/asic_v612_rvc_d_${s}_soc"
  New-Item -ItemType Directory -Force "$p/firmware_o3" | Out-Null
  Copy-Item "$e/firmware_o3/*.bin" "$p/firmware_o3/"
  python -B script/asic/benchmark.py $p --coremark-o3
  if ($s -in 'ab','ac') { continue }
  foreach ($lib in 'nangate45','saed32','sky130') {
    python -B script/asic/nangate45.py $p --tech $lib
  }
}
```
