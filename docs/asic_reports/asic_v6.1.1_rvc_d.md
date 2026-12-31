# AsicNano V6.1.1 压缩指令基线 D

设计提交 `09f11f4f`，版本标签 `asic-v6.1.1`。复现下文命令请使用该标签。后续版本见 [V6.1.2 方案 E](asic_v6.1.2_rvc_e.md)。

2026-12-31，`exp/asic610-rvc`。用 `-CompressedEnable` 直接启用方案 D，默认仍关闭。对照为[上一版 RVC 基线](asic_v6.1.0_rvc.md) `1b41ee80`，旧标签 `exp/asic610-rvc-baseline` 保留。D 来自 `exp/asic610-opt` 的 `fbe4edd2`。本次仅引入 D 所需的半字选择与译码改动，保留原有 PC 与执行 ALU 的复用方式。

## 实现

[取指器](../../src/fazy/scala/FazyFetch.scala)用 PC[1] 选择首半字。根据两组存储体的最低两位，仅在原生指令中选择另一半字。[融合译码器](../../src/fazy/scala/FazyRvc.scala)按类别共享寄存器号、立即数、功能码和操作码的生成，仍输出标准 32 位指令。[执行控制](../../src/fazy/scala/FazyPipeline.scala)直接从原生字段并行识别乘法。双半字行号递增、MEM 下降沿取指、三段流水和多拍执行均未改变。

## FPGA

Gowin Education 1.9.11.03，GW1NSR-4C，PC13，IRQ 关闭。各资源按 CPU / 整机排列。CPU 为布线 VO 的 `murax/system_cpu/` 层级，CLS 包含共享位置。整机取 PNR 报告，MUX 取 VO。

| 指标 | 原 RVC | D | 增减 |
|---|---:|---:|---:|
| LUT | 507 / 742 | 476 / 715 | −31 / −27 |
| FF | 50 / 178 | 50 / 178 | 0 / 0 |
| ALU | 32 / 67 | 32 / 67 | 0 / 0 |
| MUX | 99 / 123 | 99 / 123 | 0 / 0 |
| LUT + ALU + MUX | 638 / 932 | 607 / 905 | −31 / −27 |
| DSP Core | 0 / 0 | 0 / 0 | 0 / 0 |
| BSRAM | 2 / 8 | 2 / 8 | 0 / 0 |
| CLS，16 MHz | 320 / 460 | 302 / 449 | −18 / −11 |
| CLS，25 MHz 探测 | 322 / 459 | 305 / 455 | −17 / −4 |

| 分阶段 STA | 原版 Fmax MHz | D Fmax MHz | D 建立 / 保持违例 | D 最差建立裕量 |
|---|---:|---:|---:|---:|
| 16 MHz 验收 | 16.509 | 16.495 | 0 / 0 | +0.938 ns |
| 25 MHz 探测 | 16.595 | 16.317 | 56 / 0 | −10.642 ns |

两份布局使用同一份 RTL。16 MHz 下 CPU 独占 257 个位置，另有 45 个与外围共享。25 MHz 复现了第三阶段 D 的 305 / 455 CLS，最差路径由乘移状态位 0 到 IRAM 第 1 组 AD[11]。保留原约束，未豁免该路径。板级 PLL 仍为 27 MHz，未上板。

另行构建 IRQ 版并验证中断返回。原始约束下为 550 / 802 LUT、66 / 194 FF、32 / 67 ALU、99 / 123 MUX、361 / 503 CLS，Fmax 10.820 MHz。无 IRQ 的分阶段时序结论不适用于 IRQ 版。

## ASIC 等效门数

同一无 IRQ RTL 由 Yosys 映射。每格为 CPU / 整机的整数 GE。逻辑口径不含寄存器堆，展开口径将寄存器堆映射为标准单元。两者均排除独立 RAM、PLL 和 JTAG 宏。

| 工艺 | 原版逻辑 | D 逻辑 | 原版展开 | D 展开 |
|---|---:|---:|---:|---:|
| Nangate45 | 2004 / 3678 | 2007 / 3682 | 15454 / 17129 | 15455 / 17130 |
| SAED32/28 RVT | 1878 / 3408 | 1854 / 3384 | 11814 / 13344 | 11756 / 13287 |
| SkyWater 130 nm | 2107 / 3753 | 2065 / 3712 | 16114 / 17761 | 16059 / 17705 |

## 跑分及回归

重新编译得到的两份固件及 Verilator 跑分 JSON 与原版逐字节相同。总分均为折算值。

| 测试 | 原版及 D 周期 | 退休指令 | 每 MHz | 16 MHz | D 报告 16.495 MHz |
|---|---:|---:|---:|---:|---:|
| CoreMark -O3 | 700598 | 250881 | 1.427352 | 22.838 | 23.544 |
| Dhrystone 100 | 73826 | 36213 | 0.770937 DMIPS | 12.335 | 12.717 |

关闭 RVC 生成的 RTL 与原版相同。开启 RVC 的无 IRQ RTL 与 D 实验逐字节相同。Yosys 对照两种半字位置和任意 32 位 RAM 输出，标准指令、指令长度、乘法及保留 OP 判定均等价。

Verilator 用相同的 `isa_tb.v` 一次运行 177 份镜像，175 通过。沿用 `ma_data` 非对齐半字读取和 `fence_i` 哈佛架构及 PC13 地址限制两项豁免。64 对镜像周期一致，完整 CSV 与原版逐字节相同。另有 27 项局部形式化和 5 项专项仿真通过，覆盖加载、跨界跳转、IRQ/MRET 和 16 MHz 布线网表功能仿真。网表仿真未回标 SDF。

| 内容 | SHA-256 |
|---|---|
| D 无 IRQ RTL | `264e54845b07abb5bbd0d6eb4f2fb1314bc63a6710e8fc3fadbd082f3e0aac3d` |
| 关闭压缩 RTL | `d690266e9346898a1fb6eca819d5bf93021c0c2790f0416af3c670e579952e46` |
| ISA 回归 CSV | `5fbee2bc8a7928cedd6621333513f63aadbedfe0283c07d3a74f1f4e99beb695` |

## 复现

在工作树根目录执行。为保留原版构建，压缩版硬件及固件统一使用 `_rvc_d` 目录后缀。上一版 RTL 用于译码对照，若本机没有可从旧标签独立构建。仿真需要按[原版验证步骤](asic_v6.1.0_rvc.md)准备 ISA 镜像和参考模型。下面使用仓库的 Icarus 分组入口复核同一套用例。`directed` 预期报告两项失败，最后以 `check_rvc.py` 核验。

```powershell
./script/asic/build.ps1 -CompressedEnable -SkipArea
./script/asic/build.ps1 -CompressedEnable -InterruptEnable -SkipArea
$d = 'build/asic_v611_rvc_d_soc'
python -B script/asic/route_state6.py $d build/asic_v611_rvc_d_phase16 --pc-rules rvc --mhz 16
python -B script/asic/cls_audit.py build/asic_v611_rvc_d_phase16/impl/pnr build/asic_v611_rvc_d_phase16/cls.csv
./script/asic/firmware.ps1 -CompressedEnable -CoreMarkO3
python -B script/asic/benchmark.py $d --coremark-o3
foreach ($lib in 'nangate45','saed32','sky130') {
  python -B script/asic/nangate45.py $d --tech $lib
}
python -B tests/asic/isa/rvc_decode.py build/asic_v610_rvc_soc $d
python -B tests/asic/isa/formal.py $d
foreach ($s in 'directed','act','dv','c-act','c-dv','rvc') {
  python -B tests/asic/isa/run.py $s --rtl $d
}
python -B tests/asic/isa/check_rvc.py
./script/asic/test_rvc.ps1
# Negative timing probe, expected to return 1.
python -B script/asic/route_state6.py $d build/asic_v611_rvc_d_phase25 --pc-rules rvc --mhz 25
```
