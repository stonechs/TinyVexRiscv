# AsicNano V6.1.3 · 默认压缩构建与 Verilog 交付

2026-12-31，正式分支 `AsicNano`，基于 `df466fc1`。未启用压缩时保留原有实现。启用 RV32C 后，PC13、无中断配置默认采用 [D6](asic_v6.1.2_auto_d.md)。Gowin Education 1.9.11.03，GW1NSR-LV4CQN48PC6/I5。

## 交付件

| 本地交付包 | 内容 |
| --- | --- |
| [中间 Verilog](../../dist/V6.1.3/AsicNano-V6.1.3-RVC-D6-Verilog.zip) | C2、C4、D2 的分层 RTL 与寄存器堆初始化文件，各步原语网表和独立译码模块，最终 D6.v、接口与逻辑变化清单 |
| [Gowin 工程和位流](../../dist/V6.1.3/AsicNano-V6.1.3-RVC-D6-Gowin.zip) | D6.v、gw_jtag.v、工程、Tcl、SDC、CST、资源记录和 MuraxV4.fs |
| [SHA-256](../../dist/V6.1.3/SHA256SUMS.txt) | 两个压缩包各自的散列。每个包内另有逐文件校验清单 |

只需要译码器时选 `d6_decoder.v`。模块 `decoder` 接收 32 位 `banks` 和半字选择 `half`，输出 `y[56:0]`。`boundary.json` 中的 `outputs[i]` 给出 `y[i]` 的对应关系，`consumers` 列出各自负载。57 路逻辑输出共用 56 根物理线。通用模块单独综合时资源可能不同。

复建 FPGA 时解压工程包，执行 `gw_sh build_gowin.tcl`。综合顶层为 `murax_tangnano4k_jtag`。仅将 `D6.v` 和 `gw_jtag.v` 作为 Verilog 输入。其余快照存在同名模块，需要分别编译。两包内的最终输入文件逐字节一致。

**板载 PLL 仍为 27 MHz。** 本次对整机使用 16 MHz 约束，对寄存器读地址另设 20 ns 预算。读地址裕量 +0.476 ns，半周期等效 25.610 MHz。整机 Fmax 为 18.420 MHz，未达到板载频率。未上板或烧写。

## 构建入口

| 命令参数 | 目标目录（位于 build 下） | 本轮核验 |
| --- | --- | --- |
| 无压缩开关，`-SkipArea` | `asic_v613_soc` | 25.62 MHz 通过，CPU / 整机 186 / 328 CLS |
| `-CompressedEnable` | `asic_v613_rvc_d6_soc` | D6 逻辑化简、布线、等价和 16 MHz 时序通过 |
| `-CompressedEnable -RvcLegacyE` | `asic_v613_rvc_e_soc` | E 版独立重建，16 MHz 通过 |
| `-CompressedEnable -InterruptEnable` | `asic_v613_rvc_d_irq_soc` | 保留原中断实现，完成布线和两次中断进入、返回仿真，不套用 D6 的时序结论 |

`-RvcStep`、`-RvcRf25` 和 `-ReferenceRoute` 保留显式选择。D6 仅在关闭中断的 PC13 六位状态机上验证。本轮没有重跑全部实验选项。

构建从 Scala C2 开始，动态提取字段，生成 C4 和 D2，再对本次映射执行 D3 至 D6。仅复用两组带模型散列的联合无关项。源 RTL 变化时重新计算字段掩码，消费端模型变化时重新计算映射掩码。每次都证明实际字段替换、复证映射掩码，并对最终布线的消费端和独立译码模块做 SAT 检查。默认只对 D2 和最终 D6 进行 FPGA 构建，不需要实验工作树或旧版网表。

## 实测结果

双列按 CPU / 整机排列。E 和 D6 均由本次代码构建。E 使用原有布局，D6 使用普通布局和读地址约束，两者的 CLS 与时序差异也包含布局影响。

| 指标 | 旧 E 流程 | 默认 D6 |
| --- | ---: | ---: |
| LUT | 476 / 715 | 441 / 671 |
| FF | 50 / 178 | 50 / 178 |
| ALU | 32 / 67 | 32 / 67 |
| MUX | 99 / 123 | 99 / 123 |
| LUT + ALU + MUX | 607 / 905 | 572 / 861 |
| CLS | 276 / 427 | 275 / 425 |
| DSP | 0 / 0 | 0 / 0 |
| BSRAM | 2 / 8 | 2 / 8 |
| 整机 Fmax | 17.239 MHz | 18.420 MHz |

D6 的 170 个完整译码 LUT 含 34 个交换与门控 LUT。整机建立和保持违例均为零。去掉生成时间后，D6 审计网表与上轮实际跑分的网表完全一致。本轮重新运行 C2 分层 RTL 的 RV32IC + Zmmul 固件，结果与上一轮 D6 网表一致。

| 固件 | 计分周期 | 退休指令 | 每 MHz | 按 18.420 MHz 折算 |
| --- | ---: | ---: | ---: | ---: |
| CoreMark `-O3` | 700,598 | 250,881 | 1.427352 | 26.292 |
| Dhrystone 100 次 | 73,826 | 36,213 | 0.770937 | 14.201 DMIPS |

### 标准单元映射

后续构建已改为直接评估 [D6 最终网表](asic_v6.1.3_d6_area.md)。本节保留发布时的 C2 结果，可通过 `--source rtl` 重现。

GE 统计使用 `MuraxJtag.v` 的 Scala C2 分层 RTL。D6 的 170 LUT 属于 FPGA 原语映射。下表不将其换算为 GE。排除 6 个 SP、PLL、JTAG 硬宏，寄存器堆分别单列和展开。E 取自 [V6.1.2 报告](asic_v6.1.2_rvc_e.md)。

| 工艺 | E 单列 RF | V6.1.3 单列 RF | E 展开 RF | V6.1.3 展开 RF |
| --- | ---: | ---: | ---: | ---: |
| Nangate45 | 2007 / 3682 | 1988 / 3662 | 15455 / 17130 | 15449 / 17123 |
| SAED32/28 RVT | 1854 / 3384 | 1868 / 3399 | 11756 / 13287 | 11654 / 13185 |
| SkyWater 130 nm | 2065 / 3712 | 2077 / 3723 | 16059 / 17705 | 16086 / 17732 |

## 复现与交付核验

从根目录使用空构建目录执行。混合指令镜像按 [RVC 验证步骤](asic_v6.1.0_rvc.md) 准备。本次复用已验证镜像。另行复建时用新的打包路径，避免覆盖正式交付件。

```powershell
./script/asic/build.ps1 -CompressedEnable
./script/asic/build.ps1 -CompressedEnable -InterruptEnable -SkipArea
./script/asic/test_rvc.ps1
./script/asic/firmware.ps1 -CompressedEnable -CoreMarkO3
$d = 'build/asic_v613_rvc_d6_soc'
python -B script/asic/benchmark.py $d --coremark-o3
python -B script/asic/nangate45.py $d --tech saed32
python -B script/asic/nangate45.py $d --tech sky130
python -B script/asic/package_rvc.py --out build/repacked613
python -B tests/asic/rvc_d6_test.py --dist build/repacked613
```

`test_rvc.ps1 -SkipIrq` 可只测无中断版。`-RvcLegacyE` 可用于构建、固件及仿真入口。打包需要保留同一次构建的 `_work` 目录。本次验证了两个 ZIP 及包内各文件的 SHA-256，解压后分别仿真 C2、C4、D2，编译所有独立译码器，再从 Gowin 包重建位流。去除时间戳后的布线网表与正式构建一致。
