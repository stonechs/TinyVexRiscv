# AsicNano V6.0.23 恢复 V6.0.21 的乘移数据通路

2026-12-28。V6.0.23 从 [V6.0.21](asic_v6.0.21.md)（`0fd028c2`）恢复 [FazyDatapath.scala](../../src/fazy/scala/FazyDatapath.scala)。这是 [V6.0.22](asic_v6.0.22.md) 唯一改动的硬件源文件。保留 V6.0.22 的标签、双语乘移说明和[四版对比](asic_v6.0.19_to_v6.0.22.md)。

## 恢复范围

- 移位量为零时首拍完成。非零移位首拍将计数更新为 N−1，后续在计数为 0 时完成最后一步。
- MUL 首拍后从 6、14 或 30 开始计数。乘数低 16 位保留专用选择树，高 16 位恢复直接索引。高半乘法在计数为 0 时处理 bit 31，计数回绕到 31 时做最后一次右移。
- 仍使用共享 32 位加减法器和写回寄存器。无外部阻塞时移位用 N+1 拍 EX，MUL 用 8、16 或 32 拍 EX，高半乘法用 33 拍 EX，最后再用一拍 MEM。

## FPGA 结果

默认配置关闭 IRQ。使用 Gowin Education 1.9.11.03，器件 GW1NSR-LV4CQN48PC6/I5，布局选项 2、布线选项 1。CPU 取综合层级 `system_cpu`，整机取布局布线结果并包含 CPU。

| 层级 | 版本 | LUT | FF | ALU | BSRAM | DSP | CLS | 全局 Fmax（MHz） |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| CPU | V6.0.22 | 248 | 66 | 32 | 2 | 0 | — | — |
| CPU | V6.0.23 | 252 | 66 | 32 | 2 | 0 | — | — |
| 整机 | V6.0.22 | 475 | 193 | 67 | 8 | 0 | 411 | 27.676 |
| 整机 | V6.0.23 | 480 | 193 | 67 | 8 | 0 | 406 | 27.300 |

27 MHz 下最小建立余量为 0.407 ns，最小保持余量为 0.708 ns，建立和保持违例端点均为零。与 V6.0.21 对照，Tcl、SDC、CST 和生成的 `MuraxJtag.v` 逐字节一致。RTL 的 SHA-256 为 `442fea8572ce37567128dcd0f919d4365db50ac6ffe97c1e905f22f045f3a865`。布线后网表 `MuraxV4.vo` 和位流 `MuraxV4.fs` 均只有生成时间注释不同。

## 仿真跑分

V6.0.21、V6.0.22 和 V6.0.23 的两份测试固件及 `bench/o3_results.json` 逐字节一致。CoreMark 采用 Zmmul `-O3 -flto`，仅运行一次迭代，未达到正式计分时长。Dhrystone 运行 100 次。下表按仿真周期和各自布线频率折算。

| 指标 | V6.0.22 | V6.0.23 |
|---|---:|---:|
| CoreMark 周期 / 退休指令 / 乘法次数 | 972,637 / 250,881 / 9,468 | 972,637 / 250,881 / 9,468 |
| CoreMark/MHz | 1.028133 | 1.028133 |
| CoreMark @ 27 MHz / Fmax | 27.76 / 28.45 | 27.76 / 28.07 |
| Dhrystone 100 周期 / 退休指令 | 81,629 / 36,213 | 81,629 / 36,213 |
| DMIPS/MHz | 0.697242 | 0.697242 |
| DMIPS @ 27 MHz / Fmax | 18.83 / 19.30 | 18.83 / 19.03 |

## ASIC 等效门数

用 Yosys + ABC 对新生成的 RTL 重新映射。两库的 `area.json` 与 V6.0.21 逐项一致。[Nangate45](../asic_nangate45.md) 以 NAND2_X1 为 1 GE，[SAED32 RVT SS](../asic_saed32.md) 以 NAND2X0_RVT 为 1 GE。RF 单列时排除 32 × 32 位寄存器堆及其同步读端口，展开时将其映射到标准单元。整机均不计 6 个 SP 存储器硬宏、PLLVR 和 GW_JTAG。各数值独立四舍五入，差值按取整前的数据计算。

| 单元库 | RF | CPU GE（V6.0.22 → V6.0.23） | 整机 GE（V6.0.22 → V6.0.23） | CPU、整机各变化 GE |
|---|---|---:|---:|---:|
| Nangate45 | 单列 | 1,908 → 1,885 | 3,508 → 3,485 | −23 |
| Nangate45 | 展开 | 15,563 → 15,486 | 17,170 → 17,093 | −77 |
| SAED32 RVT SS | 单列 | 1,796 → 1,785 | 3,273 → 3,262 | −12 |
| SAED32 RVT SS | 展开 | 11,679 → 12,229 | 13,135 → 13,685 | +550 |

选择 V6.0.21 的依据是两套库在 RF 单列时的核心逻辑均更小。若采用 SAED32 且用标准单元实现整个寄存器堆，V6.0.22 更省面积。两版在各自相同配置下的时序单元 GE 不变，差异来自组合逻辑映射。未做 ASIC 布局布线或时序分析。

## 验证与复现

在空的 `build/asic_v6023_soc` 输出目录下运行。没有旧版固件时可用 `./script/fpga/firmware.ps1 -CoreMarkO3` 替代复制步骤。

```powershell
./script/fpga/build.ps1 -SkipArea
Copy-Item -LiteralPath build/asic_v6022_soc/firmware_o3 -Destination build/asic_v6023_soc/ -Recurse
$env:MAKEFLAGS='VM_PARALLEL_BUILDS=0'
python -B script/fpga/benchmark.py build/asic_v6023_soc --coremark-o3
./script/fpga/test_shift.ps1
python -B script/fpga/ff_inventory.py build/asic_v6023_soc/impl/pnr/MuraxV4.vo
python -B script/asic/nangate45.py build/asic_v6023_soc --tech nangate45
python -B script/asic/nangate45.py build/asic_v6023_soc --tech saed32
```

额外使用 Icarus Verilog 将 V6.0.22 和 V6.0.23 在随机取指及数据等待下逐拍对照。100,000 拍中退休 15,843 条指令，5,749 次加载、1,065 次存储和 13,244 次写回均一致。临时对照文件及日志在构建目录的 `compare_tb.v`、`ref.v` 和 `compare.log`。

专项回归通过 198 次移位时长、916 次乘法、10,240 次分支、28,672 次比较与逻辑检查，另通过 PC、立即数、EX/MEM 交替、互连、加载器和 JTAG 测试。布线后功能仿真通过 902 次反馈写回、6 次跳转、35 次访存和 2,048 次 LUI/AUIPC 检查。已生成位流，未上板验证。
