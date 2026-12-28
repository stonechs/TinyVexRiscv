# V4.8.59 · 双 18×36 单拍乘法

2026-12-28，Area 基线为 `d4126d99`。采用 Fazy 的并行分解方法，保留 Area 的整数加法器、CSR、RAS、双旁路、存储器与 JTAG。没有新增流水级或改变固件。未上板。

## 计算与存储

[ExMulShift.scala](../../src/area/scala/ExMulShift.scala) 使用两个 `MULTALU36X18`。把 32 位乘数拆成两个 16 位半字，低半 BL 始终零扩展，高半 BH 按指令扩展到 18 位。另一个操作数 X 扩展到 36 位并同时送入两颗宏。

~~~text
T = X × BL
U = X × BH + (T >>> 16)
P[63:0] = {U[47:0], T[15:0]}
~~~

| 阶段 | 低半宏 | 高半宏 |
|---|---|---|
| EX | 计算 X × BL | 并行计算 X × BH |
| EX→MEM 上升沿 | OUT_REG 保存 T | PIPE_REG 保存高半部分积 |
| MEM | 提供 T 的低 16 位和算术右移后的跨半字项 | 宏内加法器生成 U |

MEM 在下降沿写寄存器堆，写回数据也送到下一条指令的 EX 旁路。只要流水允许，每个上升沿都可接收新操作。MEM 停顿时两个宏和选字位都由同一个 advance 控制。低字 MUL 取 P[31:0]，MULH、MULHSU、MULHU 取 P[63:32]。移位、比较、普通 ALU 结果、CSR 和 Load 地址低位沿用原路径。

旧版 MULT36X36 的 OUT0_REG 已承担 EX→MEM 数据存储。两版乘移子模块均为 61 LUT 和 1 个普通 FF，这一位 lowReg 选择高低字。新方案没有新增 32 位结果缓存。两个 DSP 宏位于同一 DSP Block 的 A、B 位置，Gowin 仍计 2/8。

## 资源与时序

GW1NSR-LV4CQN48PC6/I5，Gowin Education 1.9.11.03，布局和布线均为 2。CPU 取综合 system_cpu 子树，整机取布线报告。27 MHz PLL 保持不变。

| 方案 | CPU LUT / FF / ALU | 整机 LUT / FF / ALU | CLS | Fmax MHz | Setup / Hold 违规端点 |
|---|---:|---:|---:|---:|---:|
| V4.8.58 原发布约束 | 489 / 102 / 42 | 695 / 231 / 77 | 552 | 27.414 | 0 / 0 |
| V4.8.58 同时钟和路径限制复测 | 489 / 102 / 42 | 695 / 231 / 77 | 551 | 27.743 | 0 / 0 |
| V4.8.59 双宏 | 489 / 102 / 42 | 695 / 231 / 77 | 551 | 27.649 | 0 / 0 |

三组均为 8 BSRAM、2 DSP。新版本相对同约束对照低 0.094 MHz。旧版的单宏由工具布局，双宏指定 DSP_R19[1] 的 A 和 B。单次布局结果不能证明两种结构存在稳定频率差。

沿用旧布局目标和 Fazy 的 DSP_R19[3] 时首轮仅 26.708 MHz。最终选择 DSP_R19[1]，系统时钟目标从 36 ns 改为板载周期 37.037 ns。数据 RAM、APB、DSP 到指令 RAM 的三组限制由 36.5、37、36 ns 调为 37.037 ns，DSP 起点覆盖两个宏。未增加时序例外。三组最差余量为 +0.871、+1.414、+1.287 ns。最紧建立路径为数据 RAM DO[15] 至指令 RAM AD[12]，最小保持余量 +0.411 ns。

## 验证

| 仿真 | 周期 | 退休指令 | 每 MHz | 27 MHz 折算 | Fmax 折算 |
|---|---:|---:|---:|---:|---:|
| CoreMark 单次 | 260113 | 250881 | 3.8445 | 103.80 | 106.30 |
| Dhrystone 100 次，DMIPS | 38215 | 36213 | 1.4893 | 40.21 | 41.18 |

两项仿真短测均与基线同周期，raw 和 dspRaw 均为零。未做硬件计分、SDF 回标或多种子统计。正式生成的 CPU RTL 与仿真输入 SHA-256 相同。板级源码和初始化文件按文本核对，部分文件仅换行不同。采用的布局与正式复建的位流仅生成时间注释不同。

[回归记录](regression_v4859.json)汇总 23 个阶段，含失败项重试。专项覆盖 2048 次四种乘法边界与停顿检查、33792 次共享结果检查、4096 次 EX/MEM 写回检查。布线后核对两个宏的 PIPE_REG、OUT_REG、共用使能和时序。参考版本的 RF 初始化、CRLF、RISC-V GCC 和 Make 路径导致首轮回归有失败，重试使用同版本参考镜像、本机 LLVM 与 GNU objcopy 和 Make。基准固件沿用原二进制。

## 复现

~~~powershell
./build.ps1 -V4859
python -B script/release_v4859/test.py --check-only
python -B script/release_v4859/test.py
python -B script/release_v4859/package.py
~~~

构建读取 JAVA_HOME 和 SBT_HOME。专项测试需要 OSS_CAD_SUITE 和 GOWIN_IDE。完整回归另依赖历史参考版本、RISC-V 工具链和 MSYS_ROOT，参见[环境记录](../environment.md)。打包需使用尚不存在的输出目录。旧版入口 `-V4858` 继续使用 MULT36X36。`GenerateArea` 第 9 个参数设为 true 时启用新结构。

[交付件](../../dist/V4.8.59/README.md) · [上一版](official_v4858.md)
