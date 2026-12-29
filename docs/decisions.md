# 架构决策

## 2026-12-28 Atto V7.1.2 复用第二读口地址

LUI 和 AUIPC 的指令位 2 均为 1，寄存器堆第二读口选择 [19:15]。用 5 个 MUX2_LUT5 在该地址与 DSP 运算反馈之间选择，替代上半 DSP 的 5 个预装 LUT。指令 RAM 在 EX 保持原始字段，跟踪逻辑仍能还原完整指令。保持 DSP 配置、两拍调度及暂停时的 CE 行为。CPU 三项合计保持 466，整机增加 4 个逻辑原语，物理占用减少 4 CLS。另一方案达到 CPU 303 LUT，但整机增至 386 CLS，未采用。见[实测报告](../EXPERIMENT.md)。

## 2026-12-28 Atto V7.1.1 两拍执行和下降沿取指

EX 与 MEM 互斥，删除源寄存器与目的寄存器的相关性比较。EX 完成时更新 11 位字地址 PC，MEM 下降沿写回时同时读取下一条指令。寄存器堆使用该边沿前的指令 RAM 输出，边沿后单独保留的加载标志决定当前 MEM 能否退休。DSP 上半宏在进入 EX 时接收 29 位编码指令，在离开 EX 时保存运算结果。这样避免指令 RAM 到 EX 运算只有半拍的路径。选择该方案以缩小 CPU，接受相对 V7.1.0 的同频吞吐下降。见[验证与性能比较](../EXPERIMENT.md)。

## 2026-12-28 Atto V7.1 重新设定基线

V7.1.0 使用 Fazy V5.0.36（`f7bc1bba`）的流水线、运算单元、板级 JTAG 和测试。EX 与 MEM 重叠执行，读后写相关由互锁处理。两个乘加宏共享一个物理 DSP 块。V7.0.13 的三档 `WideMuxMode` 与交替执行设计保留在旧标签中，V7.1 使用 Fazy 的 `ExplicitMux2` 参数。Atto 的三段式版本号和默认打包目录保持独立。见[实测对照](../EXPERIMENT.md)。

## 2026-12-17 V2.3 数据旁路与 RAM

保留简单 ALU 和写回缓冲旁路，Load 依赖等待写回。相对 V2.2，Dhrystone 单位频率性能下降约 2.1%。

采用独立的 8 KiB 指令 RAM 和 4 KiB 单端口数据 RAM。数据区按字节独立写使能，综合使用 4 块 SP。当前映射未节省 BSRAM，保留字节写入语义和单拍同步读取。后续固件使用 split4k.ld 和独立数据地址。验证及限制见 [V2.3 配置](legacy_reports/official_v23.md)。

## 2026-12-19 后续 FPGA 布局布线基线

后续 Vex/Murax 的 Gowin 时序和面积实验默认采用 `place_option 2`、`route_option 1`，并在报告中记录两项参数。需要比较布局布线策略时再显式覆盖。

V4.3.1 的单次对比得到 26.686 MHz，27 MHz WNS 为 −0.435 ns，1 个 Setup 违规端点。布局 1、布线 1 得到相同时序结果。该选择尚未满足 27 MHz。原 V4.3.1 交付位流及其构建配置保留用于版本复现。

实验记录见 `experiments/v431-route-options-20261219/EXPERIMENT.md`，布线命令使用 `set_option -place_option 2` 和 `set_option -route_option 1`。
