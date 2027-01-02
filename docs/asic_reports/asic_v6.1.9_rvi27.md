# AsicNano V6.1.9 RVI 取指时序优化

2027-01-02 · Tang Nano 4K · GW1NSR-LV4CQN48PC6/I5 · Gowin Education 1.9.11.03

**无压缩、无中断的 PC13 RVI 在 27 MHz 约束下通过建立与保持检查。** Gowin 布线后报告 Fmax 27.491 MHz，最小系统时钟网裕量 +0.090 ns。仅验证了 27 MHz 这个目标。实际 PLL 仍为 20 MHz，未上板。

## 基准和范围

实验分支 `exp/asic619-rvi27` 基于 `7dc7bd0da00339dc10e573c4d5a887ee3c92b69a`。输入为 AsicNano 工作树的 V6.1.9 板级工程 `build/asic_v619_soc`。对照为[上一轮自动时序分析](asic_v6.1.9_autosta.md)的同目标构建。两组均采用 27 MHz 约束、place 2、route 1、原有 Zmmul 和双边沿取指。锁定 CPU 逻辑及其余单元，只调整存储块位置。完整重建后，去注释的布线 Verilog 与原工程相同，SDC 与对照组逐字节相同。

## 对照结果

| 方案 | Fmax MHz | sys_clk 最差 ns | 首条建立 ns | 保持 ns | 建立 / 保持违例端点 |
|---|---:|---:|---:|---:|---:|
| 自动约束基线 | 26.051 | −1.191 | −0.674 | +0.708 | 11 / 0 |
| 仅改 route 2 | 24.339 | −3.002 | −2.024 | +0.708 | 38 / 0 |
| 仅改 route_maxfan 为 12 或 16 | 26.051 | −1.191 | −0.674 | +0.708 | 11 / 0 |
| 移动两块指令 RAM 和两块数据 RAM | 28.512 | −0.099 | +0.982 | +0.708 | 1 / 0 |
| 再交换两块 RF 的物理位置 | **27.491** | **+0.090** | **+0.331** | **+0.708** | **0 / 0** |

27 MHz 时，状态寄存器上升沿至 IRAM 下降沿约有 18.518 ns。最差报告路径从 state[0] 出发，经 pcAdd、im、pick、操作数选择、加法器和地址选择到 IRAM bank 1 AD[10]。两次的中间选位支路不同。比较同一段 SDF 连线，`system_ramBus_cmd_payload_address_9_s0/F` 到 `ram_ram_1/AD[10]` 的慢角延迟从 3.264 ns 降到 1.646 ns。地址选择 LUT 仍在 R8C24[2][A]，bank 1 从第 0 号 RAM 位置移到第 4 号位置。

Gowin 的 Fmax 摘要和前 25 条路径没有反映全部违例。仅移动四块 RAM 的方案在 `execute_FazySrc_useA` 上仍有负裕量。交换 RF 的两个物理位置后，useA 扇出保持 32，最差裕量变为 +0.090 ns。选用零违例方案。额外尝试的控制 LUT、状态寄存器换位方案未选用，部分物理约束存在冲突或增加了 CLS。

## 布局与资源

物理编号均为 BSRAM_R10 内的位置。逻辑地址、各 bank 连接、固件和 RF 端口保持原样。

| 存储块 | 原位置 | 新位置 |
|---|---|---|
| 指令 RAM bank 0、1、2、3 | 1、0、6、7 | 5、4、6、7 |
| 数据 RAM 第 0、1 块 | 4、5 | 0、1 |
| RF 两个副本 | 2、3 | 3、2 |

在 888 条 DB 记录中只改动 6 条。仅重新布线的试验及从原始工程执行 `run all` 的结果，在去除文件头注释后的位流上完全相同。

| 层级 | LUT | FF | ALU | CLS | BSRAM | DSP |
|---|---:|---:|---:|---:|---:|---:|
| CPU，前后相同 | 303 | 49 | 32 | 186 | 2 | 0 |
| 整机，前后相同 | 516 | 177 | 67 | 328 | 8 | 0 |

CPU CLS 由 DB 统计，含 168 个独占和 18 个共享。整机取 Gowin 报告。此次没有改变 ASIC 输入。

## 回归验证

自动时序回归通过，包括重新生成 SDC、联合 UNSAT、实例改名、过宽豁免 SAT 及破坏 RF 发射的反例。Verilator 使用 V6.1.9 相同的固件复测，整个 `o3_results.json` 与基线的 SHA256 一致。下表的总分按工作频率折算，仅每 MHz 指标来自 RTL 短测。

| 测试 | 周期 | 退休指令 | 每 MHz | 20 MHz 折算 | 27 MHz 折算 |
|---|---:|---:|---:|---:|---:|
| Zmmul CoreMark -O3 | 700,598 | 250,881 | 1.427352 | 28.55 | 38.54 |
| Dhrystone 100 次 | 73,826 | 36,213 | 0.770937 DMIPS | 15.42 DMIPS | 20.82 DMIPS |

## 复现

从实验工作树根目录执行。需已有 V6.1.9 板级构建，保留 RTL、RAM 初始化、约束、工程及 PNR 数据库。输出目录须为新目录。

```powershell
$src = '../../asic_worktree/build/asic_v619_soc'
$out = 'build/verified/asic_v619_soc'
./script/fpga/build.ps1 -AutoStaSource $src -AutoStaOutput $out -AutoStaRvi27
python -B tests/asic/auto_sta_test.py ../../asic_worktree/build $out
python -B script/fpga/cls_audit.py "$out/impl/pnr" "$out/cls.csv"
Copy-Item -LiteralPath "$src/firmware_o3" -Destination "$out/firmware_o3" -Recurse
python -B script/fpga/benchmark.py $out --coremark-o3
```

[构建入口](../../script/fpga/build.ps1)的 `-AutoStaRvi27` 仅用于 27 MHz 分析。该选项会重新生成 SAT 时序约束，校验网表和每个实例的位置，若存在建立或保持违例、负裕量或报告频率低于目标则报错。普通构建路径保持原样。由于系统时钟约束高于 PLL 的实际输出，Gowin 会提示 TA1123。不要把该输出当成已运行在 27 MHz 的板级交付件。
