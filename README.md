# Murax Tang Nano 4K · Area

**中文** | [English](README.en.md)

**面向高云 Tang Nano 4K 的面积与性能平衡版 RISC-V SoC。**

V4.8.60 在两颗并行的高云 MULTALU36X18 上共用乘法、移位、加减法、关系比较和数据访存地址计算。CPU 减少 32 个 ALU，整机多用 8 个 LUT、少用 8 个 CLS。**板载 PLL 仍为 27 MHz，本版有 44 个建立时间违规端点，尚未上板验证。**

[交付件](dist/V4.8.60/README.md) · [版本报告](docs/v4_reports/official_v4860.md) · [上一版 V4.8.59](docs/v4_reports/official_v4859.md)

## FPGA 资源

$$
\color{red}{\Huge\mathbf{497}}\;\text{CPU LUT}
\qquad
\color{red}{\Huge\mathbf{703}}\;\text{SoC LUT}
$$

$$
\color{red}{\Huge\mathbf{25.081}}\;\text{MHz Fmax}
$$

| 资源 | CPU | FullSOC(CPU+JTAG+外设) |
|---|---:|---:|
| LUT | 497 | 703 |
| FF | 102 | 231 |
| ALU | 10 | 43 |
| CLS | — | 543 |
| DSP | — | 2 |
| BSRAM | — | 8 |

CPU 数据来自综合报告，整机数据来自布局布线报告。目标器件为 GW1NSR-LV4CQN48PC6/I5，布局和布线选项均为 2。板载时钟为 27 MHz。MUX2_LUT5 和 MUX2_LUT6 单独统计。

## 性能与实板验证

| 指标 | V4.8.60 |
|---|---:|
| CoreMark/MHz | 3.8445 |
| 按 Fmax 折算 CoreMark | 96.42 |
| Dhrystone DMIPS/MHz | 1.4973 |
| 按 Fmax 折算 DMIPS | 37.35 |

RTL 仿真中 CoreMark 为 260,113 拍，Dhrystone 100 次为 38,215 拍。总分按布线 Fmax 25.081 MHz 折算。V4.8.60 尚未上板验证。V4.8.57 曾在 Tang Nano 4K 实板通过 FPGA SRAM 校验和 JTAG 固件写入回读。

## 功能

- CSR、返回地址栈及双路数据旁路
- 硬件乘法和移位
- 独立指令与数据 RAM，支持 JTAG 加载
- GPIO 和 32 位定时器
- V4.8.60 保留原有流水级和固件接口

## 下载与构建

[dist/V4.8.60](dist/V4.8.60/README.md) 包含高云工程、位流、初始化文件、固件和 JTAG 工具。

在仓库根目录运行

```powershell
./build.ps1 -V4860
python -B script/release_v4860/test.py
```

构建及测试环境见 [项目环境记录](docs/environment.md)。

### 显式 MUX2_LUT5 和 MUX2_LUT6

默认构建在 CPU 和 SoC 中显式使用两种高云原语，输出到 `build/v4860_soc`。加上 `-DisableExplicitMuxLut` 可同时关闭两者，改用 SpinalHDL 的普通 `Mux`，输出到 `build/v4860_inferred`。

```powershell
./build.ps1 -V4860 -DisableExplicitMuxLut
```

可追加 `-GenerateOnly` 只生成 RTL。直接调用 `GenerateArea` 时，第 8 个参数 `useExplicitMuxLut` 默认为 `true`。关闭显式实例化后，综合器仍可自行推断专用选择器。本版未重测推断配置。下方对照来自 V4.8.58。[实测结果](docs/v4_reports/official_v4858.md#专用选择器开关对照)

## 源码与历史

- V4.8.58 处理器与 SoC 设计说明 · [中文](docs/v4_reports/cpu_design_v4858.md) · [中文 PDF](docs/cpu_design_v4858.pdf) · [English](docs/v4_reports/cpu_design_v4858.en.md) · [English PDF](docs/cpu_design_v4858.en.pdf)
- [CPU 和 SoC Scala 源码](src/area/scala)
- [板级 RTL](src/board/tangnano4k)
- [历版资源与性能对比](docs/benchmark_reports/area_performance.md)
