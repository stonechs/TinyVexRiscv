# 文档索引

## AsicNano 开发历程

[中文版](AsicNano_development_retrospective.md) · [English retrospective](AsicNano_development_retrospective.en.md)

[从 Murax 到 181 个 CPU CLS](AsicNano_development_retrospective.md) 回顾上游移植、area 与 Fazy 分支，到 AsicNano V6.0.34 的开发过程。文中用逐拍记录、网表和跑分解释架构取舍，附 V6.0.24 至 V6.0.34 的布线对照。

## AsicNano V6.0.23 处理器与 SoC 设计说明

[中文版 PDF](AsicNano_cpu_design_v6023.pdf) · [English PDF](AsicNano_cpu_design_v6023.en.pdf)

两份文档页码对应，涵盖三级流水线、PC 与写回寄存器复用、多拍乘移、存储器与 JTAG 接口。第 7 页汇总跑分、CPU 和整机的 FPGA 资源及 ASIC 等效门数。

[AsicNano 设计与优化复盘](AsicNano_design_and_optimization.md) 从无 DSP 基线追溯到 V6.0.23，说明乘移、写回和 PC 如何复用，比较 24 个版本的资源、时序及关键阶段的性能代价。

## 版本报告

- [AsicNano](asic_reports/) · ASIC 版本、面积数据及相关实验
- [SkyWater 130 nm 面积评估](asic_sky130.md) · V6.0.33 与 V6.0.34 的 CPU、整机及寄存器堆开销
- [Fazy](fazy_reports/) · Fazy 版本报告和构建数据
- [V4](v4_reports/) · V4 版本、资源及实验记录
- [历史版本](legacy_reports/) · V1 至 V3 和早期构建记录

## 测试与分析

- [跑分报告](benchmark_reports/) · CoreMark、Dhrystone 和历版性能
- [架构分析](architecture_reports/) · 流水线、取指、跳转、乘移、资源和时序实验
- [基准测试源码与构建](benchmarks.md)

## 项目文档

- [项目状态](project_status.md)
- [架构决策](decisions.md)
- [工具链环境](environment.md)
- [已知问题](known_failures.md)
- [JTAG 接口](jtag_port.md)
- [ASIC 基线](asic_baseline.md)
- [Nangate45 评估](asic_nangate45.md)
- [SAED32 评估](asic_saed32.md)
