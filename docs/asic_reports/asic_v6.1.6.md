# AsicNano V6.1.6 压缩版时序验证

2027-01-01。正式分支合入 `f418810d` 和 `4cbf62b4`，将自动生成约束接入 PC13、RV32C、Zmmul、关闭中断的 F2 构建。**本次通过的最高测试频率为 23.75 MHz，25 MHz 未通过。** 板载 PLL 仍为 27 MHz，未上板。

## 时序与证明范围

正式构建先生成本次设计的参考布局，再从布线网表提取实际逻辑。采用 `feedback` 和 route 2，固定逻辑和 RAM 位置后重新布线。Z3 在 428 个候选中选出 18 个经过引脚，对它们联合证明后才生成限定起点、经过点及终点的建立例外。布线后再次核查网表、位置和约束。18 是引脚数，不能据此推断路径条数。

**独立假设仍然存在。** 沿用的 `skip_pc_setup` 豁免了 IRAM DO、PC[1] 到下一次 IRAM 地址和 PC 数据端的建立检查。这部分未由新增 SAT 证明覆盖。保持检查和寄存器堆读地址检查仍然生效。JALR 反例表明 useA 存在真实依赖，因此保留相关检查。

| 目标 MHz | Gowin 摘要 MHz | sys_clk 最差裕量 ns | RF 地址 20 ns 裕量 ns | 建立 / 保持违例 | 依据 |
|---:|---:|---:|---:|---:|---|
| 23.75 | 24.571 | +0.010 | +0.950 | 0 / 0 | 正式重建 |
| 24 | 24.571 | −0.167 | +0.972 | 3 / 0 | 同布局实验 |
| 25 | 23.692 | −1.145 | +0.821 | 11 / 0 | 同布局实验 |

按目标约束下的全部违例验收。摘要频率不能保证同频通过。25 MHz 首条违例从 state[5] 经重定向控制、useA、ALU 和 lowRow 到 IRAM bank 1 AD[13]，数据延迟 21.079 ns。详见[各组实验与反例](../../EXPERIMENT.md)。

## 资源对比

Gowin Education 1.9.11.03，GW1NSR-LV4CQN48PC6/I5。资源按 CPU / 整机排列。CPU 含 237 个独占和 31 个共享 CLS。

| 指标 | [V6.1.5 F2](asic_v6.1.5.md) | V6.1.6 F2 |
|---|---:|---:|
| 译码 LUT | 158 | 158 |
| CLS | 268 / 414 | 268 / 414 |
| LUT | 429 / 659 | 429 / 659 |
| FF | 50 / 178 | 50 / 178 |
| ALU | 32 / 67 | 32 / 67 |
| MUX | 99 / 123 | 99 / 123 |
| LUT + ALU + MUX | 560 / 849 | 560 / 849 |
| BSRAM | 2 / 8 | 2 / 8 |
| DSP | 0 / 0 | 0 / 0 |
| RF 地址 20 ns 裕量 | +0.094 ns | +0.950 ns |
| 整机约束 | 16 MHz | 23.75 MHz |
| 整机摘要 Fmax | 20.136 MHz | 24.571 MHz |

两版的时序约束与布线不同。去掉生成时间后，F2.v 和布线 VO 分别与上版一致。ASIC 输入 C2 与上版逐字节一致，沿用上版三库测量，未重跑 ASIC 映射。下表单位为 GE，均排除 6 个 SP、GW_JTAG 和 PLLVR。

| 标准单元库 | 两版 RF 单列 | 两版含标准单元 RF |
|---|---:|---:|
| SAED32 RVT SS | 1644 / 3113 | 11430 / 12900 |
| Nangate45 | 1825 / 3443 | 15209 / 16827 |
| Sky130 HD | 1882 / 3519 | 15824 / 17460 |

## 跑分与交付

重新编译固件并在分层 RTL 上短测。周期和退休指令数均与 V6.1.5 一致。两列总分均为折算，24.571 MHz 仅供对照摘要。

| 项目 | 周期 | 退休指令 | 每 MHz | 23.75 MHz | 24.571 MHz |
|---|---:|---:|---:|---:|---:|
| CoreMark Zmmul `-O3` | 700598 | 250881 | 1.427352 | 33.900 | 35.071 |
| Dhrystone 100 次（DMIPS） | 73826 | 36213 | 0.770937 | 18.310 | 18.943 |

RTL 和布线网表的 IRAM、RVC 四项仿真通过。SAT 回归通过联合不可满足性、重命名和 JALR 真实依赖检查。校验[交付包](../../dist/V6.1.6/)并独立重建 Gowin 工程通过，去时间戳后的 VO SHA-256 为 `3acd72b5181ef5e71069eebedb4d0c2f3c0a73301a5ba91d375774076bbe7bcf`。未运行带 SDF 延迟的动态仿真。

## 复现

在正式工作树根目录运行。打包时使用新的输出目录，保留已交付文件。

```powershell
./script/fpga/build.ps1 -CompressedEnable -SkipArea
$design = 'build/asic_v616_rvc_f2_soc'
./script/fpga/test_rvc.ps1 -SkipIrq
python -B tests/asic/rvc_sat_sta_test.py $design
./script/fpga/firmware.ps1 -CompressedEnable -CoreMarkO3
python -B script/fpga/benchmark.py $design --coremark-o3
python -B script/fpga/package_rvc.py --out build/verify_v616
python -B tests/asic/rvc_d6_test.py --dist build/verify_v616
```
