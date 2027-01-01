# AsicNano V6.1.7 压缩版 F2-E

2027-01-01。AsicNano 合入 `exp/asic616-f2dc` 的 `fe46fee8` 和 `1071cd49`。PC13、RV32C、Zmmul、无中断的 Gowin 构建默认使用 E 方案。未改动非压缩版、中断版和正式 ASIC 的 C2 流程。

**纯译码由 158 降到 143 LUT，整机通过 23.75 MHz 静态时序检查。** 板载 PLL 保持 27 MHz，本版未验证 27 MHz，未上板。

## 正式构建

从 Scala 重新生成 C2，经 C4 和 D2 后加载 `script/fpga/rvc_f2_e_seed.json`。用新 D2 的散列和消费端检查候选，重新进行状态归纳、导出验证和布线后 SAT。原 F2 种子保留供实验复现。正式构建不依赖实验工作树或 Atto 的 Git 对象。去除生成时间后，正式 FPGA 输入 F2.v 与实验 E 一致。文件名和 `_rvc_f2_soc` 目录规则保持兼容。旧参数 `-RvcLegacyE` 仍指早期的布局方案。

[实验过程](asic_v6.1.6_f2_cde.md)中，先投影再删除将 150 LUT 降至 149。交替迭代后，反相共享节省 2 LUT，四处双 LUT 分解再节省 4 LUT。正式版保留 57 路逻辑输出，o2 与 o1、o39 与 o42 分别复用驱动，物理输出 55 路。

## 实测对照

Gowin Education 1.9.11.03，GW1NSR-LV4CQN48PC6/I5。资源均按 CPU / 整机排列。CPU CLS 包含共享单元。

| 项目 | [V6.1.6 F2](asic_v6.1.6.md) | V6.1.7 F2-E |
|---|---:|---:|
| 纯译码 LUT | 158 | 143 |
| CPU / 整机 LUT | 429 / 659 | 414 / 644 |
| CLS | 268 / 414 | 263 / 410 |
| FF | 50 / 178 | 50 / 178 |
| ALU | 32 / 67 | 32 / 67 |
| MUX | 99 / 123 | 99 / 123 |
| LUT + ALU + MUX | 560 / 849 | 545 / 834 |
| BSRAM | 2 / 8 | 2 / 8 |
| DSP | 0 / 0 | 0 / 0 |
| 整机约束 MHz | 23.75 | 23.75 |
| 整机摘要 Fmax MHz | 24.571 | 23.883 |
| RF 地址 20 ns 裕量 ns | +0.950 | +0.027 |
| 建立 / 保持违例 | 0 / 0 | 0 / 0 |

正式版沿用 feedback、route 2 和本次新建的参考布局。重新从 428 个候选中选出并联合证明 18 个经过引脚。SAT 约束回放、实例改名和 JALR 真实依赖反例测试均通过。独立的 `skip_pc_setup` 继续豁免下一次取指的建立检查，未由这 18 个引脚的证明覆盖。RF 端点最长 8 级，两组深度为 [7,7,8,8,8] 与 [8,7,5,5,5]。最小 RF 裕量仅 27 ps。摘要频率不能替代按目标约束验收。

正式 ASIC 使用 C2-GE。V6.1.7 和 V6.1.6 的 MuraxJtag.v SHA-256 同为 `1476c9ecb6a48a64bde8ba5cbd8a5e4897cf7d2db5cfb67eee31163583dd0577`，沿用上版三库数据，本轮未重新映射。单位为 CPU / 整机 GE，排除 6 个 SP、GW_JTAG 和 PLLVR。

| 标准单元库 | 两版 RF 单列 | 两版含标准单元 RF |
|---|---:|---:|
| SAED32 RVT SS | 1644 / 3113 | 11430 / 12900 |
| Nangate45 | 1825 / 3443 | 15209 / 16827 |
| Sky130 HD | 1882 / 3519 | 15824 / 17460 |

## 验证范围

用 Icarus 枚举 65,536 个半字，核对与 Atto 表的差集散列。正常压缩编码为 28,460 个，保留 C.NOP 和原生指令条件。相对原 F2，等价证明排除 362 个 HINT、0x0000 和 C.EBREAK。恢复原条件的[逐编码复查](asic_v6.1.6_f2_cde.md)发现 65 个编码存在内部观察差异。

- 63 个 C.LUI x0 HINT 涉及 EX 累加器与 I/O 观察组，未见 MEM 写回、状态或 PC 差异。该组也包含寄存器和 RAM 信号，不能据此认定外设实际发生写入。
- 0x0000 和 C.EBREAK 可能影响 MEM 写回，C.EBREAK 还涉及状态和 PC。C2、C4 和 D2 的展开仿真不构成最终 E 对这些编码的行为保证。

RTL 和布线后 IRAM、混合指令、跨字取指、移位及乘法测试通过。用正式布线网表重放[此前的 237 份固件](asic_v6.1.5_isa.md)。235 份通过，保留非对齐访问 ma_data 和哈佛架构自修改代码 fence_i 两项豁免。结果 CSV 与 V6.1.5 布线回归逐字节相同，SHA-256 为 `1b9c8affe30cb7bc3b8cf0bd9261874df5233cdc00f62f020aa22f4d0fe519fa`。未重跑旧版的 27 项 C2 有界证明。

重新编译并在 C2 RTL 上短测，周期与实验 E 布线后功能仿真一致。两列总分由每 MHz 成绩折算，未进行带 SDF 的动态仿真。

| 项目 | 周期 | 退休指令 | 每 MHz | 23.75 MHz | 23.883 MHz |
|---|---:|---:|---:|---:|---:|
| CoreMark Zmmul `-O3` | 700598 | 250881 | 1.427352 | 33.900 | 34.089 |
| Dhrystone 100 次（DMIPS） | 73826 | 36213 | 0.770937 | 18.310 | 18.412 |

## 本地交付与复现

[中间 Verilog、Gowin 工程与校验值](../../dist/V6.1.7/)已通过解压重建。去除时间戳后，重建网表与正式网表一致，VO SHA-256 为 `e61542848d3c7e275af9c7fedc8370e336691323abaf6cb8147a7bc0a573b68d`。

在构建目录尚未生成的工作树根目录执行。交付包验证可使用新的输出路径，避免覆盖已归档文件。最后一组命令以此前保存的指令测试固件和本地快速仿真库为输入。

```powershell
./script/fpga/build.ps1 -CompressedEnable -SkipArea
$design = 'build/asic_v617_rvc_f2_soc'
python -B tests/asic/rvc_e_domain_test.py
python -B tests/asic/f2_windows_check.py
./script/fpga/test_rvc.ps1 -SkipIrq
python -B tests/asic/rvc_sat_sta_test.py $design
./script/fpga/firmware.ps1 -CompressedEnable -CoreMarkO3
python -B script/fpga/benchmark.py $design --coremark-o3
python -B script/fpga/package_rvc.py --out build/verify_v617
python -B tests/asic/rvc_d6_test.py --dist build/verify_v617
New-Item -ItemType Directory build/isa617
Copy-Item -Path build/isa615/build/isa/*.bin,build/isa615/build/isa/zca.txt -Destination build/isa617/
python -B tests/asic/isa/routed.py $design --images build/isa617 --fast build/area_d6_check/tester/prim_fast.v --zca
```
