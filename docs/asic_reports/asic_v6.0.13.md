# ASIC V6.0.13 复用写回高五位

2026-12-27，基于 [V6.0.12](asic_v6.0.12.md) 的 `1fc6787c`。默认构建保留 RV32I + Zmmul、单步移位、乘法提前结束、分段 PC 和 EX、MEM 交替。CPU 从 77 FF 降至 72 FF，整机从 207 FF 降至 202 FF。代价是 CPU 增加 14 LUT，整机增加 15 LUT，布线后最高频率下降 7.52%。27 MHz 下时序通过。

## 数据如何复用

| 默认布线后 CPU 寄存器 | V6.0.12 | V6.0.13 |
|---|---:|---:|
| EX 指令及功能码 | 19 | 13 + 1 |
| 写回及乘移反馈 | 32 | 27 + 5 |
| 乘移计数器 | 5 | 5 |
| 取指、PC 高位及预取标志 | 14 | 14 |
| 运行、补位和其他控制 | 7 | 7 |
| 合计 | 77 | 72 |

- [FazyPipeline](../../src/fazy/scala/FazyPipeline.scala) 在发射上升沿把指令位 31、29 至 26 装入写回字的位 31 至 27。上一条 MEM 已经在下降沿提交。原来的位 19 至 15 和计数器复用继续保留。默认顶层不导出完整跟踪指令，综合后 `FazyPipeline_saved` 由 19 位减至 13 位，另有 1 位 `fn30`，净省 5 FF。
- OP、OP-IMM、LUI 和 AUIPC 在 EX 结束时用计算结果覆盖这 5 位，多拍乘移每拍都能使用完整的 32 位反馈。访存请求等待时保持原偏移。加载数据另走加载通路，地址低两位仍由原写回字保存。
- [FazyFetch](../../src/fazy/scala/FazyFetch.scala) 在跳转的下一拍及重试期间还需要偏移，故不让链接值覆盖这 5 位。[FazyDBus](../../src/fazy/scala/FazyDatapath.scala) 复用加载扩展选择器，写回 JAL、JALR 时清零寄存器堆输入的高五位。默认 PC 最大 0x1FFC，链接值最大 0x2000。PC 宽度达到 27 位时回退到单独存储高位的路径。合并暂存区导致链接值污染的试验见[已知问题](../known_failures.md)。
- 对 OP 且位 25 为 1 的编码，在 Decode 把位 31 至 26 做或归约，存入原位 30 对应的功能位。仅当归约为 0 且位 14 为 0 时启动 Zmmul。由此在乘法覆盖反馈字之后仍能判定指令类型。其他指令保留位 30，包括 SUB、SRA 和完整的 U 型立即数。EX 和 MEM 的原始指令仍可供 RTL 仿真追踪。

## 同配置综合及布线

Tang Nano 4K，GW1NSR-LV4CQN48PC6/I5，Gowin Education 1.9.11.03，布局 2、布线 1，27 MHz。两版均关闭 IRQ 和越界检查，保留 32 位定时器。CPU 取综合 `impl/gwsynthesis/MuraxV4_syn_rsc.xml` 的 system_cpu，整机资源和时序取 `impl/pnr/MuraxV4.rpt.txt` 与 `impl/pnr/MuraxV4_tr_content.html`。

| 构建 | CPU LUT / FF / ALU | CPU BSRAM / DSP | 整机 LUT / FF / ALU | 整机 BSRAM / DSP | CLS | Fmax (MHz) |
|---|---:|---:|---:|---:|---:|---:|
| V6.0.11 | 325 / 87 / 32 | 2 / 0 | 579 / 217 / 67 | 8 / 0 | 420 | 30.780 |
| V6.0.12 | 329 / 77 / 32 | 2 / 0 | 581 / 207 / 67 | 8 / 0 | 418 | 33.673 |
| V6.0.13 | 343 / 72 / 32 | 2 / 0 | 596 / 202 / 67 | 8 / 0 | 417 | 31.140 |

相对上版 CPU 少 6.49% FF，整机少 2.42% FF。首版直接判断访存是否完成，CPU 为 353 LUT、72 FF。改用指令类别决定哪些运算更新高位，并合并移位译码条件，最终少用 10 LUT。相比上版仍增加了暂存输入选择、使能、功能码及链接写回控制。整机少 1 CLS，单次布局结果不代表 ASIC 标准单元面积。

27 MHz 下最小 setup / hold 余量由 7.340 / 0.558 ns 变为 2.462 / 0.563 ns，违例端点均为零。最紧 setup 路径由数据 RAM 的 DO[15] 到寄存器堆的 DI[16]。

## 同固件整机 RTL 短测

| 指标 | V6.0.12 | V6.0.13 |
|---|---:|---:|
| CoreMark 周期 / 退休指令 / 乘法 | 948,220 / 250,881 / 9,468 | 948,220 / 250,881 / 9,468 |
| CoreMark/MHz | 1.054608 | 1.054608 |
| CoreMark @27 MHz / 各自 Fmax | 28.47 / 35.51 | 28.47 / 32.84 |
| Dhrystone 周期 / 退休指令 | 78,928 / 36,213 | 78,928 / 36,213 |
| DMIPS/MHz | 0.721103 | 0.721103 |
| DMIPS @27 MHz / 各自 Fmax | 19.47 / 24.28 | 19.47 / 22.46 |

沿用上版 RV32I + Zmmul、ILP32 固件。CoreMark 使用 Clang 23.1.5 `-O3 -flto`，一次迭代。Dhrystone 使用 GCC 15.2.0 `-O3 -fno-inline`，100 次。Verilator 5.055 计时，按频率折算总分。CoreMark 短测未达到正式计分所需的 10 秒。

## 复现和验证

```powershell
./script/asic/build.ps1
Copy-Item build/asic_v6012_soc/firmware_o3 build/asic_v6013_soc/ -Recurse
$env:MAKEFLAGS='VM_PARALLEL_BUILDS=0'
python -B script/asic/benchmark.py build/asic_v6013_soc --coremark-o3
./script/asic/test_shift.ps1
python -B script/asic/ff_inventory.py build/asic_v6013_soc/impl/pnr/MuraxV4.vo
```

- 默认构建目录为 `build/asic_v6013_soc`。与 V6.0.12 的 RTL 对照 30,000 拍，随机改变指令和总线等待。退休 4,868 条，加载 1,716 次、存储 337 次、写回 4,029 次。取指地址、EX 和退休指令、数据访问以及寄存器堆写回一致。临时测试台与日志为构建目录内的 `compare_tb.v`、`ref.v` 和 `compare.log`。
- 9 个固件文件的 SHA-256 与上版一致，`bench/o3_results.json` 逐字节相同。RTL 回归覆盖汇编移位、96 次反馈、916 次乘法、10,240 次分支、12 次跳转重试、4,096 次 PC 检查和固定交替时序。[乘法测试](../../tests/asic/serial_mul_tb.v) 新增遍历 508 个不受支持的奇数 funct7 的 OP 编码，验证不启动乘法、不写回。
- 无 SDF 布线网表功能回归通过 902 次反馈、29 次加载相关写入和 2,048 次 LUI/AUIPC 写回检查。[跳转测试](../../tests/asic/routed_pc_tb.v) 核对 6 次写回，覆盖 JALR 源与目标同寄存器、负偏移的 JAL、JALR 和 BEQ、0x1FFC 链接进位及保留编码。
- 默认位流 `impl/pnr/MuraxV4.fs` 的 SHA-256 为 `819ab5a99946e06a981d032f0de220f73960dd0a6b380dbf11e812108635437e`。未上板，未构建 IRQ 和宽 PC 版本。
