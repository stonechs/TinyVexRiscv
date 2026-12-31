# AsicNano 压缩指令 CPU 280 CLS 实验

- 启动时间为 2026-12-31 00:30:56 -05:00。工作树为 `experiments/asic611-cls`，分支为 `exp/asic611-cls`，主仓库为 `D:\2026work\Vex\asic_worktree`。
- 起点为 `exp/asic610-rvc` 的 `09f11f4f52df8eb40527ecc305a5523c140599bc`。VERSION 保持 6.1.0。
- 目标是在 RVC 开启、PC13、IRQ 关闭、16 MHz 约束下把 CPU 从 302 压到 280 CLS，保持功能和每 MHz 跑分。
- A 低位立即数、B 控制信号、C 寄存器地址、D 半字选择各自加大了面积，仅保留为可选对照。推荐 E，只调整原版布局与布线。
- CPU / 整机从 302 / 449 降为 276 / 427 CLS。报告 Fmax 从 16.495 提升至 17.239 MHz，16 MHz 建立和保持检查通过。未验证 27 MHz 板级时钟。
- [分步测量、复现命令与回归记录](docs/asic_reports/asic_v6.1.0_rvc_cls280.md)包含资源、跑分、ISA 豁免、形式化、网表仿真与三库 GE。保留本地 `build/e3r`、独立复跑 `build/compact16`、`build/tester` 和各步骤输出。
- 本轮保存在实验分支。不同 RTL 需重新生成并审计布局。未合入正式分支，未推送。
