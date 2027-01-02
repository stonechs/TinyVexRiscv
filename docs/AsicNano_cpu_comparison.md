# AsicNano、VexRiscv Micro、SERV、QERV 与 Cortex-M 的性能及资源对比

## 独立 CPU 总览

![独立 CPU 对比。AsicNano RVI 的 SKY130 HD 逻辑门数和 FF 最少，SERV RVI 的 LUT 最少。两种 SERV 的专用 ALU 均为零。两种 AsicNano 的 CoreMark/MHz 并列最高，Micro 的 DMIPS/MHz 最高。](asic_reports/asic_v6.1.8_standalone_comparison.svg)

红色标出七组配置中各项资源的最低值和各项跑分的最高值，含并列。跑分依次为 CoreMark 和 Dhrystone 的每 MHz 得分。

<details>
<summary>展开可复制的文字表格（最优值加粗）</summary>

| CPU 配置与版本 | ASIC · SKY130 HD（GE） | FPGA · LUT/FF/ALU | 跑分 · CoreMark/MHz / DMIPS/MHz |
|---|---:|---:|---:|
| **AsicNano RVI V6.1.8** | **1,715** | 331/**49**/32 | **1.427352** / 0.770937 |
| **AsicNano RVC V6.1.8** | 2,077 | 424/50/32 | **1.427352** / 0.770937 |
| VexRiscv Micro（RV32I） 2.1.0 · baf7dc82 | 5,733 | 701/373/115 | 0.616570 / **0.816351** |
| SERV（RV32I） 1.4.0 | 1,839 | **208**/164/**0** | 0.026386 / 0.027522 |
| SERV（RV32IC） 1.4.0 | 2,497 | 467/182/**0** | 0.026233 / 0.027089 |
| QERV（RV32I） SERV 1.4.0 | 2,349 | 278/193/16 | 0.086701 / 0.088051 |
| QERV（RV32IC） SERV 1.4.0 | 3,009 | 562/211/16 | 0.085071 / 0.083772 |

</details>

FPGA 列使用独立接口，AsicNano RVC 采用 [S36 独立版](asic_reports/asic_v6.1.8_qcore.md)。ASIC 列统一采用通用映射，AsicNano RVC 使用 C2。ASIC 采用 SKY130 HD，寄存器堆（RF）单列，GE 仅计 CPU 逻辑。**AsicNano RVI 在该库中面积最小**，SAED32 和 Nangate45 下则是 SERV RVI 最小。三库及展开 RF 后的数据见第 3.1 节。另见 [V6.1.8 面积优化对照](#v618-area)。FPGA 采用 Gowin 独立综合结果。Cortex-M 的厂商数据另列于第 5 节。

2027-01-02 · AsicNano V6.1.8（发布基线 `b71bfab3`，独立 S36 优化 `4322ff56`）· PC13，无中断。本文将独立 CPU 综合、正式 SoC 实现和 Arm 厂商参考值分开列出。GE 表示以各库最小二输入与非门归一化的等效门数，RF 表示整数寄存器堆。

**VexRiscv Micro 和原先对比的 QERV 均为纯 RV32I（RVI）配置。** 本次补测 1 位 SERV 的 RVI、RVC 两种配置和 4 位 QERV 的 RVC 配置，并复测 QERV RVI。文中 RVC 代表启用压缩指令扩展的 RV32IC。Micro、SERV 和 QERV 的测试配置均使用软件乘法。AsicNano 的 RVI 和 RVC 配置均带 Zmmul 硬件乘法。

## 结论

- **跑相同的 RV32I Dhrystone 二进制时，Micro 最快。** Micro、AsicNano RVI、QERV RVI、SERV RVI 的 100 次迭代分别消耗 69,719、73,826、646,392、2,068,000 个周期。AsicNano 比 Micro 多用 5.9% 的周期，同频吞吐为 QERV 的 8.76 倍、SERV 的 28.01 倍。
- **本地测试的 RISC-V 核中，AsicNano 的 CoreMark 同频吞吐最高。** 它有多周期硬件乘法，达到 1.427352 CoreMark/MHz，约为 Micro 的 2.31 倍、QERV RVI 的 16.46 倍。这里同时包含指令集和生成代码的差异，不能把增益全部归给流水线。
- **最小面积取决于 RF 的实现。** 在 SAED32 通用映射下，RF 单列时 SERV RVI 最小，1,507 GE，较 AsicNano RVI 少 69 GE。RF 展开时 QERV RVI 最小，10,170 GE。Gowin 独立综合中，SERV RVI 的 LUT 最少（208），AsicNano RVI 的 FF 最少（49）。
- **AsicNano 专用映射的收益取决于 RF 口径。** RF 单列时，三套库的 RVI 和 RVC 均节省 3.5%～9.9%。RF 展开后，SAED32 的 RVI 反而增加 11 GE。七组 CPU 的排名仍按通用映射计算。
- **开启 RVC 后，SERV 和 QERV 的 CoreMark 代码缩小 29.69%。** 两个核分别增加 259、284 LUT 和 585、641 SAED32 GE（RF 单列）。两项跑分都因额外取指而略降，详见第 3.4 节。

## 1. 测试配置

| CPU | 来源与取值 | 运算及存储特征 |
|---|---|---|
| AsicNano RVI | [V6.1.8](asic_reports/asic_v6.1.8.md)，关闭压缩指令和中断，独立 FPGA 和 ASIC 综合复测，跑分沿用 [V6.0.41 默认配置](asic_reports/asic_v6.0.41.md) 的测量结果 | RV32I + Zmmul，PC13，普通指令两周期，乘法与移位共用数据通路 |
| AsicNano RVC | [V6.1.8](asic_reports/asic_v6.1.8.md)，开启压缩指令，关闭中断，独立 FPGA 采用 S36，ASIC 对比采用 C2，跑分经独立 CPU 复测 | RV32IC + Zmmul，PC13，正式 Gowin 采用 S36，发布版 ASIC 采用 C2-GE |
| VexRiscv Micro（RV32I） | [上游 GenMicroNoCsr](https://github.com/SpinalHDL/VexRiscv/blob/baf7dc82f855eddaf5b0a20a6802c526f127e38a/src/main/scala/vexriscv/demo/GenMicroNoCsr.scala)，本地 upstream 为 `baf7dc82`，SpinalHDL 1.13.0 | RV32I，无独立 MEM/WB 级，无旁路、CSR、硬件乘法及压缩扩展，顺序移位。为匹配固件仅将复位入口从 0x80000000 改到 0 |
| SERV（RV32I / RV32IC） | [SERV 1.4.0](https://github.com/olofk/serv/blob/1.4.0/serv.core)，本地标签指向 `7d9cde4e` | 每拍处理 1 位，W=1，RF_WIDTH=2 |
| QERV（RV32I / RV32IC） | 同一版本的 4 位模式 | 每拍处理 4 位，W=4，RF_WIDTH=8 |

SERV 和 QERV 均使用 [`serv_rf_top`](https://github.com/olofk/serv/blob/1.4.0/rtl/serv_rf_top.v)，保留 32 个寄存器，采用 MINI 复位，PRE_REGISTER=1，WITH_CSR、MDU、DEBUG 均为 0。同一位宽下只切换 COMPRESSED，ALIGN 随之从 0 变为 1。未穷举所有参数。Micro 使用本轮生成的 RTL。AsicNano 的 PC13 限制了指令地址范围，其余三个核沿用完整地址运算。

## 2. 跑分及计时

| CPU | CoreMark 周期 | CoreMark/MHz | Dhrystone 100 次周期 | DMIPS/MHz |
|---|---:|---:|---:|---:|
| **AsicNano RVI** | **700,598** | **1.427352** | 73,826 | 0.770937 |
| AsicNano RVC | 700,598 | 1.427352 | 73,826 | 0.770937 |
| VexRiscv Micro（RV32I） | 1,621,876 | 0.616570 | **69,719** | **0.816351** |
| SERV（RV32I） | 37,898,455 | 0.026386 | 2,068,000 | 0.027522 |
| SERV（RV32IC） | 38,119,475 | 0.026233 | 2,101,010 | 0.027089 |
| QERV（RV32I） | 11,533,848 | 0.086701 | 646,392 | 0.088051 |
| QERV（RV32IC） | 11,754,868 | 0.085071 | 679,402 | 0.083772 |

**软件口径。** 使用 AsicNano [正式构建参数](../script/fpga/firmware.ps1)、[裁剪后的主程序](../tests/benchmarks/sources/coremark/coremark_main_compact.c)与原有 list、matrix、state 和 CRC 逻辑。CoreMark 用 Clang 23.1.5、ILP32、`-O3 -flto`，一次迭代。Dhrystone 用 xPack GCC 15.2.0、`-O3 -fno-inline`，100 次。最终结果未加 `-fno-unroll-loops`。两项都是 RTL 短测，CoreMark 未满足正式计分时长。

- AsicNano RVI 采用 `rv32i_zmmul`，固件与正式版逐字节相同，计时段执行 9,468 条乘法指令。RVC 引用正式 `rv32ic_zmmul` 结果。
- Micro、SERV RVI 和 QERV RVI 共用 `rv32i` 镜像。SERV RVC 和 QERV RVC 共用 `rv32ic` 镜像。两组均由 libgcc 提供软件乘法。Dhrystone 的 RVI、RVC 镜像分别与 AsicNano 对应模式的二进制逐字节相同。
- 同一裁剪源码下，RVI + Zmmul 的 CoreMark 代码段为 8,012 B，纯 RV32I 为 8,260 B，差 248 B。其中 `__mulsi3` 占 36 B，`core_bench_matrix` 从 1,304 B 增至 1,488 B。纯 RV32I 超过板上 8 KiB 指令容量 68 B。
- Micro、SERV 和 QERV 的测试台使用 16 KiB 指令存储模型，以容纳纯 RV32I CoreMark。保留原数据地址，分别提取 `.text` 和 `.rodata/.data` 供独立的哈佛存储端口读取。纯 RV32I CoreMark 的两个地址空间在 0x2020 至 0x2043 重叠，不可拼成一份统一存储镜像。压缩版能放入 8 KiB。没有扩大 AsicNano 的指令 RAM。测试存储器不计入独立 CPU 面积。

**计时口径。** Verilator 5.055 仿真。AsicNano 使用[整机测试台](../tests/fazy/benchmark_ram_tb.v)。Micro、SERV 和 QERV 的指令、数据读均在请求下一拍返回，Micro 写命令直接接受，SERV 和 QERV 依 Wishbone 返回 ACK。不同总线握手产生的周期差计入结果。读取 `0xE0000018` 两次计时，核对间隔与固件写回周期完全一致。结果状态为 `0x80000000`，错误详情为 0。CoreMark 核对三项 CRC，Dhrystone 核对程序自检。

每 MHz 分数按 `1,000,000 / CoreMark 周期` 和 `100,000,000 / (1,757 × Dhrystone 周期)` 计算。同频比值不能直接预测各自在最高频率下的吞吐。

## 3. 同流程独立 CPU 综合

### 3.1 ASIC 等效门数

每格为 **RF 单列 / RF 展开**，两种口径均不含指令 RAM、数据 RAM、外设、PLL 或 JTAG。单列时保留一块未计价的同步 RF 存储器，适合评估有专用存储宏的设计。展开时将存储位、读选择与写译码映射成标准单元。

| CPU | SAED32 RVT SS | Nangate45 | SKY130 HD |
|---|---:|---:|---:|
| AsicNano RVI | 1,576 / 11,289 | 1,743 / 15,397 | **1,715** / 15,613 |
| AsicNano RVC（C2） | 1,876 / 11,832 | 2,043 / 15,492 | 2,077 / 16,097 |
| VexRiscv Micro（RV32I） | 4,633 / 14,665 | 5,152 / 17,834 | 5,733 / 18,462 |
| SERV（RV32I） | **1,507** / 10,308 | **1,719** / **12,656** | 1,839 / **12,248** |
| SERV（RV32IC） | 2,092 / 10,949 | 2,338 / 13,299 | 2,497 / 12,905 |
| QERV（RV32I） | 1,896 / **10,170** | 2,189 / 12,718 | 2,349 / 12,809 |
| QERV（RV32IC） | 2,537 / 10,754 | 2,839 / 13,320 | 3,009 / 13,464 |

同一独立 CPU 接口保留取指、数据地址、字节掩码、写数据与响应信号，关闭调试和总线错误注入。Yosys 0.71+50 + ABC 使用[项目的通用映射流程](../script/asic/nangate45.ys)，统一展平、优化和映射，未启用 AsicNano 专用的全加器重构。各库均使用[项目锁定的 Liberty 和面积校验](../script/asic/nangate45.py)。核对单列时恰有一个 RF，AsicNano 和 Micro 是 32 × 32、2 读 1 写，SERV 为 512 × 2、QERV 为 128 × 8，均为 1 读 1 写。各核均有 1,024 位。展开后检查没有遗漏的未计价单元。各库按最小 NAND2 归一化，只在同库内比较。

以 SAED32 为例，AsicNano RVI 的逻辑 GE 比 Micro 少 66.0%，比 QERV RVI 少 16.9%，比 SERV RVI 多 4.6%。展开 RF 后，比 Micro 少 23.0%，比 QERV RVI 多 11.0%，比 SERV RVI 多 9.5%。只看压缩配置时，AsicNano C2 的逻辑 GE 在三种库中均最少，展开 RF 后则都高于 SERV 和 QERV。

<a id="v618-area"></a>

#### V6.1.8 独立 CPU 面积优化对照

2027-01-01 复测，PC13、无中断。每行固定指令集、RTL、`qcore` 总线接口和工艺库。两组面积均按 **RF 单列 / RF 展开** 排列，单位为 GE。变化率按取整前的 GE 计算，负值表示节省。这里仅比较标准单元综合结果，未做驱动修复或布局布线。

| 工艺库 | 配置 | 通用映射 | 专用映射 | RF 单列变化 | RF 展开变化 |
|---|---|---:|---:|---:|---:|
| SKY130 HD | RVI | 1,715 / 15,613 | 1,654 / 15,430 | -3.5% | -1.2% |
| SKY130 HD | RVC（C2） | 2,077 / 16,097 | 1,943 / 15,891 | -6.5% | -1.3% |
| Nangate45 | RVI | 1,743 / 15,397 | 1,578 / 15,181 | -9.5% | -1.4% |
| Nangate45 | RVC（C2） | 2,043 / 15,492 | 1,870 / 15,262 | -8.5% | -1.5% |
| SAED32 RVT SS | RVI | 1,576 / 11,289 | 1,442 / 11,300 | -8.5% | +0.1% |
| SAED32 RVT SS | RVC（C2） | 1,876 / 11,832 | 1,690 / 11,472 | -9.9% | -3.0% |

通用映射使用 Yosys 默认 ABC 流程。专用映射复用项目的 [C2-GE 策略](../script/asic/nangate45.py)，将 32 位加减器绑定到库内全加器，同时调整 ABC 映射参数。SKY130 HD 和 SAED32 使用 `k5_area_full`，Nangate45 使用 `k4_depth_full`。RVI 全程关闭压缩指令。

##### SAED32 的额外优化 E_post

`E_post` 在映射后运行 ABC 的 `mfsmap`。本轮只在 SAED32 RVT SS 上测试。下表每行固定一种 RF 实现，粗体标出该行最小面积，单位为 GE。

| 配置 | RF | 通用映射 | 通用映射 + E_post | 专用映射 | 专用映射 + E_post |
|---|---|---:|---:|---:|---:|
| RVI | 单列 | 1,576 | 1,516 | 1,442 | **1,425** |
| RVI | 展开 | 11,289 | **11,230** | 11,300 | 11,273 |
| RVC（C2） | 单列 | 1,876 | 1,795 | 1,690 | **1,636** |
| RVC（C2） | 展开 | 11,832 | 11,674 | 11,472 | **11,421** |

**RF 单列时**，在专用映射上追加 `E_post`，RVI 再节省 17 GE，RVC 再节省 54 GE。**RF 展开时**，RVI 的最小值来自通用映射加 `E_post`（11,230 GE），RVC 的最小值来自专用映射加 `E_post`（11,421 GE）。这些结果仅反映独立 CPU 的面积，本轮未重测时序或跑分。

### 3.2 独立 CPU 资源与同频跑分

Gowin Education 1.9.11.03，GW1NSR-LV4CQN48PC6/I5。七组都运行独立 CPU 的 `run syn`，读取 `cpu_syn_rsc.xml` 中 `cpu` 子层次的递归合计。

| CPU | LUT/FF/ALU | BSRAM | SAED32 GE | CoreMark/MHz | DMIPS/MHz |
|---|---:|---:|---:|---:|---:|
| AsicNano RVI | 331/49/32 | 2 | 1,576 | **1.427352** | 0.770937 |
| AsicNano RVC | 424/50/32 | 2 | 1,876 | **1.427352** | 0.770937 |
| VexRiscv Micro（RV32I） | 701/373/115 | 2 | 4,633 | 0.616570 | **0.816351** |
| SERV（RV32I） | 208/164/0 | 1 | **1,507** | 0.026386 | 0.027522 |
| SERV（RV32IC） | 467/182/0 | 1 | 2,092 | 0.026233 | 0.027089 |
| QERV（RV32I） | 278/193/16 | 1 | 1,896 | 0.086701 | 0.088051 |
| QERV（RV32IC） | 562/211/16 | 1 | 2,537 | 0.085071 | 0.083772 |

七组配置均未使用 DSP Core。SAED32 GE 采用第 3.1 节的 RF 单列口径，跑分来自第 2 节的 RTL 仿真。

**V6.1.8 独立 CPU 复测（2027-01-02）**。固定 PC13、关闭中断，所有 AsicNano 配置使用相同的 `qcore` 接口。RVI 顶层为 363 LUT，CPU 占 331。RVC 独立 CPU 从 C2 的 528 LUT，经 D2 的 476、F2-E 的 438，降至 S36 的 **424 LUT**，累计减少 104 LUT（19.7%）。S36 顶层为 456 LUT。开启压缩指令净增 **93 LUT、1 FF**，仍使用 32 ALU、2 BSRAM、0 DSP。

[独立测试与方法](asic_reports/asic_v6.1.8_qcore.md)记录了六项 SAT 检查和四组同固件短测。CoreMark `-O3` 均为 700,598 周期，Dhrystone 100 次均为 73,826 周期。S36 只改变此处的 FPGA 结果，三套 ASIC 库仍使用独立 C2 输入。

AsicNano 的读数据通路使用 Gowin 专用 MUX。直接把数据接到独立顶层输入会触发 CK3001。全部独立测试顶层均用 32 个恒等 LUT1 驱动读数据，表中只取 CPU 子层次，已排除这 32 个顶层 LUT。SERV 和 QERV 的 `serv_rf_ram_if.v` 第 100 行分别有截断至 5 位、3 位的告警，保留标签原始 RTL。SERV 的 ALU 栏为 0 表示未使用 Gowin 专用算术单元。结果为综合统计，另用辅助引脚封装检查网表，没有对原独立顶层进行时序签核，因此不列独立核 CLS、专用 MUX 数和 Fmax。

### 3.3 单位资源吞吐

按上述独立 CPU 的整数 GE 和 LUT 计算。CoreMark 包含硬件乘法能力的差异。比较基础指令效率时优先看使用相同 Dhrystone 镜像的各核 RVI 配置。

| CPU | CoreMark/MHz/千 GE（RF 单列） | CoreMark/MHz/千 GE（含 RF） | DMIPS/MHz/千 GE（RF 单列） | CoreMark/MHz/百 LUT |
|---|---:|---:|---:|---:|
| **AsicNano RVI** | **0.9057** | **0.1264** | **0.4892** | **0.4312** |
| AsicNano RVC | 0.7608 | 0.1206 | 0.4109 | 0.3366 |
| VexRiscv Micro（RV32I） | 0.1331 | 0.0420 | 0.1762 | 0.0880 |
| SERV（RV32I） | 0.0175 | 0.0026 | 0.0183 | 0.0127 |
| SERV（RV32IC） | 0.0125 | 0.0024 | 0.0129 | 0.0056 |
| QERV（RV32I） | 0.0457 | 0.0085 | 0.0464 | 0.0312 |
| QERV（RV32IC） | 0.0335 | 0.0079 | 0.0330 | 0.0151 |

GE 效率均按 SAED32 通用映射计算。百 LUT 指标没有对 FF、ALU、BSRAM 加权，适合查找 LUT 受限时的候选方案。

### 3.4 开启 RVC 的增量成本

下表用同一核的 RV32IC 配置减去 RV32I 配置。采用第 3 节独立 CPU 综合结果，GE 按 **RF 单列 / RF 展开** 排列，增量取表内整数之差。三个核的 BSRAM 和 DSP Core 用量均不变。

| CPU | ΔLUT/FF/ALU | ΔCoreMark/MHz | ΔSAED32 GE | ΔNangate45 GE | ΔSKY130 HD GE |
|---|---:|---:|---:|---:|---:|
| AsicNano | +93/+1/0 | 0.00% | +300 / +543 | +300 / +95 | +362 / +484 |
| SERV | +259/+18/0 | −0.58% | +585 / +641 | +619 / +643 | +658 / +657 |
| QERV | +284/+18/0 | −1.88% | +641 / +584 | +650 / +602 | +660 / +655 |

SERV 和 QERV 增加的 18 个 FF 中，17 个归入取指对齐模块，1 个归入压缩译码模块。按 Gowin 层次统计，SERV 的对齐、压缩译码、立即数译码分别增加 52、85、125 LUT，其余逻辑净减 3 LUT。QERV 分别增加 53、184、46 LUT，其余逻辑净增 1 LUT。综合可能跨模块重分配逻辑，应比较 CPU 合计。AsicNano 正式 SoC 中归属 CPU 的增量见第 4 节，为 +97 LUT、+1 FF、+140 / +201 SAED32 GE，包含正式流程的额外优化。

**代码体积。** 只统计 ELF 的 `.text` 字节数，不含数据、填充至 RAM 容量的空间或 ELF 文件头。两种程序均沿用第 2 节的裁剪和优化参数。

| 固件组 | CoreMark，RVI → RVC | 缩小 | Dhrystone，RVI → RVC | 缩小 |
|---|---:|---:|---:|---:|
| AsicNano（含 Zmmul） | 8,012 → 5,742 B | 28.33% | 2,640 → 1,864 B | 29.39% |
| SERV、QERV（软件乘法） | 8,260 → 5,808 B | 29.69% | 2,640 → 1,864 B | 29.39% |

**同频性能。** 增量为各自运行 RVC 与 RVI 镜像的周期差，分数变化按 RVI 周期除以 RVC 周期再减 1 计算。AsicNano 采用第 2 节的正式测试记录。

| CPU | CoreMark 周期增量 | CoreMark/MHz 变化 | Dhrystone 周期增量 | DMIPS/MHz 变化 |
|---|---:|---:|---:|---:|
| AsicNano | 0 | 0.00% | 0 | 0.00% |
| SERV | +221,020 | −0.58% | +33,010 | −1.57% |
| QERV | +221,020 | −1.88% | +33,010 | −4.86% |

**为什么两个串行核的周期增量相同？** 对每个核分别跑三组组合。关闭 C 跑 RV32I、开启 C 跑同一 RV32I 镜像，两项测试的周期数均完全相同。开启 C 再换成 RV32IC 镜像，计时窗口内的取指统计如下，SERV 和 QERV 的计数逐项一致。

| 程序 | 两种镜像各自完成的指令取回次数 | RVC 镜像中 16 位指令数 | RVC 镜像中 PC[1]=1 次数 | 外部取指请求，RVI → RVC |
|---|---:|---:|---:|---:|
| CoreMark | 658,463 | 105,206 | 110,510 | 658,463 → 768,973 |
| Dhrystone | 36,213 | 22,107 | 16,505 | 36,213 → 52,718 |

[SERV 1.4.0 的取指对齐器](https://github.com/olofk/serv/blob/1.4.0/rtl/serv_aligner.v)在 PC[1]=1 时读取两个相邻的字，即使当前指令只有 16 位也会再读一次。本测试台每次额外请求占两拍。CoreMark 的 110,510 × 2 和 Dhrystone 的 16,505 × 2 恰好等于实测增加的周期。QERV 的基础周期数更少，因此同样的额外取指对其吞吐影响更大。不同存储器响应延迟下，损失比例会变化。

## 4. AsicNano 正式实现对照

前面的独立 CPU 约束与正式 SoC 不同。独立 CPU 保留通用总线输出，正式 SoC 可以利用实际消费端简化部分逻辑。压缩版还使用专门的 FPGA 译码网络和 ASIC 映射流程。下表引用正式报告，按 **CPU / 整机** 排列。

| 指标 | [RVI 默认版](asic_reports/asic_v6.0.40.md) | [RVC V6.1.8](asic_reports/asic_v6.1.8.md) |
|---|---:|---:|
| LUT | 303 / 516 | 400 / 630 |
| FF | 49 / 177 | 50 / 178 |
| ALU | 32 / 67 | 32 / 67 |
| 专用 MUX | 98 / 122 | 99 / 123 |
| LUT + ALU + MUX | 433 / 705 | 531 / 820 |
| CLS（CPU 含共享位置） | 186 / 328 | 257 / 401 |
| BSRAM | 2 / 8 | 2 / 8 |
| DSP Core | 0 / 0 | 0 / 0 |
| SAED32 GE，RF 单列 | 1,504 / 2,945 | 1,644 / 3,113 |
| SAED32 GE，RF 展开 | 11,229 / 12,676 | 11,430 / 12,900 |
| Nangate45 GE，RF 单列 | 1,635 / 3,236 | 1,825 / 3,443 |
| Nangate45 GE，RF 展开 | 15,300 / 16,902 | 15,209 / 16,827 |
| SKY130 HD GE，RF 单列 | 1,699 / 3,267 | 1,882 / 3,519 |
| SKY130 HD GE，RF 展开 | 15,563 / 17,134 | 15,824 / 17,460 |
| 整机 Gowin 摘要 Fmax | 26.382 MHz | 23.757 MHz |
| 正式构建通过的 STA 目标 | 25.62 MHz | 23.75 MHz |

正式整机 GE 排除 6 个 SP、GW_JTAG 和 PLLVR 硬宏。RVC 保留下一次取指建立检查的独立豁免，RF 地址裕量仅 0.002 ns。表中频率并非板级实测。本轮未替换整机内核，未为 Micro、SERV 或 QERV 推算 SoC 成本。

## 5. Cortex-M 商业 IP 参考

| CPU | 面积资料 | CoreMark/MHz | DMIPS/MHz |
|---|---|---:|---:|
| [Cortex-M0](https://documentation-service.arm.com/static/620541ff0ca305732a3a5c1e#page=6) | [Arm 180 nm ULL 资料](https://documentation-service.arm.com/static/5ed4b64fca06a95ce53f9153#page=2)给出低于 12,000 门的实现 | 2.25 | 0.87 |
| [Cortex-M3](https://developer.arm.com/-/media/Arm%20Developer%20Community/PDF/Processor%20Datasheets/Arm%20Cortex-M3%20Processor%20Datasheet.pdf?hash=3B8331E80EAFF9A54820052F1B82D818&revision=9f0ebb42-4bcb-4ba4-879b-4f6b2a1f6ab7#page=9) | [Arm 发布资料](https://www.globenewswire.com/news-release/2004/10/19/317281/2693/en/ARM-Introduces-The-Cortex-M3-Processor-To-Deliver-High-Performance-In-Low-Cost-Applications.html)给出约 33,000 门的中央核心 | 3.34 | 1.25 |

Arm 数据手册的 PPA 章节把最小配置与性能数字分开列出。M0 的最小配置为 1 个 IRQ、32 周期小乘法器、关闭调试和 WIC。M3 的最小配置关闭 MPU、调试与跟踪，保留 1 个 IRQ。厂商跑分未确认对应上述最小配置，门数也来自不同实现，不能拼成同配置的单位面积跑分。两款 Arm 均未在本机重综合或仿真。

## 6. 核验与复测

**S36 独立版**使用 V6.1.8 的完整 FPGA 构建目录及同名 `_work`。在仓库根目录运行 `python -B script/fpga/qcore/adapt.py`，读取 `build/qcore618/D/impl/gwsynthesis/cpu_syn_rsc.xml` 的 `cpu` 行。[四组复现命令](asic_reports/asic_v6.1.8_qcore.md#复现)

**原始 RVI 和 C2 对照**在项目根目录运行以下命令。两组分别将生成的 `raw/MuraxJtag.v` 和寄存器堆初始化文件放入对应的 `syn/`，复用下述实验目录中 `buf/<模式>/` 的 `top.v`、`cpu.gprj`、`cpu.tcl`，在 `syn/` 运行 `gw_sh.exe cpu.tcl`。报告位于 `build/standalone618/<模式>/syn/impl/gwsynthesis/cpu_syn_rsc.xml`。

```powershell
./script/fpga/extract_decode.ps1 -GenerateOnly -Uncompressed -OutputDirectory build/standalone618/rvi
./script/fpga/extract_decode.ps1 -GenerateOnly -OutputDirectory build/standalone618/rvc
```

独立 ASIC 复测使用同一份 `raw/` 输入和原实验 `cell/<工艺>/<模式>/` 的 `top.v`、`map.ys`。在执行 `yosys -Q -s map.ys` 前，按下表选择 [ABC 脚本](../script/asic/nangate45.py)和[全加器绑定选项](../script/asic/ge_map.py)。

| 本地目录 | 映射配置 | `recipe` 的 source / profile | 显式绑定全加器 |
|---|---|---|---|
| `base` | 通用 | 直接使用 Yosys 默认 ABC 脚本 | 否 |
| `ge` | 专用 | `c2-ge` / `default` | 是 |
| `post` | 通用 + E_post | `rtl` / `E_post` | 否 |
| `ge_post` | 专用 + E_post | `c2-ge` / `E_post` | 是 |

本地结果位于 `build/standalone618/area/<工艺>/<模式>/<配置>/result.json`，汇总见 `build/standalone618/summary.csv`，核验记录见 `build/standalone618/audit.log`。16 组配置各检查 RF 单列、展开两种网表，32 次 ABC 组合等价检查全部通过。8 组专用映射均通过单比特全加器 SAT 验证。核验时单独确认加减器的 32 个显式绑定实例，ABC 在其他逻辑中额外选用的全加器也计入面积。

原对比测试使用本地独立目录 `D:\2026work\Vex\experiments\compare618`。下列命令在该目录执行，依赖已生成的 Micro RTL、本地 SERV 1.4.0 源码、AsicNano 正式构建和本机工具链。辅助脚本与日志保留在实验目录，本文未将其安装到正式构建流程。

```powershell
./official.ps1 -CoreMarkO3
./strict.ps1 -Rv32i
python -B ../../asic_worktree/script/fpga/benchmark.py strict --coremark-o3
python -B strictbench.py micro qerv
python -B map.py saed32 nangate45 sky130
python -B buf.py
Set-Location serial
./firmware.ps1 -Rv32i
./firmware.ps1 -CompressedEnable -CoreMarkO3
python -B run.py qerv_c serv_c serv_i qerv_i
python -B synth.py gw saed32 nangate45 sky130
```

`official.ps1` 保留正式 CoreMarkO3 参数并隔离输出路径。`strict.ps1` 对纯 RV32I 使用相同的优化参数，单独放宽仿真指令空间及分离镜像。直接运行项目原有的 `-Rv32i` 控制组会选用 `-Os`，与本次测试不同。

| 证据 | 实验目录相对位置 |
|---|---|
| AsicNano RVI 运行与计时 | `strict/bench/o3_results.json` |
| Micro、QERV 原始日志 | `strict/{micro,qerv}{coremark,dhrystone_100}.log` |
| 计时与总线模型 | `tb.sv`、`q.v`、`Micro.v` |
| 标准单元库结果及映射脚本 | `cell/<工艺>/<核>/result.json`、`map.ys` |
| Gowin 独立综合 | `buf/<核>/impl/gwsynthesis/cpu_syn_rsc.xml` |
| SERV、QERV 补测及取指计数 | `serial/{serv_i,serv_c,qerv_i,qerv_c}/<架构>_<程序>.log`、`serial/tb.sv` |
| 补测固件 | `serial/strict/firmware_{rv32i,rv32ic}/` |
| 补测 GE 与 FPGA 资源 | `serial/cell/<工艺>/<核>/result.json`、`serial/buf/<核>/impl/gwsynthesis/cpu_syn_rsc.xml` |

<details>
<summary>正式测试镜像的 SHA-256</summary>

| 文件 | SHA-256 |
|---|---|
| RVI + Zmmul CoreMark | `0f1be84459c3a51739b5cb4f05d274b4c6a14e39c23453402beb3e2c479d1132` |
| 纯 RV32I CoreMark 指令 | `312a9604db9ee865deaf505a056dcb5477c733f2e7007d1c167a38f85b90e77e` |
| 纯 RV32I CoreMark 数据 | `15d5b9a239b767e3d5a0e85458bf1e15a67565b3c4dc9c2bebffeea26bbc0c93` |
| SERV、QERV RV32IC CoreMark 指令 | `39f5b0bdb7c5bd89528eb46071bbb67dfef0ec7dd0d025b3af03c8038afe1694` |
| SERV、QERV RV32IC CoreMark 数据 | `15d5b9a239b767e3d5a0e85458bf1e15a67565b3c4dc9c2bebffeea26bbc0c93` |
| 四核 RVI 共用的 Dhrystone | `cc3ee4002ce57641b5e7ac394f3238ec72d7707876519ba177261468a24400c8` |
| AsicNano、SERV、QERV RVC 共用的 Dhrystone | `fb1190e423f2a0d6b8cf38600d8ad10c2ced9b72db15af7e4a6ca2df500840e4` |

</details>
