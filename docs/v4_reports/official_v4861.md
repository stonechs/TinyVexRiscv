# Area V4.8.61 · 取指 PC 专用选择器

2026-12-28。采用[面积实验](../../EXPERIMENT.md)的 r1pc1 配置（54733bd6）。与 [V4.8.60](official_v4860.md) 相比，整机减少 10 LUT 和 3 CLS，Fmax 提升 0.527 MHz。27 MHz 仍未通过时序检查，未上板。

## 实现

[AreaFetch](../../src/area/scala/AreaFetch.scala) 仅在 13 位 PC、DSP 共用加法和显式选择器同时启用时改变 PC[12:3] 的选择。第一层 MUX2_LUT5 选择预测基址或 EX 的 PC，第二层 MUX2_LUT6 在 JALR 修正时切换到 RS1。此时第一层的 RS1 分支必定选中 RS1，空闲输入可配对到已有的偏移 LUT。PC 低位进位、RAS、异常优先级、旁路和流水级不变。两种专用选择器分别增加 10 个。保留 2 个 MULTALU36X18 共用乘法、移位、加减、比较和访存地址计算。

## 资源与时序

GW1NSR-LV4CQN48PC6/I5，Gowin Education 1.9.11.03。CPU 取综合 XML 的 system_cpu，整机取布线报告。旧版与新版布局均为 2。新逻辑仅改 PC、仍采用布线 2 时为 25.332 MHz。

| 指标 | V4.8.60 布线 2 | V4.8.61 布线 1 |
|---|---:|---:|
| CPU LUT / FF / ALU | 497 / 102 / 10 | 487 / 102 / 10 |
| 整机 LUT / FF / ALU | 703 / 231 / 43 | 693 / 231 / 43 |
| CLS | 543 | 540 |
| BSRAM / DSP | 8 / 2 | 8 / 2 |
| Fmax MHz | 25.081 | 25.608 |
| 建立 / 保持违规端点 | 44 / 0 | 45 / 0 |

PLL 和系统时钟约束保持 27 MHz。数据 RAM、APB、DSP 到指令 RAM 三条最大延迟保持 37.037 ns，最差余量依次为 −2.013、−1.019、−0.987 ns。建立 TNS 为 −57.345 ns。未添加时序例外。以下为关键路径累计到达时间，包含起点时钟延迟。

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

## 功能与交付

| Verilator 短测 | 周期 | 退休指令 | 每 MHz | 按 25.608 MHz 折算 |
|---|---:|---:|---:|---:|
| CoreMark 一次 | 260113 | 250881 | 3.8445 | 98.45 |
| Dhrystone 100 次 | 38215 | 36213 | 1.4893 DMIPS | 38.14 DMIPS |

[功能与构建回归](regression_v4861.json)共 23 个阶段、37 个用例全部通过。测试通过不代表板级时序达标。仿真不开波形。两个测试的 raw 和 dspRaw 计数均为零。测试使用本机 LLVM、GNU objcopy、Make 和已核对的历史参考镜像。两份板级文件及指令 RAM 初始化文件只在测试副本中统一了行尾，测试副本与布线 RTL 的 SHA-256 均为 a9c8fdf68df7055e59b88f79d751a0fa3d07cb35c0fbcd735a0084d16a22e452。

~~~powershell
./build.ps1 -V4861
python -B script/release_v4861/test.py
python -B script/release_v4861/package.py --output build/delivery/V4.8.61
~~~

[版本交付目录](../../dist/V4.8.61/README.md)包含未加密位流、工程、初始化文件、JTAG 脚本、固件及校验清单。编程脚本不改变板载时钟。使用前请确认能接受上述时序风险。
