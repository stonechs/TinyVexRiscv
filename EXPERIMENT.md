# 共享 PC 加法器的 27 MHz 实验

2026-12-28，exp/area4861-compact27，基线为 area V4.8.61（fb981680）。目标是保持 PC 和整数运算资源复用、取指和旁路流水不变，整机尽量不增加 LUT，27 MHz 建立与保持均通过。独立实验，未替换正式交付件，未上板。

## 结果

GW1NSR-LV4CQN48PC6/I5，Gowin Education 1.9.11.03，CPU 为综合 XML 的 system_cpu，整机为布线报告。与基线逐字节对照，系统 SDC、CoreMark 和 Dhrystone 镜像一致。没有增加时序例外，PLL 和约束均为 27 MHz。

| 指标 | V4.8.61 | final27 | 变化 |
|---|---:|---:|---:|
| CPU LUT / FF / ALU | 487 / 102 / 10 | 487 / 102 / 11 | 0 / 0 / +1 |
| 整机 LUT / FF / ALU | 693 / 231 / 43 | 693 / 231 / 44 | 0 / 0 / +1 |
| CLS | 540 | 549 | +9 |
| BSRAM / DSP | 8 / 2 | 8 / 2 | 0 / 0 |
| Fmax MHz | 25.608 | 27.007 | +1.399 |
| 建立 / 保持违规端点 | 45 / 0 | 0 / 0 | −45 / 0 |
| 最差建立余量 ns | −2.013 | +0.010 | +2.023 |
| 最差保持余量 ns | +0.558 | +0.708 | +0.150 |

27 MHz 最差建立余量只有 10 ps。三组 37.037 ns 定向约束（数据 RAM、APB、DSP 到指令 RAM）余量分别为 +0.010、+0.146、+0.237 ns。最紧的五条全局建立余量为 +0.010、+0.063、+0.067、+0.163、+0.171 ns。不要将这一结果外推到不同布局、器件或更高板级频率。

## 改动

1. [AreaFetch.scala](src/area/scala/AreaFetch.scala) 保留 PC[12:3] 共用的十位加法器。新增的首个 ALU 以 ADD 模式计算低位所选进位 c 加 1。源码 I1=1、CIN=0，实际布线网表将等价常量交换为 I1=0、CIN=1。c=0 时 COUT=0，c=1 时 COUT=1。后面十个位接专用进位链，整个结构不增加时钟周期。
2. [AreaDatapath.scala](src/area/scala/AreaDatapath.scala) 仅对第 11 位逻辑运算改用已旁路的 RS1，跳过 SRC1 的清零选择器。普通位运算与 BEQ/BNE 使用 RS1，减法时该逻辑 LUT 产生 ~B，CSR 读使用 AND 0。乘移仅把逻辑字的高 11 位接到上半 DSP。算术 A 输入、地址计算、JALR、CSR 写源操作数仍走原有通路。
3. [实验构建脚本](script/compact_pc_27.ps1) 将两个半宏一起从 DSP_R19[1] 移到 DSP_R19[3]，布局 2、布线 2。仅更改实验生成目录内的 CST 和 Tcl。历史脚本与工程不动。

## 逐项对照

布局均为 2。除注明外，第一片数据 RAM 约束在 BSRAM_R10[4]，第二片自由。先用相同基线的 RTL 副本初筛，最终方案由 Scala 复建，位流去掉生成时间后与初筛一致。

| 构建 | DSP 位置 / 布线 | 整机 LUT / ALU | CLS | Fmax MHz | 建立违规端点 |
|---|---|---:|---:|---:|---:|
| 正式基线 | 1 / 1 | 693 / 43 | 540 | 25.608 | 45 |
| 进位改用普通 LUT | 1 / 1 | 692 / 43 | 545 | 25.123 | 60 |
| 两个掩码送入共享进位链 | 1 / 1 | 715 / 44 | 562 | 23.861 | 58 |
| 加一个 ALU 引入低位进位 | 1 / 1 | 693 / 44 | 543 | 24.430 | 66 |
| 加一个 ALU，移动 DSP | 3 / 1 | 693 / 44 | 552 | 26.186 | 35 |
| 同上，换布线 2 | 3 / 2 | 693 / 44 | 552 | 26.189 | 53 |
| 同上，固定第二片数据 RAM 在位置 5 | 3 / 2 | 693 / 44 | 550 | 26.924 | 4 |
| 加一个 ALU，移动 DSP，RS1[11] 直连逻辑 LUT | 3 / 1 | 693 / 44 | 549 | 26.750 | 10 |
| 同上，但直连第 7 和 11 位 | 3 / 1 | 693 / 44 | 557 | 26.114 | 35 |
| 仅改 RS1[11] 和布局布线，沿用原进位输入 | 3 / 2 | 693 / 43 | 554 | 25.571 | 48 |
| **final27，直连第 11 位** | **3 / 2** | **693 / 44** | **549** | **27.007** | **0** |

保持 DSP 位置 3 和布线 2 时，单独保留 RS1[11] 直连为 25.571 MHz，单独保留进位改动为 26.189 MHz，两者一起为 27.007 MHz。进一步尝试的七种 RAM 布局最高 26.387 MHz。改进位入口单独使用时频率下降，最终收益来自 RTL 与布局布线组合。对照中将分支极性前移、DSP 进位直送分支选择等写法部分增加 10 个以上 LUT，未采用。在不直连第 11 位的某次筛选中将两片 RAM 固定到 4、7 时遇到 Gowin PR0004，无有效时序数据，未计入。初筛结果只用于比较布线，功能结论针对最终源码。

## 新关键路径

累计到达时间单位为 ns。原路径进入 PC 高位加法器的 CIN。新路径从数据 RAM 的 DO[2] 经 RS2、移位因子逻辑、低半 DSP、分支修正至 PC 加法器普通输入。STA 追踪的是网表连接，尚未证明同一条指令能激活这段移位与分支组合，不作假路径处理。

| 节点 | 到达时间 |
|---|---:|
| 数据 RAM DO[2] | 3.704 |
| wideMux_45 | 8.828 |
| gowinLut_132 | 11.993 |
| gowinLut_61 | 14.512 |
| execute_AreaMul_row_3_s | 17.422 |
| DSP A[13] / DOUT[33] | 21.933 / 22.198 |
| AreaFetch_redirect_s1 | 28.045 |
| wideMux_9 | 29.994 |
| addSubBit_1 I0 | 31.293 |
| PC[5] SUM | 32.958 |
| 指令 RAM 地址选择 | 35.449 |
| 指令 RAM AD[6] | 37.227 |

数据 RAM 输出后到地址端，最差路径布线合计从 24.052 降至 19.834 ns，单元延迟从 11.493 增至 13.691 ns。起止位不同，不能把差额直接归因于单个单元。建立余量按报告值读取，包含时钟偏斜、建立要求及工具独立舍入。

## 验证与复现

~~~powershell
$env:JAVA_TOOL_OPTIONS='-XX:ActiveProcessorCount=2 -XX:+UseSerialGC -Xmx1250m -XX:TieredStopAtLevel=1'
$env:OSS_CAD_SUITE="$env:LOCALAPPDATA/oss-cad-suite"
./script/compact_pc_27.ps1
python -B script/release_v4861/test.py build/final27 --check-only
python -B tests/compact_pc/rs1_equivalence.py dist/V4.8.61/MuraxJtag.v build/final27/MuraxJtag.v
python -B tests/v4857/regression.py build/final27_test --phase system
python -B tests/v4857/regression.py build/final27_test --report-dir regression_v4858 --reuse-system
~~~

输出在 build/final27。工程沿用 V4.8.61 模板名。布线输出包括未加密的 impl/pnr/MuraxV4.vo、MuraxV4.fs 和 MuraxV4_tr_content.html。生成的处理器 RTL SHA256 为 0a69735a3c427b998c83c5a9cf2a26540fee39ae4bee9dbae91421ae444c72e7。验证使用相同 RTL 和固件的测试副本 build/final27_test，按本机环境配置 LLVM 适配、历史参考目录及板级文件和 RAM 初值的行尾规范化。最后两条命令针对准备好的测试副本。本机可用 ./build/final27_test/run.ps1 复测，测试副本与本机工具链适配脚本不纳入版本库。

[RS1 形式检查](tests/compact_pc/rs1_equivalence.py)比较新旧 RTL 的实际译码和逻辑运算结果，任意旁路输入，覆盖 EX 停顿和连续前进。乘移仅核对实际用到的高 11 位。所有受支持主操作码通过。无约束检查的反例包括浮点操作码 0x53 和 SYSTEM 保留的 funct3=100。此类未支持编码的内部逻辑信号可能不同，不承诺非法指令行为等价。PC 加法和取指等价测试增加 ADD 模式的 ALU 模型。

[回归报告](docs/v4_reports/compact_pc_27_regression.json)覆盖 23 个阶段，37 个用例通过。另跑 DSP 边沿与停顿、寄存结果、加减比较与保持检查，各通过 2048、33792、16384 组。关闭波形。两个测试的 raw、dspRaw 都为 0，周期和退休指令数与 V4.8.61 相同。按频率折算的数据不代表实板跑分。

| RTL 仿真 | 周期 | 退休指令 | 每 MHz | 按 27 MHz 折算 | 按 27.007 MHz 折算 |
|---|---:|---:|---:|---:|---:|
| CoreMark 1 次 | 260113 | 250881 | 3.8445 | 103.80 | 103.83 |
| Dhrystone 100 次 | 38215 | 36213 | 1.4893 DMIPS | 40.21 DMIPS | 40.22 DMIPS |

# V4.8.60 后续实验 · 减少取指选择 LUT

2026-12-28，分支 exp/area4860-pcmux。实验起点为 7f5ad2d7，与正式 V4.8.60（c9310ac5）的 Scala 源码相同。使用实验树内的 V4.8.59 脚本并开启 SharedDspAdd。正式 V4.8.60 保持 703 LUT。本实验不更改正式版本。

## 选择与代价

[取指逻辑](src/area/scala/AreaFetch.scala)对 13 位 PC 的第 12 至 3 位共十位启用专用多路器。直接路径选择预测基址或 EX PC。只有重定向且为 JALR 时选择 RS1。此时内层必定选 RS1，因此另一输入可配到已有偏移 LUT 的输出。低位与进位、静态预测、异常和 RAS 的优先级保持原样。新路径的两个控制信号分别是 redirect 和 redirect && indirect。

按整机 LUT 优先、同 LUT 选高频。最终候选 r1pc1 为 693 LUT、25.608 MHz。只移动正式版的 DSP 到位置 3 时为 703 LUT、26.450 MHz。两者均未满足 27 MHz，未做板级测试。下表中频率均为 Gowin Education 1.9.11.03 布线静态时序，CPU 取综合 XML 的 system_cpu，整机取布线报告。全部保持 CPU 102 FF、整机 231 FF、8 BSRAM 和 2 DSP。

| 构建 | CPU LUT / ALU | 整机 LUT / ALU | CLS | Fmax MHz | 建立 / 保持违规 |
|---|---:|---:|---:|---:|---:|
| 正式 V4.8.60，DSP 位置 1，布局 2 布线 2 | 497 / 10 | 703 / 43 | 543 | 25.081 | 44 / 0 |
| ref3，仅换 DSP 位置 3 | 497 / 10 | 703 / 43 | 546 | 26.450 | 34 / 0 |
| pcmux，仅改 PC 选择 | 487 / 10 | 693 / 43 | 540 | 25.332 | 49 / 0 |
| **r1pc1，新 PC 选择与布线 1** | **487 / 10** | **693 / 43** | **540** | **25.608** | **45 / 0** |
| late，关系比较后置 | 491 / 10 | 696 / 43 | 549 | 22.588 | 146 / 0 |
| cut2，PC 第 2 位并入进位链 | 488 / 11 | 693 / 44 | 542 | 23.200 | 67 / 0 |

r1pc1 的 MUX2_LUT5 从 196 增为 206，MUX2_LUT6 从 38 增为 48。替换 10 个 LUT 后，实际减少 3 个 CLS。未新增流水级或时序例外。数据 RAM、APB、DSP 至指令 RAM 的三组最差建立余量分别为 −2.013、−1.019、−0.987 ns。关键路径仍由数据 RAM 经 Load 格式化、旁路、DSP 比较、分支重定向至取指地址。

| r1pc1 关键节点 | 到达时间 ns |
|---|---:|
| 数据 RAM DO[15] | 3.704 |
| wideMux_68 | 12.246 |
| 低半 DSP C[12] | 22.067 |
| 低半 DSP DOUT[33] | 22.338 |
| AreaFetch_redirect_s1 | 29.080 |
| wideMux_2 | 30.706 |
| PC 加法 SUM[9] | 34.882 |
| 指令 RAM AD[10] | 39.251 |

## 位置与路由对照

GW1NSR-LV4CQN48PC6/I5，时钟及三条最大延迟均为 37.037 ns。表内为 MHz，所有行的布局策略均为 2。单次布线受映射和位置影响，不能把提升全部归因于某个逻辑门。

| 方案 | DSP_R19[0] | DSP_R19[1] | DSP_R19[2] | DSP_R19[3] |
|---|---:|---:|---:|---:|
| 正式逻辑，布线 2 | 24.976 | 25.081 | 25.010 | 26.450 |
| PC 专用选择器，布线 2 | 23.688 | 25.332 | 24.615 | 25.268 |
| PC 专用选择器，布线 1 | 22.878 | 25.608 | 23.991 | 24.926 |

PC 方案布线 2 互换 A/B 半宏时，位置 1 与 3 分别为 24.318 和 24.456 MHz。将系统周期和三组定向延迟一同改为 36、36.5、37 ns，位置 1 分别为 24.416、24.766、25.217 MHz，位置 3 分别为 24.661、24.673、25.373 MHz。正式逻辑位置 2 的 37 ns 对照为 24.322 MHz。最终选择没有放宽约束。

## 验证与复现

在实验工作树运行以下命令。实验脚本默认布线参数已设为 1。生成目录内沿用历史工程名称。所有原始报告位于本工作树 build 下；r1pc1 为选定布线，pcmux 为原始同 RTL 的布线 2。两组的核心 RTL、板级顶层、两种固件、CST 和 SDC 已分别逐字节核对。

~~~powershell
./script/release_v4859/build.ps1 -SharedDspAdd -OutputDirectory build/recheck
python -B tests/dsp_shared/mapping.py build/recheck
python -B tests/v4857/regression.py build/recheck --report-dir regression_v4858
~~~

[回归结果](docs/v4_reports/pcmux_regression.json)共 23 个阶段、37 项用例，均通过。两项形式证明补充 MUX2_LUT6 的真值模型，PC 算术及完整取指等价性通过。仿真关闭波形，先执行 system 阶段，再对同一 RTL 用 --reuse-system 完成其余阶段。生成文件与仿真副本 SHA-256 均为 a9c8fdf68df7055e59b88f79d751a0fa3d07cb35c0fbcd735a0084d16a22e452。参考 RTL 单独核验，使用本机 LLVM、GNU objcopy 和 Make 适配。未做延迟回标。其他逻辑筛选版未执行全回归。

| Verilator 短测 | 拍数 | 退休指令 | 每 MHz | 按 Fmax 25.608 MHz 折算 |
|---|---:|---:|---:|---:|
| CoreMark 单次 | 260113 | 250881 | 3.8445 | 98.45 |
| Dhrystone 100 次 | 38215 | 36213 | 1.4893 DMIPS | 38.14 DMIPS |

两个基准的 raw 和 dspRaw 都为 0。已保留正式版的性能与流水行为，没有将实验方案合入正式版本。

---

# Area 整数加减、比较、地址计算与乘移共用 DSP

2026-12-28，本地实验分支 `exp/area4860-shift`，基于 Area V4.8.59（558d9feb21a6c6dafd877e3a5394d8fa8619b594）。实验工作树为 D:/2026work/Vex/experiments/area4860-shift。优先比较整机 LUT，同时保留原指令、旁路与流水时序，单独记录 27 MHz 违规情况。

## 数据路径

V4.8.59 已在两颗 MULTALU36X18 上执行 MUL 系列和全部寄存器、立即数移位。本次借鉴 Fazy V5.0.34 的整数共享路径，保留 Area 的 CSR、同步寄存器堆、Load 旁路、RAS、总线与 JTAG。

- EX 低半宏按指令选乘数。乘法使用乘数低 16 位，移位使用按方向译码的二次幂低半字，整数加减和访存地址用 1，逻辑、CSR 用 0。高半宏并行计算乘积高半。
- 加法用 2A + 2B，减法用 (2A+1) + (2×~B+1)，两个最低位产生补码所需进位。低半宏 DOUT[32:1] 给出 32 位和或差。DOUT[33] 配合操作数符号判断 SLT、SLTU 和关系分支。BEQ/BNE 仍用 XOR 归零判断。
- 数据访存有效地址、AUIPC 和链接地址使用共享加法。独立取指 PC 加法链及 JALR 目标路径仍在，不能据此认为全部地址加法器都已移入 DSP。
- 低半关闭 OUT_REG，EX 直接取得组合结果。高半 PIPE_REG 和 CREG 同一上升沿锁存部分积和跨半字项。对低字结果，限制上半部分积宽度，利用 C 输入高 15 位保存低位有效数据。对高字结果保留符号扩展。两颗宏和选字位使用同一推进使能，不另加结果寄存器或停顿。
- 复用原逻辑 LUT 生成减法的反码和上半乘数掩码。中间 10 位通过现有移位因子 LUT 旁的 MUX2_LUT5/6 选择，两层使用同一控制，移位因子接入的两条路径在稳态均不会被选择。

## 实测结果

器件 GW1NSR-LV4CQN48PC6/I5，Gowin Education 1.9.11.03。以下同为 DSP_R19[1]、布局 2、布线 2、系统及三组路径限制 37.037 ns。CPU 取综合 XML 的 system_cpu 子树，整机取布线报告。各版 CPU 102 FF，整机 231 FF、8 BSRAM、2 DSP。移位解码两项未启用共享加法。

| build 子目录 | 做法 | CPU LUT / ALU | 整机 LUT / ALU | CLS | Fmax MHz |
|---|---|---:|---:|---:|---:|
| V4.8.59 | 发布基线 | 489 / 42 | 695 / 77 | 551 | 27.649 |
| shift | 按位换算右移量 | 489 / 42 | 695 / 77 | 557 | 24.944 |
| shamt | 从 PC 选择前取移位量 | 489 / 42 | 695 / 77 | 557 | 27.024 |
| shared | 独立准备加数和高位掩码 | 568 / 10 | 773 / 43 | 562 | 25.293 |
| compact | 与逻辑运算共用反码和掩码 | 510 / 10 | 713 / 43 | 530 | 24.672 |
| **mid** | **再用专用 MUX 拼接 DSP 高半输入** | **497 / 10** | **703 / 43** | **543** | **25.081** |
| factor | 从 mid 改用相等比较译码移位因子 | 504 / 12 | 708 / 47 | 546 | 26.026 |
| cols | 从 mid 改用显式行列 LUT | 503 / 10 | 706 / 43 | 542 | 23.605 |
| pc | 从 mid 合并 PC 与第二操作数选择 | 502 / 10 | 710 / 43 | 540 | 26.606 |
| ctrl | 从 mid 改用指令字段直接译码 | 503 / 10 | 708 / 43 | 539 | 25.198 |

mid 与第一版 shared 相比减少 70 LUT。与发布版相比，乘移单元 61→56 LUT（−5），CPU 其余逻辑 428→441 LUT（+13），净增加 8 LUT。整机 ALU −34，LUT 与 ALU 合计 772→746，CLS −8。按 LUT 单项优先选 mid。compact 使用 DSP_R19[2] 并将系统和三组限制均设为 37 ns 的另一次布线（t3）为 27.036 MHz、541 CLS、713 LUT。该频率不属于 mid。

mid 最差建立余量 −2.833 ns，44 个建立违规端点，0 个保持违规端点。时序未满足 27 MHz，不作正式发布或上板依据。频率来自静态时序分析，未做门级延迟回标。只对候选执行完整功能验证，表中其他布局与译码试验按资源筛选。

## 复现和验证

在实验工作树中，使用 JDK 17、SBT 1.6.0，设置 JAVA_HOME、SBT_HOME、GOWIN_SH、GOWIN_IDE、OSS_CAD_SUITE 及 MSYS_ROOT。以下命令在新的输出目录生成候选。沿用 V4.8.59 板级工程，不改变该版本的 dist。实验命令不调用发布打包器。

~~~powershell
./script/release_v4859/build.ps1 -SharedDspAdd -OutputDirectory build/recheck
python -B tests/dsp_shared/mapping.py build/recheck
python -B tests/dsp_shared/check.py build/recheck
python -B tests/v4857/regression.py build/recheck --report-dir regression_v4858
~~~

实测输出保存在 build/mid。build/mid_test 仅用于测试，MuraxJtag.v 与布线输入的 SHA-256 均为 a13da53603745f9747eae7a0b0310f8b9ec6810a9e4f65dc977358f78f7d3a9c。测试副本核对后统一部分参考文件行尾，使用已校验的历史参考 RTL，汇编测试使用本机 LLVM 和 GNU objcopy。本机适配及调用保存在 build/run_mid_regression.ps1、build/prepare_mid_test.py、build/test_adapter。波形关闭，未访问硬件。

测试适配保留原参考向量和预期结果，按共享加法器接口重接各操作数。对 16 个不变控制位继续逐位比较，两位逻辑 LUT 控制根据参考移位控制和保持的 EX 指令单独推导预期编码。回归包含乘法边界与停顿 2,048 次、共享结果 33,792 次、加减进位和保持 16,384 次、EX/MEM 写回 4,096 次。

使用 -SharedDspAdd -GenerateOnly 在 build/recheck 重新生成，MuraxJtag.v、板级顶层、Gowin TCL、SDC、CST 各自与 mid 对应文件的 SHA-256 一致。布线网表确认低半组合输出、高半 CREG 和 PIPE_REG 开启，两个 DSP 和 lowReg 共用使能。

完整回归 23/23 个阶段、37 个用例全部通过，含译码 SAT、访存、旁路、CSR、分支、APB、JTAG 和系统测试。汇总位于 build/mid_test/regression_v4858/summary.json。布线完成检查仅核对工程产物，时序是否达标另按上表判断。

| Verilator 短测 | 周期 | 每 MHz | 按 Fmax 25.081 MHz 折算 |
|---|---:|---:|---:|
| CoreMark 单次 | 260,113 | 3.8445 | 96.42 |
| Dhrystone 100 次 | 38,215 | 1.4893 DMIPS | 37.35 DMIPS |

两项周期均与 V4.8.59 相同。实验按整机 LUT 筛选，保存在 exp/area4860-shift，正式分支未改动。

---

# Mailbox 全部裁剪与 RAM 结果读取

基于 `exp/v46-mailbox-timer` 的 `e8f09c5a`，实验分支为 `exp/v46-ram-results`。

## 实现

V4.6 实验配置不实例化 Mailbox，删除 APB 选择和 JTAG 虚拟地址 `0x3000` 的 Mailbox 读口。USER2 的序号字段为零，PC 和状态仍可读取。Timer A 继续提供基准计时。

链接脚本预留 `0x2000～0x201F`，普通数据从 `0x2020` 开始。结果格式如下。

| 地址 | 内容 |
|---|---|
| 0x2000 | 状态，运行前为 0，成功为 0x80000000，失败置错误状态 |
| 0x2004 | 32 位测试周期数 |
| 0x2008 | 错误数或错误码 |
| 0x200C～0x201F | 保留 |

CPU 最后写状态。程序结束后，USER1 Hold 使 CPU 复位并取得 RAM 端口，读取结果时 RAM 内容保留。释放 Hold 后 CPU 从复位入口重新执行。读取前须由上位机等待程序完成。

使用 `python -B script/jtag_port/host/murax_read_results.py` 读取。默认保持 CPU 复位，传入 `--resume` 可重新启动。该命令会主动 Hold，请在测试结束后使用。

## 资源与时序

| 指标 | V4.6 | 仅移除独立计数器 | 本实验 |
|---|---:|---:|---:|
| LUT | 1631 | 1624 | 1632 |
| FF | 668 | 636 | 596 |
| ALU | 272 | 240 | 232 |
| BSRAM | 8 | 8 | 8 |
| Fmax | 25.976 MHz | 24.963 MHz | 26.272 MHz |

数据为 Gowin 布线报告。相对 V4.6 减少 72 FF、40 ALU，增加 1 LUT。27 MHz 约束仍未满足。

## 验证

`./build.ps1 -V46` 完整构建通过。Verilator 基准回归通过，Dhrystone 100 次为 39616 拍，CoreMark 为 269323 拍。乘移及移位专项通过。CoreMark 相对仅移除计数器版多 1 拍，软件重新编译后代码布局发生变化。

`script/release_v46/test_results_jtag.ps1` 通过 Icarus 模拟 USER1 下载程序、运行写 RAM、Hold 后串行读回。上位机脚本仅完成命令行检查，尚未实板验证。
