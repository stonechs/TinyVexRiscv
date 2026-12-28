# ASIC V6.0.22 乘移计数与乘数选位

2026-12-28。由 [V6.0.21](asic_v6.0.21.md)（`0fd028c2`）合入 [248 LUT 实验](asic6021-lut.md)（`6b22800a`）。默认版维持 RV32I + Zmmul、32 位共享加减法器、13 位 PC、32 位计时器、8 KiB 指令 RAM、4 KiB 数据 RAM 和 JTAG 加载与状态读回。IRQ 和越界检查关闭。

## FPGA 资源

| 层级 | 版本 | LUT | FF | ALU | BSRAM | DSP | CLS | 全局 Fmax (MHz) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| CPU | V6.0.21 | 252 | 66 | 32 | 2 | 0 | — | — |
| CPU | V6.0.22 | **248** | 66 | 32 | 2 | 0 | — | — |
| 整机 | V6.0.21 | 480 | 193 | 67 | 8 | 0 | 406 | 27.300 |
| 整机 | V6.0.22 | **475** | 193 | 67 | 8 | 0 | **411** | **27.676** |

CPU 取综合 `system_cpu` 并核对布线后网表。整机数据取布局布线报告，含 CPU。Gowin Education 1.9.11.03，GW1NSR-LV4CQN48PC6/I5，布局 2、布线 1。与 V6.0.21 使用相同的 Tcl、时钟和管脚约束。27 MHz 最小建立余量 0.407 → 0.905 ns，最小保持余量 0.708 → 0.709 ns。建立和保持违例端点均为零。

CPU 减少 4 LUT（1.59%），整机减少 5 LUT（1.04%）。CPU 专用 MUX2_LUT5/6/7/8 从 172/52/13/2 增至 176/54/14/3。整机多占 5 CLS，FF、ALU、BSRAM、DSP 数量不变。[V6.0.21 清单](asic6021-lut.csv)与 [248 LUT 清单](asic6021-lut-fast.csv)记录各实例的逻辑功能、输入和输出。

## 合入范围

本轮仅改变 [FazyShift](../src/fazy/scala/FazyDatapath.scala) 的实现。

- 移位与乘法共用剩余步数计数器。寄存器移位直接装入 rs2 低五位，立即数移位首拍保持已捕获的量。后续复用同一个递减器。移位量为 0 时首拍结束，非零时用 N+1 拍 EX。
- MUL 首拍后装入 7、15 或 31，使用递减结果扫描乘数，仍需 8、16 或 32 拍 EX。MULH、MULHSU、MULHU 在 count=1 处理最后一位，count=0 排空，共 33 拍 EX。
- 乘数高 16 位使用四组选择器，每组固定 index[2:1]，先按 index[3]、index[0] 选位。保留实验版的分组和专用选择器连接。

选择 248 LUT 方案的依据是整机 LUT。另一份 246 LUT 混合计数实验（`26539c0e`）占 476 LUT、416 CLS，比本版多 1 LUT、5 CLS。该实验单独保留。

## 跑分

两版的 Gowin Tcl、时序约束、两份 ILP32 固件及 Verilator 5.055 的 `bench/o3_results.json` 逐字节相同。CoreMark 采用 Zmmul，Clang 23.1.5 `-O3 -flto`，仅一次迭代，未达到正式计分时长。Dhrystone 使用 GCC 15.2.0 `-O3 -fno-inline`。总分按仿真周期和给定频率折算，未在板上测量。

| 指标 | V6.0.21 | V6.0.22 |
|---|---:|---:|
| CoreMark 周期 / 退休指令 / 乘法 | 972,637 / 250,881 / 9,468 | 972,637 / 250,881 / 9,468 |
| CoreMark/MHz | 1.028133 | 1.028133 |
| CoreMark @27 MHz / 各自 Fmax | 27.76 / 28.07 | 27.76 / 28.45 |
| Dhrystone 100 周期 / 退休指令 | 81,629 / 36,213 | 81,629 / 36,213 |
| DMIPS/MHz | 0.697242 | 0.697242 |
| DMIPS @27 MHz / 各自 Fmax | 18.83 / 19.03 | 18.83 / 19.30 |

## ASIC 等效门数

FPGA 回归通过后，用 Yosys 0.71+50 和 ABC 映射同一组默认 RTL。按 [Nangate45](asic_nangate45.md) 的 NAND2_X1 和 [SAED32 RVT SS](asic_saed32.md) 的 NAND2X0_RVT 分别折算。RF 单列时不计 32 × 32 寄存器堆及同步读端口，展开时用标准单元实现。整机包括一份 CPU，均排除 6 个 SP、PLLVR 和 GW_JTAG 硬宏。

| 单元库 | RF | 层级 | 组合 GE 旧 → 新 | 时序 GE 旧 → 新 | 总 GE 旧 → 新 | 变化 GE |
|---|---|---|---:|---:|---:|---:|
| Nangate45 | 单列 | CPU | 1,493.67 → 1,516.67 | 391.00 → 391.00 | 1,884.67 → 1,907.67 | +23.00 |
| Nangate45 | 单列 | 整机 | 2,379.67 → 2,402.67 | 1,105.33 → 1,105.33 | 3,485.00 → 3,508.00 | +23.00 |
| Nangate45 | 展开 | CPU | 8,929.67 → 9,006.33 | 6,556.33 → 6,556.33 | 15,486.00 → 15,562.67 | +76.67 |
| Nangate45 | 展开 | 整机 | 9,822.33 → 9,899.00 | 7,270.67 → 7,270.67 | 17,093.00 → 17,169.67 | +76.67 |
| SAED32 | 单列 | CPU | 1,492.83 → 1,504.50 | 291.67 → 291.67 | 1,784.50 → 1,796.17 | +11.67 |
| SAED32 | 单列 | 整机 | 2,426.17 → 2,437.83 | 835.33 → 835.33 | 3,261.50 → 3,273.17 | +11.67 |
| SAED32 | 展开 | CPU | 7,223.00 → 6,673.00 | 5,006.33 → 5,006.33 | 12,229.33 → 11,679.33 | -550.00 |
| SAED32 | 展开 | 整机 | 8,135.17 → 7,585.17 | 5,550.00 → 5,550.00 | 13,685.17 → 13,135.17 | -550.00 |

与 248 LUT 实验采用相同的库及输入，映射结果一致。按未舍入数值计算差值。两库时序 GE 均未变化。RF 单列时，Nangate45 增加 17 GE，SAED32 RVT SS 增加 11.67 GE。RF 展开时，SAED32 减少 550 GE，反映寄存器堆与其他逻辑的共同映射变化。未做 ASIC 布局布线或时序分析。

## 正式版验证

正式版在 `asic_worktree/build/asic_v6022_soc` 从 Scala 重新构建，使用 V6.0.21 的相同固件。生成的 `MuraxJtag.v` 与 248 LUT 实验逐字节相同，布线网表仅生成时间注释不同。RTL 的 SHA-256 为 `c337c5d9347e7ef21c610677e962ee203cd2e8a635a7a6059a2767e275dffea2`。

```powershell
./script/asic/build.ps1 -SkipArea
Copy-Item -LiteralPath build/asic_v6021_soc/firmware_o3 -Destination build/asic_v6022_soc/ -Recurse
$env:MAKEFLAGS='VM_PARALLEL_BUILDS=0'
python -B script/asic/benchmark.py build/asic_v6022_soc --coremark-o3
./script/asic/test_shift.ps1
python -B script/asic/ff_inventory.py build/asic_v6022_soc/impl/pnr/MuraxV4.vo
python -B script/asic/nangate45.py build/asic_v6022_soc --tech nangate45
python -B script/asic/nangate45.py build/asic_v6022_soc --tech saed32
```

没有上一版固件时，可用 `./script/asic/firmware.ps1 -CoreMarkO3` 替代复制步骤。构建脚本会保护已有输出目录。

- 随机等待下与 V6.0.21 的 CPU RTL 逐拍对照 100,000 拍，退休 15,843 条，5,749 次加载、1,065 次存储和 13,244 次写回一致。临时对照文件及日志在构建目录的 `compare_tb.v`、`ref.v`、`compare.log`。
- 198 次移位时长、916 次乘法、10,240 次分支、28,672 次比较与逻辑检查通过。共享 PC、立即数、交替 EX/MEM、互连、加载器和 JTAG 回归通过。
- 布线后网表功能仿真通过 902 次反馈与寄存器写回、6 次跳转、35 次访存写回和 2,048 次 LUI/AUIPC 检查。已生成位流，未上板。
