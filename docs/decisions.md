# 架构决策

## 2026-12-17 V2.3 数据旁路与 RAM

保留简单 ALU 和写回缓冲旁路，Load 依赖等待写回。相对 V2.2，Dhrystone 单位频率性能下降约 2.1%。

采用独立的 8 KiB 指令 RAM 和 4 KiB 单端口数据 RAM。数据区按字节独立写使能，综合使用 4 块 SP。当前映射未节省 BSRAM，保留字节写入语义和单拍同步读取。后续固件使用 split4k.ld 和独立数据地址。验证及限制见 [V2.3 配置](official_v23.md)。

## 2026-12-19 后续 FPGA 布局布线基线

后续 Vex/Murax 的 Gowin 时序和面积实验默认采用 `place_option 2`、`route_option 1`，并在报告中记录两项参数。需要比较布局布线策略时再显式覆盖。

V4.3.1 的单次对比得到 26.686 MHz，27 MHz WNS 为 −0.435 ns，1 个 Setup 违规端点。布局 1、布线 1 得到相同时序结果。该选择尚未满足 27 MHz。原 V4.3.1 交付位流及其构建配置保留用于版本复现。

实验记录见 `experiments/v431-route-options-20261219/EXPERIMENT.md`，布线命令使用 `set_option -place_option 2` 和 `set_option -route_option 1`。

## 2026-12-27 ASIC V6.0.8 取指共用整数加法器

`2f0b036e`（`asic-v6.0.8`）移除独立 PC 加法器。EX 和 MEM 能重叠，因此按 EX 是否占用加法器调度取指。跳转成立后保持原指令、PC 及第二读口，下一空拍计算目标。乘移仍用原拍数。

默认版综合、布线时序、整机 RTL 及布线网表功能回归通过。相对 V6.0.7，CPU 少 11 ALU、多 11 LUT 和 1 FF，整机少 10 CLS、多 13 LUT。同频 CoreMark 和 Dhrystone 分别下降 18.46% 和 35.60%。单加法器方案保留在 V6.0.8，吞吐率或 LUT 优先时选 V6.0.7。未验证 IRQ 版及实板，详见[逐拍计数和资源对比](asic_v6.0.8.md)。
