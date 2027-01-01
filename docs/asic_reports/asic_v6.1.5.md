# AsicNano V6.1.5 正式版验证

2027-01-01。基于 V6.1.4 的 `8e2236f1`，合入截至 `1617e13d` 的译码与面积实验。压缩功能仍通过 `-CompressedEnable` 开启。PC13、无中断的 Gowin 压缩构建采用 [F2](asic_v6.1.4_dc8.md)，对应的 ASIC 评估采用 [C2 分层 RTL 和 Aopt 后端](asic_v6.1.4_ge.md)。未改变非压缩版、IRQ 版和 OSS 的硬件设计。

## FPGA

Gowin Education 1.9.11.03，GW1NSR-LV4CQN48PC6/I5。每组数字按 CPU / 整机排列。CPU CLS 包含与外围共享的位置。

| 指标 | V6.1.4 D6 | V6.1.5 F2 |
|---|---:|---:|
| 纯译码 LUT | 170 | 158 |
| LUT | 441 / 671 | 429 / 659 |
| FF | 50 / 178 | 50 / 178 |
| ALU | 32 / 67 | 32 / 67 |
| MUX | 99 / 123 | 99 / 123 |
| LUT + ALU + MUX | 572 / 861 | 560 / 849 |
| CLS | 275 / 425 | 268 / 414 |
| DSP | 0 / 0 | 0 / 0 |
| BSRAM | 2 / 8 | 2 / 8 |
| RF 地址最深级数 | 9 | 8 |
| RF 地址 20 ns 裕量 | +0.476 ns | +0.094 ns |
| 整机 Fmax | 18.420 MHz | 20.136 MHz |

**只通过 16 MHz 整机约束和 RF 地址 20 ns 预算。** RF 半周期等效 25.118 MHz。板载 PLL 为 27 MHz，超出本次验证范围。未上板。

正式构建从 Scala 重生 C2，先验证 D2，再将已保存的 F2 逻辑网络应用到当前 D2。D2 发生变化时构建拒绝套用旧网络，可选择 `-RvcLegacyD6`。每次构建重建消费端模型，验证可达状态归纳、半字顺序、写回与读地址、访存和控制流等效性。F2 的证明限定在当前配置支持的指令及可达状态。DIV 等未支持编码可能与 C2 不同。保留 `-RvcLegacyE` 入口。

## ASIC 面积

单位为整数 GE。V6.1.4 用 D6 网表，V6.1.5 用原生 C2 与库内全加器、SAT 重构及面积映射。表中变化同时包含输入和后端的影响。V6.1.5 的 SAED32 结果相对原始 C2 的 1868 / 3399 GE，分别减少 224 / 286 GE。F2 的 FPGA 数量不能换算为下表的面积。

| 库 | V6.1.4 RF 单列 | V6.1.5 RF 单列 | V6.1.4 含 RF | V6.1.5 含 RF |
|---|---:|---:|---:|---:|
| SAED32 RVT SS | 1943 / 3509 | **1644 / 3113** | 11869 / 13434 | 11430 / 12900 |
| Nangate45 | 2074 / 3732 | 1825 / 3443 | 15453 / 17111 | 15209 / 16827 |
| Sky130 HD | 2098 / 3691 | 1882 / 3519 | 16095 / 17688 | 15824 / 17460 |

Yosys 0.71+50，按各库最小 NAND2 归一化。两种口径均排除 6 个 SP、GW_JTAG 和 PLLVR。单列时保留 32×32 双读单写 RF，含 RF 时展开到标准单元。每库验证 32 个加减位的全加器逻辑、四个 ABC 组合网络，核对 Liberty 面积与未计费单元。全部 12 个 GE 值与实验 Aopt 一致。未做 ASIC 布局布线或时序签核。

## 跑分与交付

重新编译两项固件并在分层 RTL 上运行 Verilator。周期和退休指令数与 V6.1.4 相同。总分按 Gowin 整机 Fmax 折算。

| 测试 | 周期 | 退休指令 | 每 MHz | V6.1.4 | V6.1.5 |
|---|---:|---:|---:|---:|---:|
| CoreMark Zmmul `-O3` 短测 | 700598 | 250881 | 1.427352 | 26.292 | 28.741 |
| Dhrystone 100 次 | 73826 | 36213 | 0.770937 DMIPS | 14.201 | 15.524 |

RTL 及布线后 IRAM、RVC 四项仿真通过。去除时间戳后，正式版 F2.v 和布线网表分别与实验 F2 一致。[交付目录](../../dist/V6.1.5/) 含 Gowin 工程、位流、中间 Verilog 和校验清单。交付包校验、C2/C4/D2 仿真和 Gowin 独立重建通过，去除时间戳后的布线网表 SHA-256 为 `3acd72b5181ef5e71069eebedb4d0c2f3c0a73301a5ba91d375774076bbe7bcf`。工程用 F2.v 和 gw_jtag.v，C2、C4、D2、独立译码器供分别验证。

## 复现

在正式工作树根目录执行。工具、库和镜像准备见 [环境说明](../environment.md) 和 [V6.1.4 验证记录](asic_v6.1.4.md)。本次将 FPGA 构建和三库映射分开运行。省略 `-SkipArea` 会自动运行 Nangate45。F2 构建目录自动选择 `c2-ge`，用 `--source rtl --out build/plain_c2` 可单独测量原始 C2。

```powershell
./script/asic/build.ps1 -CompressedEnable -SkipArea
$design = 'build/asic_v615_rvc_f2_soc'
foreach ($tech in 'saed32','nangate45','sky130') {
    python -B script/asic/nangate45.py $design --tech $tech
}
./script/asic/firmware.ps1 -CompressedEnable -CoreMarkO3
python -B script/asic/benchmark.py $design --coremark-o3
./script/asic/test_rvc.ps1 -SkipIrq
python -B script/asic/package_rvc.py --out build/verify_v615
python -B tests/asic/rvc_d6_test.py --dist build/verify_v615
```

打包脚本仅写入新文件。正式包位于 `dist/V6.1.5`，复现命令另选输出目录以保护已有交付件。
