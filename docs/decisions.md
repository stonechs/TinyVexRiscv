# 架构决策

## 2026-12-28 Atto V7.1 重新设定基线

V7.1.0 使用 Fazy V5.0.36（`f7bc1bba`）的流水线、运算单元、板级 JTAG 和测试。EX 与 MEM 重叠执行，读后写相关由互锁处理。两个乘加宏共享一个物理 DSP 块。V7.0.13 的三档 `WideMuxMode` 与交替执行设计保留在旧标签中，V7.1 使用 Fazy 的 `ExplicitMux2` 参数。Atto 的三段式版本号和默认打包目录保持独立。见[实测对照](../EXPERIMENT.md)。

## 2026-12-17 V2.3 数据旁路与 RAM

保留简单 ALU 和写回缓冲旁路，Load 依赖等待写回。相对 V2.2，Dhrystone 单位频率性能下降约 2.1%。

采用独立的 8 KiB 指令 RAM 和 4 KiB 单端口数据 RAM。数据区按字节独立写使能，综合使用 4 块 SP。当前映射未节省 BSRAM，保留字节写入语义和单拍同步读取。后续固件使用 split4k.ld 和独立数据地址。验证及限制见 [V2.3 配置](legacy_reports/official_v23.md)。

## 2026-12-19 后续 FPGA 布局布线基线

后续 Vex/Murax 的 Gowin 时序和面积实验默认采用 `place_option 2`、`route_option 1`，并在报告中记录两项参数。需要比较布局布线策略时再显式覆盖。

V4.3.1 的单次对比得到 26.686 MHz，27 MHz WNS 为 −0.435 ns，1 个 Setup 违规端点。布局 1、布线 1 得到相同时序结果。该选择尚未满足 27 MHz。原 V4.3.1 交付位流及其构建配置保留用于版本复现。

实验记录见 `experiments/v431-route-options-20261219/EXPERIMENT.md`，布线命令使用 `set_option -place_option 2` 和 `set_option -route_option 1`。
