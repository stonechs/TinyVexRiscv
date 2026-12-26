# V5.0.25 回归报告

本次独立验证覆盖 InterruptEnable=0 和 InterruptEnable=1 两种 SoC/板级配置。

|类别|总数|通过|失败|跳过|通过率|计时秒|
|---|---:|---:|---:|---:|---:|---:|
|unit|22|22|0|0|100.0%|109.051|
|integration|2|2|0|0|100.0%|0.922|
|end_to_end|2|2|0|0|100.0%|0.925|
|static|2|2|0|0|100.0%|5.22|
|testbench_compile|26|26|0|0|100.0%|14.015|
|irq_directed|4|4|0|0|100.0%|8.934|
|build_evidence|22|22|0|0|100.0%|未单独计时|
|switch_isolation|10|10|0|0|100.0%|未单独计时|

合计 90 项，失败 0。

## 检查内容

- 单元测试在两种配置分别覆盖取指偏移、RAW 互锁、写回、DSP、分支、上位立即数、loader、timer、store 和写有效控制。
- 集成测试覆盖 BoundsCheck 地址译码，板级端到端测试覆盖 loader ACK、错误门控和两路 RAM 选择。
- 静态检查使用 Verilator --lint-only -Wno-fatal。
- 开关隔离检查确认关闭配置没有 CPU 中断端口、同步器/IRQ 状态、板级 IRQ 引脚或约束，GPIO 读输入绑零。开启配置确认 IRQ 逻辑、EPC/MRET 返回、IRQ 管脚约束与 GPIO 到 CPU 的连接存在。
- 开启中断定向仿真包括常规和停顿条件下 100 次 IRQ/MRET，以及持续电平重入两种测试，核对 EPC、主程序退休次序、ISR 退休、存储次序和 hazard/停顿情况。
- 构建证据核验综合、布局布线、位流、RTL 文件、日志结束标记、建立/保持裕量。综合与布线耗时未计入测试计时。

## 时序裕量（ns）

- v5025_socdsp0_soc：setup 2.873，hold 0.558
- v5025_socdsp0_irq_soc：setup 1.006，hold 0.558

覆盖率未采集，未进行实板测试。定向中断和板级 loader 测试均为 RTL 仿真。

初轮执行发现验证宏未匹配构建的 CPU DSP 配置，且 IRQ 测试沿用了旧版生成信号名。已修正宏和层级信号引用后完整重跑。
