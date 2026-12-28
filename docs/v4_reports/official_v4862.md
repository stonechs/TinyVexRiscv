# Area V4.8.62 · 共享 PC 加法器与 27 MHz 时序

2026-12-28。合入 [7058122c 的调频实验](../../EXPERIMENT.md)，基线为 [V4.8.61](official_v4861.md)。整机 LUT 和 FF 保持不变，Fmax 提升 5.46%。**最差建立余量只有 10 ps，未上板验证。**

## 设计

- [取指单元](../../src/area/scala/AreaFetch.scala)保留 PC 高十位的共享加法器。新增一个 ADD 模式的 ALU 单元，将选中的低位进位送入专用进位链。首单元对输入进位加 1，只使用进位输出，不增加流水级。
- [数据通路](../../src/area/scala/AreaDatapath.scala)将逻辑运算第 11 位的 A 输入直接接到旁路后的 RS1。算术运算、地址计算和 CSR 写入继续使用原有操作数路径。保留双 DSP 复用和 Load 旁路。
- DSP 半宏固定在 DSP_R19[3] 的 A、B 位置。Gowin Education 1.9.11.03，GW1NSR-LV4CQN48PC6/I5，布局 2、布线 2。PLL 和系统约束均为 27 MHz，沿用原时序约束。

## 综合与布线

| 指标 | V4.8.61 | V4.8.62 |
|---|---:|---:|
| CPU LUT / FF / ALU | 487 / 102 / 10 | 487 / 102 / 11 |
| 整机 LUT / FF / ALU | 693 / 231 / 43 | 693 / 231 / 44 |
| 整机 CLS | 540 | 549 |
| BSRAM / DSP | 8 / 2 | 8 / 2 |
| 布线 Fmax | 25.608 MHz | 27.007 MHz |
| 最差建立 / 保持余量 | −2.013 / +0.558 ns | +0.010 / +0.708 ns |
| 建立 / 保持违规端点 | 45 / 0 | 0 / 0 |

CPU 统计来自综合 XML 的 system_cpu，整机取布线报告。数据 RAM、APB、DSP 至指令 RAM 的三条 37.037 ns 延迟约束分别有 +0.010、+0.146、+0.237 ns 余量。最差路径由数据 RAM DO[2] 经 RS2、移位因子逻辑、DSP、分支修正和 PC 加法器至指令 RAM AD[6]。这是静态时序报告中的连接路径，未增加假路径。

## 功能验证与性能

| RTL 仿真 | 周期 | 退休指令 | 每 MHz | 按 27 MHz 折算 | 按 Fmax 折算 |
|---|---:|---:|---:|---:|---:|
| CoreMark 1 次 | 260113 | 250881 | 3.8445 | 103.80 | 103.83 |
| Dhrystone 100 次 | 38215 | 36213 | 1.4893 DMIPS | 40.21 DMIPS | 40.22 DMIPS |

[完整回归](compact_pc_27_regression.json)覆盖 23 个阶段、37 个用例。正式版复建后核对相同的 RTL、板级输入、固件和位流有效内容，复用该回归记录，另重跑系统仿真、PC 加法、取指与 RS1 等价检查和三组 DSP 定向测试。关闭波形。仿真总分按频率折算。RS1 检查只保证支持指令，浮点和保留编码的内部信号差异见[已知问题](../known_failures.md)。

RTL SHA-256 为 0a69735a3c427b998c83c5a9cf2a26540fee39ae4bee9dbae91421ae444c72e7。

## 复建

~~~powershell
./build.ps1 -V4862
python -B script/release_v4862/test.py --check-only
python -B script/release_v4862/test.py
python -B script/release_v4862/package.py --output build/delivery/V4.8.62
~~~

[环境要求](../environment.md)包括 OSS CAD Suite、Gowin 和固件工具链。本机回归使用 LLVM 适配、已核对的历史参考和仅在测试副本中统一的行尾。

[交付目录](../../dist/V4.8.62/README.md)包含工程、约束、位流、固件、JTAG 工具和 SHA256 清单。从交付目录复建可运行 gw_sh.exe build_gowin.tcl。布线后应核对系统时钟、建立和保持违规端点及三条定向约束。
