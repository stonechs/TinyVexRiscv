# ASIC V6.0.12 复用写回寄存器与乘移计数器

2026-12-27，基于 [V6.0.11](asic_v6.0.11.md) 及其后的项目约定更新 `a2a2c41c`。保留 RV32I + Zmmul、PC 方案 B、逐位移位和 EX、MEM 交替。LUI、AUIPC 仍使用完整的 20 位立即数，结果为 32 位。默认布线网表中 CPU 从 87 FF 降到 77 FF，整机从 217 FF 降到 207 FF。

## 10 FF 从哪里省下

| 默认布线网表中的 CPU 寄存器 | V6.0.11 | V6.0.12 |
|---|---:|---:|
| EX 指令专用存储 | 29 | 19 |
| 写回、乘移反馈 | 32 | 32 |
| 乘移计数器 | 5 | 5 |
| 取指 PC、EX 高位、预取标志 | 14 | 14 |
| 运行标志、右移补位及其他控制 | 7 | 7 |
| 合计 | 87 | 77 |

1. **指令位 19 至 15 借用写回寄存器。** [FazyPipeline](../../src/fazy/scala/FazyPipeline.scala) 在 EX 空闲且 MEM 可推进时，把 Decode 的这 5 位送到写回字的相同位置。上一条指令已在下降沿写回。需要读 rs1 的指令由同步寄存器堆在发射上升沿直接采样地址。LUI 和 AUIPC 在 EX 取回这 5 位，等到 EX 结束才用运算结果覆盖它们。加载等待时整个写回字保持。默认 13 位 PC 不需要 JAL 偏移的这 5 个高位。
2. **指令位 24 至 20 借用乘移计数器。** [FazyDatapath](../../src/fazy/scala/FazyDatapath.scala) 在发射上升沿装入该字段。立即数移位首拍直接用它，寄存器移位首拍取 rs2 低 5 位，乘法从位 31 开始。只有后续仍需运算的乘移才把计数值写回。其他指令继续把它当作立即数字段。[FazyFetch](../../src/fazy/scala/FazyFetch.scala) 从共享字段读取 JAL 偏移位 11 与 JALR 偏移位 0，包括取指重试。
3. **保留追踪和控制。** EX 和 MEM 的原始指令仍可供 RTL 仿真读取。默认顶层不导出完整指令，综合器移除了不再驱动功能逻辑的 10 位副本。若连接完整指令追踪输出、放宽 PC 地址范围或改变流水重叠关系，需重新检查资源和时序。计数器和写回字各自仍有原来的位宽，节省量只计入 EX 指令存储。

## 同配置综合与布线

Tang Nano 4K，GW1NSR-LV4CQN48PC6/I5，Gowin Education 1.9.11.03，布局 2、布线 1，27 MHz 约束。关闭 IRQ 和越界检查，保留 32 位定时器。CPU 取综合 `impl/gwsynthesis/MuraxV4_syn_rsc.xml` 中的 system_cpu，整机及全局时序取布线 `impl/pnr/MuraxV4.rpt.txt` 和 `impl/pnr/MuraxV4_tr_content.html`。

| 构建 | CPU LUT / FF / ALU | CPU BSRAM / DSP | 整机 LUT / FF / ALU | 整机 BSRAM / DSP | CLS | Fmax (MHz) |
|---|---:|---:|---:|---:|---:|---:|
| V6.0.11 | 325 / 87 / 32 | 2 / 0 | 579 / 217 / 67 | 8 / 0 | 420 | 30.780 |
| 仅复用写回位 19 至 15 | 332 / 82 / 32 | 2 / 0 | 583 / 212 / 67 | 8 / 0 | 416 | 30.214 |
| 加入计数器复用 | 338 / 77 / 32 | 2 / 0 | 593 / 207 / 67 | 8 / 0 | 422 | 31.926 |
| V6.0.12 简化首拍选择和写回选择 | 329 / 77 / 32 | 2 / 0 | 581 / 207 / 67 | 8 / 0 | 418 | 33.673 |

首两轮修改的产物及补丁保留在本机 `build/asic_v6012_imm`、`build/asic_v6012_shared`，仅用于比较映射和布线。专用选择器试接失败的原因见[已知问题](../known_failures.md)。最终版复用现有 EX 有效位选择写回数据，并将首拍的寄存器移位、乘法与计数值分开选择。

相对 V6.0.11，CPU 少 11.49% FF，多 4 LUT。整机少 4.61% FF、多 2 LUT、少 2 CLS。最小 setup / hold 余量从 2.274 / 0.418 ns 变为 7.340 / 0.558 ns，违例端点均为零。最紧 setup 路径从 CPU 寄存器堆 DO[2] 到定时器计数器第 24 位 RESET。全局 Fmax 提高 9.40%，反映本次布局布线结果。板上时钟配置仍为 27 MHz。

## 同固件整机 RTL 短测

CoreMark 用 RV32I + Zmmul、ILP32、Clang 23.1.5、`-O3 -flto` 和一次迭代。Dhrystone 用 GCC 15.2.0、`-O3 -fno-inline` 和 100 次。Verilator 5.055 的 `bench/o3_results.json` 与 V6.0.11 完全一致。总分按计时周期折算，CoreMark 短测未达到正式计分的 10 秒要求。

| 指标 | V6.0.11 | V6.0.12 |
|---|---:|---:|
| CoreMark 周期 / 退休指令 / 乘法 | 948,220 / 250,881 / 9,468 | 948,220 / 250,881 / 9,468 |
| CoreMark/MHz | 1.054608 | 1.054608 |
| CoreMark @27 MHz / 各自 Fmax | 28.47 / 32.46 | 28.47 / 35.51 |
| Dhrystone 周期 / 退休指令 | 78,928 / 36,213 | 78,928 / 36,213 |
| DMIPS/MHz | 0.721103 | 0.721103 |
| DMIPS @27 MHz / 各自 Fmax | 19.47 / 22.20 | 19.47 / 24.28 |

## 构建与验证

默认输出为 `build/asic_v6012_soc`。首次构建可按 [README](../../README.md) 编译固件。本轮沿用上版固件，执行以下命令。

```powershell
./script/fpga/build.ps1
Copy-Item build/asic_v6011_soc/firmware_o3 build/asic_v6012_soc/ -Recurse
$env:MAKEFLAGS='VM_PARALLEL_BUILDS=0'
python -B script/fpga/benchmark.py build/asic_v6012_soc --coremark-o3
./script/fpga/test_shift.ps1
python -B script/fpga/ff_inventory.py build/asic_v6012_soc/impl/pnr/MuraxV4.vo
```

- 与 V6.0.11 对照 30,000 拍随机指令和总线等待，检查 EX 及退休指令、取指地址、数据访问与写回。退休 4,868 条，加载 1,716 次，存储 337 次，写回 4,029 次，未发现差异。临时测试台和日志保留于构建目录的 `compare_tb.v`、`ref.v` 和 `compare.log`。
- RTL 回归通过汇编移位、96 个反馈步骤、916 次乘法、10,240 次分支、17 条取指、4,096 次 AUIPC 地址检查和固定时序测试。
- 无 SDF 布线网表功能仿真通过 902 次反馈检查、JALR 同寄存器读写和加载测试。[新增的立即数测试](../../tests/asic/routed_immediate_tb.v)遍历指令位 24 至 15 的全部 1,024 种取值，各执行一次 LUI 和 AUIPC，核对实际寄存器堆端口的 2,048 次下降沿写回，覆盖跨字段进位。
- 默认位流 `impl/pnr/MuraxV4.fs` 的 SHA-256 为 `81341efbe218f20ca5309765f87d689bbea0904aacaa5d37926f58bde64f72e8`。未上板，未构建 IRQ 版。
