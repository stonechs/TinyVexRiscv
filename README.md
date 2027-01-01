# Area V4.8.62 · Tang Nano 4K

**中文** · [English](README.en.md) · [验证报告](docs/v4_reports/official_v4862.md) · [历版资源与性能](docs/benchmark_reports/area_performance.md) · [GitHub Release](https://github.com/stonechs/TinyVexRiscv/releases/tag/V4.8.62)

**CPU 与 SoC 设计说明（V4.8.58）** · [中文版 PDF](docs/cpu_design_v4858.pdf) · [English PDF](docs/cpu_design_v4858.en.pdf)

Area 是兼顾 **FPGA 吞吐率和面积**的 RV32I + Zmmul 处理器。三级流水线每拍可发射一条普通指令。上一条指令的结果就绪后，旁路可将它直接送到下一条指令的 RS1 或 RS2。乘法、移位、整数加减、大小比较和数据地址计算共用**一个物理 DSP 块**。

![Area V4.8.62。CPU 使用 487 LUT、102 FF、11 ALU。整机使用 693 LUT、231 FF、44 ALU，布线 Fmax 为 27.007 MHz。RTL 仿真为 3.844483 CoreMark/MHz、1.489342 DMIPS/MHz。](docs/v4_reports/area_v4862_resources.svg)

按 Tang Nano 4K 的 27 MHz 时钟折算，RTL 仿真结果为 **103.80 CoreMark、40.21 DMIPS**。本版尚未上板验证。

**[下载完整工程（ZIP）](https://github.com/stonechs/TinyVexRiscv/releases/download/V4.8.62/MuraxV4.8.62.zip)** · [FPGA 位流](https://github.com/stonechs/TinyVexRiscv/releases/download/V4.8.62/MuraxV4.8.62.fs) · [SHA-256 校验](https://github.com/stonechs/TinyVexRiscv/releases/download/V4.8.62/SHA256SUMS.txt) · [使用说明](dist/V4.8.62/README.md)

## 选择适合的分支

四个分支均采用译码（ID）、执行（EX）、访存与写回（MEM）三级流水线。发射间隔指取指就绪、无额外停顿时，两条独立普通指令先后进入 EX 的间隔。

| 分支 | 优化目标 | 发射间隔 | 如何处理数据依赖和资源共享 |
|---|---|---|---|
| **area** | 兼顾吞吐率和面积 | 1 拍 | MEM 结果可直接送到 EX 的 RS1 或 RS2，数据未就绪时暂停 |
| [fazy](https://github.com/stonechs/TinyVexRiscv/tree/fazy) | FPGA 面积 | 1 拍 | EX 与 MEM 重叠，遇到读后写相关时等待寄存器写回 |
| [atto](https://github.com/stonechs/TinyVexRiscv/tree/atto) | 减少 FF 和 DSP 用量 | 2 拍 | EX 与 MEM 交替，加减、乘法和移位共用一个 DSP 宏 |
| [AsicNano](https://github.com/stonechs/TinyVexRiscv/tree/AsicNano) | ASIC 面积 | 2 拍 | EX 与 MEM 交替，乘法与移位复用整数加减法器和写回寄存器 |

### FPGA 资源与 Fmax

采用各版本在 Tang Nano 4K 上的默认配置。LUT、FF、ALU 和 DSP 统计 **CPU 综合资源**，Fmax 取**整机布线后的静态时序报告**。版本链接指向对应的测量记录。

| 分支与版本 | LUT | FF | ALU | DSP 原语 | Fmax（MHz） |
|---|---:|---:|---:|---|---:|
| [area V4.8.62](docs/v4_reports/official_v4862.md) | 487 | 102 | **11** | 2 × MULTALU36X18 | 27.007 |
| [fazy V5.0.36](https://github.com/stonechs/TinyVexRiscv/blob/e92c2c2ff7bcdacc9d0dd148abf2097d9d44143c/docs/fazy_reports/fazy_v5.0.36.md) | 310 | 55 | **11** | 2 × MULTALU36X18 | 29.431 |
| [atto V7.0.11](https://github.com/stonechs/TinyVexRiscv/blob/311516d0d2063804a4ecdc734e2d6d2b54938f46/README.md) | 253 | **34** | 13 | 1 × MULTALU36X18 | **30.131** |
| [AsicNano V6.0.23](https://github.com/stonechs/TinyVexRiscv/blob/4e3ac7b89293cdcd63f1ac29a8b61793a62ad7fd/docs/asic_reports/asic_v6.0.23.md) | **252** | 66 | 32 | **0** | 27.300 |

### 每 MHz 跑分与 27 MHz 总分

下表按各版本 RTL 仿真的周期数折算。CoreMark 运行 1 次，Dhrystone 运行 100 次。

| 分支与版本 | CoreMark/MHz | DMIPS/MHz | CoreMark @ 27 MHz | DMIPS @ 27 MHz |
|---|---:|---:|---:|---:|
| area V4.8.62 | **3.844483** | **1.489342** | **103.80** | **40.21** |
| fazy V5.0.36 | 2.898064 | 1.190296 | 78.25 | 32.14 |
| atto V7.0.11 | 1.911684 | 0.766762 | 51.62 | 20.70 |
| AsicNano V6.0.23 | 1.028133 | 0.697242 | 27.76 | 18.83 |

area 和 fazy 都能每拍发射一条独立指令。区别在于相邻指令有数据依赖时，例如 `ADD x3, x1, x2` 后紧跟 `SUB x4, x3, x5`，area 可以把加法结果直接送到减法器的第一个操作数。相比表中的 fazy，area 的 CPU 多用 177 LUT 和 47 FF，RTL 仿真的 CoreMark/MHz 高约 32.7%。

## Area 资源与时序

| 版本 | CPU LUT / FF / ALU | 整机 LUT / FF / ALU | 整机 CLS | Fmax（MHz） |
|---|---:|---:|---:|---:|
| V4.8.61 | 487 / 102 / 10 | 693 / 231 / 43 | 540 | 25.608 |
| **V4.8.62** | **487 / 102 / 11** | **693 / 231 / 44** | **549** | **27.007** |

V4.8.62 在共享 PC 加法器的进位链上增加 1 个 ALU 单元，并将逻辑运算第 11 位的输入直接接到旁路后的 RS1。相比 [V4.8.61](docs/v4_reports/official_v4861.md)，整机 LUT 和 FF 不变，多用 9 个 CLS，Fmax 提高 5.46%。

- 器件为 GW1NSR-LV4CQN48PC6/I5。Gowin Education 1.9.11.03 使用布局选项 2、布线选项 2。27 MHz 下建立和保持均通过，**最差建立余量仅 0.010 ns**，保持余量为 0.708 ns。重新布线后请复核时序。
- CPU 统计包含同步寄存器堆的 2 块 BSRAM。整机共使用 8 块，另 6 块用于 8 KiB 指令 RAM 和 4 KiB 数据 RAM。两个 `MULTALU36X18` 分别放在 `DSP_R19[3]` 的 A、B 两半。

## 跑分与验证

| 测试 | 周期 | 退休指令 | 每 MHz | 27 MHz | Fmax（27.007 MHz） |
|---|---:|---:|---:|---:|---:|
| CoreMark（Zmmul `-O3`，1 次） | 260,113 | 250,881 | 3.844483 | **103.80** | 103.83 |
| Dhrystone（100 次，DMIPS） | 38,215 | 36,213 | 1.489342 | **40.21** | 40.22 |

两项测试的周期数与 V4.8.61 相同。总分根据 RTL 仿真周期和对应频率折算。[回归记录](docs/v4_reports/compact_pc_27_regression.json)覆盖 23 个阶段、37 个用例。正式版与实验版的 RTL 和位流有效内容一致，正式版另行重跑了系统仿真、PC 加法、取指、RS1 等价检查和 DSP 定向测试。

## CPU 与 SoC 设计

- [取指与跳转](src/area/scala/AreaFetch.scala)采用静态分支预测和单项返回地址栈，在 EX 核对实际跳转目标。
- [数据旁路](src/area/scala/AreaDatapath.scala)分别比较两个源寄存器和 MEM 目的寄存器。Load 响应尚未返回时，依赖该数据的指令等待。
- [DSP 运算单元](src/area/scala/ExMulShift.scala)复用 DSP 内部寄存器保存跨级数据。[SoC](src/area/scala/AreaSoC.scala)提供独立的指令和数据 RAM、JTAG 加载、GPIO 和 32 位定时器，CPU 支持 CSR 和异常返回。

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

可追加 `-GenerateOnly` 只生成 RTL。直接调用 `GenerateArea` 时，第 8 个参数 `useExplicitMuxLut` 默认为 `true`。关闭显式实例化后，综合器仍可自行推断专用选择器。本版未重测推断配置。可参考 [V4.8.58 实测对照](docs/v4_reports/official_v4858.md#专用选择器开关对照)

### Yosys FPGA 综合

在本分支源码根目录运行以下命令。沿用现有 Scala 环境，另需 Python 3 和 OSS CAD Suite。若 Yosys 不在 `PATH` 中，可将 `OSS_CAD_SUITE` 指向套件根目录。

```powershell
./build.ps1 -V4862 -OssCad
```

输出为 `build/v4862_soc_oss/` 下的 `synth.json`、`gate.v` 和 `yosys.log`。该入口只做综合。需要布局布线和位流时，去掉 `-OssCad` 使用 Gowin。感谢 [@tansiret](https://github.com/tansiret) 在 [PR #1](https://github.com/stonechs/TinyVexRiscv/pull/1) 中提出开源 FPGA 构建方案。详见[仿真命令与验证结果](docs/oss_fpga.md)。

## 源码与鸣谢

[V4.8.62 完整源码](https://github.com/stonechs/TinyVexRiscv/tree/V4.8.62) · [CPU 与 SoC](src/area/scala) · [板级 RTL 与约束](src/board/tangnano4k/rtl) · [JTAG 加载器](src/board/tangnano4k/rtl/jtag_user1_word_loader_sync_ip.v) · [构建与测试脚本](script/release_v4862)

V4.8.58 设计说明提供[中文](docs/v4_reports/cpu_design_v4858.md)和[英文](docs/v4_reports/cpu_design_v4858.en.md)版本。后续算术数据通路的变化见 [DSP 复用报告](docs/v4_reports/official_v4860.md)。

Area 基于 [SpinalHDL/VexRiscv 提交 baf7dc82](https://github.com/SpinalHDL/VexRiscv/tree/baf7dc82f855eddaf5b0a20a6802c526f127e38a) 的 Murax 参考设计改造。感谢 SpinalHDL 和 VexRiscv 贡献者提供处理器框架与 SoC 示例。

[上游源码记录](src/upstream/vexriscv/UPSTREAM.md) · [VexRiscv MIT 许可证](src/upstream/vexriscv/LICENSE) · [GoWinJtagLoader 许可证](src/board/tangnano4k/rtl/GoWinJtagLoader-LICENSE.txt)
