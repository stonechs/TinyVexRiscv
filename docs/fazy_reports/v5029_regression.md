# V5.0.29 独立回归

三套配置均使用 TimerBits=32、SocDsp=0、BoundsCheck=0，分别为默认、中断开启和外部 FF 写回。

总计 30 项，通过 30，失败 0，跳过 0，通过率 100.0%，累计 132.857 秒。

| 类别 | 总数 | 通过 | 失败 | 跳过 | 通过率 | 秒 |
|---|---:|---:|---:|---:|---:|---:|
| 单元 | 10 | 10 | 0 | 0 | 100.0% | 51.708 |
| 构建 | 3 | 3 | 0 | 0 | 100.0% | 0.008 |
| 端到端 | 7 | 7 | 0 | 0 | 100.0% | 55.692 |
| 集成 | 6 | 6 | 0 | 0 | 100.0% | 12.225 |
| 静态 | 4 | 4 | 0 | 0 | 100.0% | 13.224 |

## 面积与时序

Fmax 取 Gowin 报告的全局值，Setup、Hold 取各路径最小余量。

| 配置 | LUT | ALU | FF | CLS | BSRAM | DSP | Fmax MHz | Setup ns | Hold ns |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| v5029_socdsp0_soc | 501 | 79 | 196 | 399 | 8 | 2 | 30.878 | 4.652 | 0.565 |
| v5029_socdsp0_irq_soc | 541 | 79 | 212 | 430 | 8 | 2 | 29.605 | 2.096 | 0.587 |
| v5029_ext_socdsp0_soc | 607 | 79 | 227 | 431 | 8 | 2 | 32.048 | 5.835 | 0.708 |

## 明细

- pass v5029_socdsp0_soc/factor_lane_tb (2.596 秒)
- pass v5029_socdsp0_soc/dsp_tb (9.269 秒)
- pass v5029_socdsp0_soc/dsp_lane_tb (4.624 秒)
- pass v5029_socdsp0_soc/ex_writeback_tb (2.819 秒)
- pass v5029_socdsp0_soc/raw_interlock_tb (1.514 秒)
- pass v5029_socdsp0_soc/store_regression (3.178 秒)
- pass v5029_socdsp0_soc/USER1_mode0 (4.683 秒)
- pass v5029_socdsp0_soc/USER1_mode1 (12.193 秒)
- pass v5029_socdsp0_irq_soc/factor_lane_tb (4.356 秒)
- pass v5029_socdsp0_irq_soc/dsp_tb (11.31 秒)
- pass v5029_socdsp0_irq_soc/dsp_lane_tb (5.564 秒)
- pass v5029_socdsp0_irq_soc/ex_writeback_tb (3.088 秒)
- pass v5029_socdsp0_irq_soc/raw_interlock_tb (1.426 秒)
- pass v5029_socdsp0_irq_soc/store_regression (2.57 秒)
- pass v5029_socdsp0_irq_soc/irq_reset_tb (1.806 秒)
- pass v5029_socdsp0_irq_soc/USER1_mode0 (9.945 秒)
- pass v5029_socdsp0_irq_soc/USER1_mode1 (12.373 秒)
- pass v5029_ext_socdsp0_soc/dsp_lane_tb (5.879 秒)
- pass v5029_ext_socdsp0_soc/ex_writeback_tb (2.203 秒)
- pass v5029_ext_socdsp0_soc/raw_interlock_tb (1.476 秒)
- pass v5029_ext_socdsp0_soc/store_regression (2.061 秒)
- pass v5029_ext_socdsp0_soc/USER1_mode0 (4.992 秒)
- pass v5029_ext_socdsp0_soc/USER1_mode1 (9.7 秒)
- pass git_diff_check (0.16 秒)
- pass v5029_socdsp0_soc (4.398 秒)
- pass v5029_socdsp0_soc (0.003 秒)
- pass v5029_socdsp0_irq_soc (4.095 秒)
- pass v5029_socdsp0_irq_soc (0.002 秒)
- pass v5029_ext_socdsp0_soc (4.571 秒)
- pass v5029_ext_socdsp0_soc (0.003 秒)

## 限制与风险

- 未进行物理 FPGA 测试、SDF 或多种子布线。
- Verilator lint 允许非致命警告，详细日志保存在本地实验目录。
- 构建项核验已有正式构建产物与时序报告，构建由主代理执行。
- 初次辅助仿真误用了 dsp_registered_tb 模块名，已改为 dsp_tb 并在正式 RTL 通过。初次无效运行未计入。
- 性能数据读取主代理正式构建的 bench/results.json，仿真跑分不等同硬件实测。
- 未采集代码覆盖率。定向测试台自报检查次数见 checks。

## 初筛

共 15 项，通过 14，失败 1，跳过 0，耗时 110.158 秒。
初筛 dsp_registered_tb 顶层名错误，已改用 dsp_tb，并在正式默认与 IRQ RTL 通过。初筛 RTL 与正式默认 RTL 的 SHA-256 相同。
初筛不计入正式统计。
