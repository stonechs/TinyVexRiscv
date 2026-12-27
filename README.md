# Murax Tang Nano 4K · Area

**中文** | [English](README.en.md)

**面向高云 Tang Nano 4K 的面积与性能平衡版 RISC-V SoC。**

Area 版基于 Murax，保留 CSR、返回地址栈和双路数据旁路。V4.8.57 在保留这些功能的同时，合并 Store 与 JTAG 写入选择并优化 Load 数据选择。

[下载 V4.8.57](https://github.com/stonechs/VexRiscv/releases/tag/V4.8.57) · [交付件](dist/V4.8.57/README.md) · [版本报告](docs/official_v4857.md) · [回归记录](docs/regression_v4857.json)

## FPGA 资源

$$
\color{red}{\Huge\mathbf{493}}\;\text{CPU LUT}
\qquad
\color{red}{\Huge\mathbf{699}}\;\text{SoC LUT}
$$

$$
\color{red}{\Huge\mathbf{27.086}}\;\text{MHz Fmax}
$$

| 资源 | CPU | 整机 |
|---|---:|---:|
| LUT | 493 | 699 |
| FF | 102 | 231 |
| ALU | 42 | 77 |
| CLS | — | 545 |
| DSP | — | 2 |
| BSRAM | — | 8 |

CPU 数据来自综合报告，整机数据来自布局布线报告。目标器件为 GW1NSR-LV4CQN48PC6/I5，布局和布线选项均为 2。板载时钟为 27 MHz。MUX2_LUT5 和 MUX2_LUT6 单独统计。

## 性能与实板验证

| 指标 | V4.8.57 |
|---|---:|
| CoreMark/MHz | 3.8445 |
| 27 MHz CoreMark | 103.80 |
| Dhrystone DMIPS/MHz | 1.4893 |
| 27 MHz DMIPS | 40.21 |

Tang Nano 4K 实板通过 FPGA SRAM 校验和 JTAG 固件写入回读。CoreMark 为 260,113 拍，Dhrystone 100 次为 38,215 拍。27 MHz 总分由实测周期折算。

## 功能

- CSR、返回地址栈及双路数据旁路
- 硬件乘法和移位
- 独立指令与数据 RAM，支持 JTAG 加载
- GPIO 和 32 位定时器
- V4.8.57 保留原有流水级和固件接口

## 下载与构建

从 [V4.8.57 发布页](https://github.com/stonechs/VexRiscv/releases/tag/V4.8.57) 下载完整工程，或使用 [dist/V4.8.57](dist/V4.8.57/README.md) 中的交付件。目录包含高云工程、位流、初始化文件、固件和 JTAG 工具。

在仓库根目录运行

```powershell
./build.ps1 -V4857
python -B script/release_v4857/test.py
```

构建及测试环境见 [项目环境记录](docs/environment.md)。

## 源码与历史

- [CPU 和 SoC Scala 源码](src/area/scala)
- [板级 RTL](src/board/tangnano4k)
- [历版资源与性能对比](docs/area_performance.md)
- [历史版本说明](README-history.md)
