# V5.0.28 独立回归

基线 `5e02872f9074f4d12d40726bc52c4c3f4085b6a5`。默认、IRQ、外部写回三组，TimerBits=32，BoundsCheck=0。

总计 38 项，通过 38，失败 0，跳过 0，通过率 100.0%，累计耗时 312.984 秒。

## 分类统计

| 类别 | 总数 | 通过 | 失败 | 跳过 | 通过率 | 耗时（秒） |
|---|---:|---:|---:|---:|---:|---:|
| 单元与定向 | 9 | 9 | 0 | 0 | 100.0% | 156.42 |
| 构建报告 | 3 | 3 | 0 | 0 | 100.0% | 0.013 |
| 端到端 IRQ | 5 | 5 | 0 | 0 | 100.0% | 7.479 |
| 端到端 USER1 | 6 | 6 | 0 | 0 | 100.0% | 69.847 |
| 集成 | 11 | 11 | 0 | 0 | 100.0% | 58.41 |
| 静态 | 4 | 4 | 0 | 0 | 100.0% | 20.815 |

## 明细

- pass v5028_ext_socdsp0_soc/write_valid_tb (1.271 秒)
- pass v5028_ext_socdsp0_soc/raw_interlock_tb (1.579 秒)
- pass v5028_ext_socdsp0_soc/read_response_tb (2.481 秒)
- pass v5028_ext_socdsp0_soc/store_regression (2.267 秒)
- pass v5028_socdsp0_irq_soc/raw_interlock_tb (1.12 秒)
- pass v5028_socdsp0_irq_soc/irq_reset_tb (1.044 秒)
- pass v5028_socdsp0_irq_soc/timer_rollover_tb (0.297 秒)
- pass v5028_socdsp0_irq_soc/read_response_tb (2.058 秒)
- pass v5028_socdsp0_irq_soc/store_regression (1.704 秒)
- pass v5028_socdsp0_irq_soc/irq_normal (2.084 秒)
- pass v5028_socdsp0_irq_soc/irq_fetch_stall (2.063 秒)
- pass v5028_socdsp0_irq_soc/irq_held (1.143 秒)
- pass v5028_socdsp0_irq_soc/irq_held_fetch (1.145 秒)
- pass v5028_socdsp0_soc/write_valid_tb (41.145 秒)
- pass v5028_socdsp0_soc/raw_interlock_tb (3.173 秒)
- pass v5028_socdsp0_soc/upper_src_tb (20.353 秒)
- pass v5028_socdsp0_soc/fetch_offset_tb (10.393 秒)
- pass v5028_socdsp0_soc/branch_alu_tb (29.071 秒)
- pass v5028_socdsp0_soc/timer_rollover_tb (4.947 秒)
- pass v5028_socdsp0_soc/timer_bus_tb (12.501 秒)
- pass v5028_socdsp0_soc/read_response_tb (9.709 秒)
- pass v5028_socdsp0_soc/loader_bus_tb (7.557 秒)
- pass v5028_socdsp0_soc/store_regression (14.261 秒)
- pass v5028_socdsp0_soc/write_valid_tb (47.262 秒)
- pass v5028_socdsp0_soc/rf_address_tb (1.681 秒)
- pass v5028_socdsp0_soc/USER1_mode0 (7.765 秒)
- pass v5028_socdsp0_soc/USER1_mode1 (13.999 秒)
- pass v5028_socdsp0_irq_soc/USER1_mode0 (8.97 秒)
- pass v5028_socdsp0_irq_soc/USER1_mode1 (16.755 秒)
- pass v5028_ext_socdsp0_soc/USER1_mode0 (7.71 秒)
- pass v5028_ext_socdsp0_soc/USER1_mode1 (14.648 秒)
- pass git_diff_check (0.361 秒)
- pass v5028_socdsp0_irq_soc (6.741 秒)
- pass v5028_socdsp0_irq_soc (0.003 秒)
- pass v5028_ext_socdsp0_soc (5.678 秒)
- pass v5028_ext_socdsp0_soc (0.007 秒)
- pass v5028_socdsp0_soc (8.035 秒)
- pass v5028_socdsp0_soc (0.003 秒)

## 限制与风险

- 未在物理 FPGA 上测试，未执行 SDF 或多种子布线。
- 打包复建、test_dsp 和跑分由主代理负责。
- Verilator lint 允许非致命警告，包含 Gowin 仿真库和生成 RTL 的宽度警告，见各 lint 日志。
- 初次 USER1 测试误用旧测试台，导致 elaboration 失败。修正为 status8 台及正确参数后六项通过。初次无效运行未计入正式统计。
- 未采集代码覆盖率。测试台报告的检查次数见明细。

USER1 结果按配置和 RAM_RESULTS 模式串行运行。构建报告检查已有 PnR 文件的完整性、非负 setup/hold 和资源统计。
