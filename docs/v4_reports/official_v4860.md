# Area V4.8.60 · DSP 共享整数运算

2026-12-28。基于 V4.8.59，正式采用 [实验记录](../../EXPERIMENT.md) 中的 mid 配置（7f5ad2d7）。选择依据是整数加减移入 DSP 后的最低整机 LUT。27 MHz 时序尚未满足，未做实板测试。

## 运算和流水线

[AreaDatapath](../../src/area/scala/AreaDatapath.scala) 生成第二操作数、移位因子和加减法选择。[ExMulShift](../../src/area/scala/ExMulShift.scala) 将乘法、移位、加减、关系比较及访存地址计算映射到两个 MULTALU36X18。

- EX 低半 DSP 的 OUT_REG 关闭。加法计算 2A+2B，减法计算 (2A+1)+(2×~B+1)。低位进位给出补码加一，DOUT[32:1] 给出结果，DOUT[33] 配合符号位判断大小。BEQ/BNE 保留异或归零判断，取指 PC 和 JALR 目标加法保留独立路径。
- EX→MEM 上升沿，高半 DSP 内的 CREG 和 PIPE_REG 保存跨半字项、低位数据与高位部分积。两颗宏与选字寄存器共用使能，MEM 停顿时保持。结果可旁路给下一条指令。
- 乘移单元复用移位因子 LUT 旁的 MUX2_LUT5/6 选择高半 DSP 的 C[48:39]。相对初次共享实现，整机由 773 降至 703 LUT。流水级、固件和 JTAG 接口均未改变。

## 资源与静态时序

Gowin Education 1.9.11.03，GW1NSR-LV4CQN48PC6/I5，布局 2、布线 2。CPU 取综合 XML 的 system_cpu，整机取布线报告。

| 指标 | V4.8.59 | V4.8.60 | 变化 |
|---|---:|---:|---:|
| CPU LUT / FF / ALU | 489 / 102 / 42 | 497 / 102 / 10 | +8 / 0 / −32 |
| 整机 LUT / FF / ALU | 695 / 231 / 77 | 703 / 231 / 43 | +8 / 0 / −34 |
| 整机 CLS | 551 | 543 | −8 |
| BSRAM / DSP | 8 / 2 | 8 / 2 | 0 / 0 |
| Fmax MHz | 27.649 | 25.081 | −2.568 |

板载 PLL 保持 27 MHz。建立余量最差 −2.833 ns，44 个违规端点，保持违规端点为零。数据 RAM、APB、DSP 至指令 RAM 的三组最大延迟限制均为 37.037 ns，最差余量分别为 −2.833、−1.880、−2.434 ns。未增加时序例外。

最差建立路径的累计到达时间如下。到达时间含起点时钟延迟，Fmax 以布线报告为准。

| 节点 | ns |
|---|---:|
| 数据 RAM DO[7] | 3.704 |
| Load 数据选择 wideMux_54 | 11.139 |
| 加数选择 wideMux_13 | 18.260 |
| 低半 DSP C[14] | 20.202 |
| 低半 DSP DOUT[33] | 20.473 |
| 分支重定向 AreaFetch_redirect_s1 | 28.318 |
| 取指选择 wideMux_2 | 29.923 |
| PC 加法器 SUM[12] | 34.563 |
| 指令 RAM 地址选择 LUT | 37.314 |
| 指令 RAM AD[13] | 40.071 |

## 功能与交付

| Verilator 短测 | 周期 | 退休指令 | 每 MHz | 按 25.081 MHz 折算 |
|---|---:|---:|---:|---:|
| CoreMark 一次 | 260113 | 250881 | 3.8445 | 96.42 |
| Dhrystone 100 次 | 38215 | 36213 | 1.4893 DMIPS | 37.35 DMIPS |

[功能与构建回归](regression_v4860.json)共 23 个阶段、37 个用例全部通过。测试通过不代表板级时序达标。仿真不开波形。两个测试的 raw 和 dspRaw 计数均为零。测试使用本机 LLVM、GNU objcopy、Make 和已核对的历史参考镜像。两份板级文件及指令 RAM 初始化文件只在测试副本中统一了行尾，测试副本与布线 RTL 的 SHA-256 均为 a13da53603745f9747eae7a0b0310f8b9ec6810a9e4f65dc977358f78f7d3a9c。

~~~powershell
./build.ps1 -V4860
python -B script/release_v4860/test.py
python -B script/release_v4860/package.py --output build/delivery/V4.8.60
~~~

[版本交付目录](../../dist/V4.8.60/README.md)包含未加密位流、工程、初始化文件、JTAG 脚本、固件及校验清单。编程脚本不改变板载时钟。使用前请确认能接受上述时序风险。
