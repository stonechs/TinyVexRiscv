# Murax Tang Nano 4K · Area

**中文** | [English](README.en.md)

**面向高云 Tang Nano 4K 的面积与性能平衡版 RISC-V SoC。**

V4.8.62 保留共享 PC 加法器，用 1 个额外 ALU 单元接入进位，并简化 RS1 第 11 位的选择。整机仍为 **693 LUT、231 FF**，布线 Fmax 从 25.608 MHz 提升至 **27.007 MHz**。27 MHz 下建立和保持均通过，最差建立余量仅 0.010 ns，尚未上板验证。

**[下载 V4.8.62 完整工程（ZIP）](https://github.com/stonechs/TinyVexRiscv/releases/download/V4.8.62/MuraxV4.8.62.zip)** · [单独下载位流](https://github.com/stonechs/TinyVexRiscv/releases/download/V4.8.62/MuraxV4.8.62.fs) · [SHA-256 校验](https://github.com/stonechs/TinyVexRiscv/releases/download/V4.8.62/SHA256SUMS.txt) · [发布说明](https://github.com/stonechs/TinyVexRiscv/releases/tag/V4.8.62)

[交付件](dist/V4.8.62/README.md) · [版本报告](docs/v4_reports/official_v4862.md) · [上一版 V4.8.61](docs/v4_reports/official_v4861.md)

## FPGA 资源

$$
\color{red}{\Huge\mathbf{487}}\;\text{CPU LUT}
\qquad
\color{red}{\Huge\mathbf{693}}\;\text{SoC LUT}
$$

$$
\color{red}{\Huge\mathbf{27.007}}\;\text{MHz Fmax}
$$

| 资源 | CPU | FullSOC(CPU+JTAG+外设) |
|---|---:|---:|
| LUT | 487 | 693 |
| FF | 102 | 231 |
| ALU | 11 | 44 |
| CLS | — | 549 |
| DSP | — | 2 |
| BSRAM | — | 8 |

CPU 数据来自综合报告，整机数据来自布局布线报告。目标器件为 GW1NSR-LV4CQN48PC6/I5，布局选项为 2，布线选项为 2。板载时钟为 27 MHz。MUX2_LUT5 和 MUX2_LUT6 单独统计。

## 性能与实板验证

| 指标 | V4.8.62 |
|---|---:|
| CoreMark/MHz | 3.8445 |
| 按 27 MHz 折算 CoreMark | 103.80 |
| 按 Fmax 折算 CoreMark | 103.83 |
| Dhrystone DMIPS/MHz | 1.4893 |
| 按 Fmax 折算 DMIPS | 40.22 |

RTL 仿真中 CoreMark 为 260,113 拍，Dhrystone 100 次为 38,215 拍。总分由仿真周期和表中频率折算。V4.8.62 尚未上板验证。V4.8.57 曾在 Tang Nano 4K 实板通过 FPGA SRAM 校验和 JTAG 固件写入回读。

## 功能

- CSR、返回地址栈及双路数据旁路
- 硬件乘法和移位
- 独立指令与数据 RAM，支持 JTAG 加载
- GPIO 和 32 位定时器
- V4.8.62 保留原有流水级和固件接口

## 下载与构建

解压完整工程，保留目录结构。用高云 IDE 打开 `MuraxV4.8.62.gprj`，或在解压后的 `MuraxV4.8.62` 目录执行 `gw_sh.exe build_gowin.tcl`，复用发布版的布局布线参数。

上板操作见 [JTAG 使用说明](dist/V4.8.62/README.md)。编程脚本将位流写入 FPGA 配置 SRAM，掉电后需重新加载。压缩包内含两份固件，也可单独下载 [Dhrystone（100 次）](https://github.com/stonechs/TinyVexRiscv/releases/download/V4.8.62/dhrystone_100.bin) 和 [CoreMark](https://github.com/stonechs/TinyVexRiscv/releases/download/V4.8.62/coremark.bin)。

### 从 Scala 源码构建

在仓库根目录运行

```powershell
./build.ps1 -V4862
python -B script/release_v4862/test.py
```

构建及测试环境见 [项目环境记录](docs/environment.md)。

### 显式 MUX2_LUT5 和 MUX2_LUT6

默认构建在 CPU 和 SoC 中显式使用两种高云原语，输出到 `build/v4862_soc`。加上 `-DisableExplicitMuxLut` 可同时关闭两者，改用 SpinalHDL 的普通 `Mux`，输出到 `build/v4862_inferred`。

```powershell
./build.ps1 -V4862 -DisableExplicitMuxLut
```

可追加 `-GenerateOnly` 只生成 RTL。直接调用 `GenerateArea` 时，第 8 个参数 `useExplicitMuxLut` 默认为 `true`。关闭显式实例化后，综合器仍可自行推断专用选择器。本版未重测推断配置。下方对照来自 V4.8.58。[实测结果](docs/v4_reports/official_v4858.md#专用选择器开关对照)

## 源码与历史

- V4.8.58 处理器与 SoC 设计说明 · [中文](docs/v4_reports/cpu_design_v4858.md) · [中文 PDF](docs/cpu_design_v4858.pdf) · [English](docs/v4_reports/cpu_design_v4858.en.md) · [English PDF](docs/cpu_design_v4858.en.pdf)
- [CPU 和 SoC Scala 源码](src/area/scala)
- [板级 RTL](src/board/tangnano4k)
- [历版资源与性能对比](docs/benchmark_reports/area_performance.md)
