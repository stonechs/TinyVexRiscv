# ASIC V6.0.15 低立即数和乘移计数器复用

2026-12-28。正式 `asic` 分支从 `68b2e13a` 开始，上一版 RTL 为 [V6.0.14](asic_v6.0.14.md)（`2637b3a6`）。先在 Tang Nano 4K 默认配置上完成 FPGA 选择和回归，再对正式版 RTL 运行 Yosys。没有改动指令集、存储容量、约束、IRQ 开关或乘法提前结束条件。

## FPGA 结果

Gowin Education 1.9.11.03，GW1NSR-LV4CQN48PC6/I5，布局 2、布线 1。CPU 取综合报告 `system_cpu` 并核对布线网表，整机取布线报告。所有成功构建的 CPU 均为 72 FF、32 ALU、2 BSRAM、0 DSP，整机均为 202 FF、67 ALU、8 BSRAM、0 DSP。

| 构建 | CPU LUT | 整机 LUT | CLS | 全局 Fmax (MHz) |
|---|---:|---:|---:|---:|
| V6.0.14 | 308 | 566 | 404 | 31.409 |
| 写数据与加载器用专用选择器 | 336 | 542 | 410 | 31.679 |
| 发射时选好立即数 | 303 | 558 | 401 | 29.849 |
| 同时预装乘法计数起始值 | 316 | 573 | 415 | 32.177 |
| **V6.0.15 复用偏移位 11，保留原乘法启动** | **299** | **554** | **399** | **30.294** |

CPU 减少 9 LUT（2.92%），整机减少 12 LUT（2.12%）和 5 CLS（1.24%）。整机 Fmax 下降 3.55%。27 MHz 下最小 setup / hold 余量从 2.600 / 0.709 ns 变为 2.014 / 0.561 ns，违例端点均为零。最紧 setup 路径从数据 RAM 的 DO[15] 到寄存器堆的 DI[18]，跨上升沿到下降沿。

### 省在哪里

- 原来在发射时保存指令位 24:20，EX 再选择这一组或 11:7。现在由 [FazyShift](../../src/fazy/scala/FazyDatapath.scala) 在发射拍选择。B、S 型取 11:7，I、J、U 型取 24:20。寄存器移位从 rs2 开始，乘法从原有首拍逻辑开始，两者都不依赖发射时的立即数值。
- 五个 `MUX2_LUT5` 在发射数据和下一计数值之间选择。发射与有效 EX 互斥，只有连续乘移步骤可以在 EX 改写计数器，外部停顿时保持。B、J 的偏移位 11 都是已选字段的位 0，[FazyFetch](../../src/fazy/scala/FazyFetch.scala) 直接读取，跳转等待期间保持。
- 布线后 CPU 的 LUT4 / LUT3 / LUT2 / INV 从 217 / 69 / 21 / 1 变为 221 / 58 / 19 / 1，专用 `MUX2_LUT5` 从 105 增至 110。CPU 外围另省 3 LUT。数值含综合器重新分解和跨层级映射的影响。
- 写数据方案整机 LUT 最少，但 CPU 层级增加 28 LUT，整机多占 6 CLS。提前装入乘法初值的版本增加了选择逻辑。两者均未采用。三组中间产物在 `build/asic_v6015_store`、`build/asic_v6015_count` 和 `build/asic_v6015_seed`，只比较综合和布线。器件与原语限制见[已知问题](../known_failures.md)。

## 整机 RTL 短测

两版共用 RV32I + Zmmul、ILP32 固件。CoreMark 使用 Clang 23.1.5 的 `-O3 -flto`，Dhrystone 使用 GCC 15.2.0 的 `-O3 -fno-inline`。Verilator 5.055 的两份 `bench/o3_results.json` 逐字节一致。CoreMark 只跑一次迭代，未达到正式计分时长。总分按整机频率折算。

| 指标 | V6.0.14 | V6.0.15 |
|---|---:|---:|
| CoreMark 周期 / 退休指令 / 乘法 | 972,637 / 250,881 / 9,468 | 972,637 / 250,881 / 9,468 |
| CoreMark/MHz | 1.028133 | 1.028133 |
| CoreMark @27 MHz / 各自 Fmax | 27.76 / 32.29 | 27.76 / 31.15 |
| Dhrystone 100 周期 / 退休指令 | 81,629 / 36,213 | 81,629 / 36,213 |
| DMIPS/MHz | 0.697242 | 0.697242 |
| DMIPS @27 MHz / 各自 Fmax | 18.83 / 21.90 | 18.83 / 21.12 |

## ASIC 等效门数

Yosys 0.71+50 和 ABC 使用相同的默认整机 RTL，保留 CPU 层级。Nangate45 用 NAND2_X1，SAED32 RVT SS 用 NAND2X0_RVT。所有面积均以 GE 表示。RF 单列时不计 32 × 32 寄存器堆和同步读端口，展开时用标准单元实现。整机包含一份 CPU，始终排除 6 个 SP、PLLVR 和 GW_JTAG 硬宏。

| 单元库 | RF | 层级 | 组合 GE 旧 → 新 | 时序 GE 旧 → 新 | 总 GE 旧 → 新 | 变化 GE |
|---|---|---|---:|---:|---:|---:|
| Nangate45 | 单列 | CPU | 1,635.67 → 1,634.00 | 425.00 → 425.00 | 2,060.67 → 2,059.00 | -1.67 |
| Nangate45 | 单列 | 整机 | 2,501.00 → 2,499.33 | 1,156.33 → 1,156.33 | 3,657.33 → 3,655.67 | -1.67 |
| Nangate45 | 展开 | CPU | 9,117.00 → 9,121.00 | 6,590.33 → 6,590.33 | 15,707.33 → 15,711.33 | +4.00 |
| Nangate45 | 展开 | 整机 | 9,982.33 → 9,986.33 | 7,321.67 → 7,321.67 | 17,304.00 → 17,308.00 | +4.00 |
| SAED32 | 单列 | CPU | 1,605.67 → 1,600.50 | 317.67 → 317.67 | 1,923.33 → 1,918.17 | -5.17 |
| SAED32 | 单列 | 整机 | 2,492.17 → 2,487.00 | 874.33 → 874.33 | 3,366.50 → 3,361.33 | -5.17 |
| SAED32 | 展开 | CPU | 7,802.33 → 7,732.00 | 5,032.33 → 5,032.33 | 12,834.67 → 12,764.33 | -70.33 |
| SAED32 | 展开 | 整机 | 8,688.83 → 8,618.50 | 5,589.00 → 5,589.00 | 14,277.83 → 14,207.50 | -70.33 |

差值按未舍入数据计算。两库的时序 GE 均保持不变。RF 展开后 ABC 重新优化整个组合网络，Nangate45 增加 4.00 GE，SAED32 减少 70.33 GE。两库均已核对输入哈希、单元计数、DFF 及总 GE。库和硬宏边界沿用 [Nangate45](../asic_nangate45.md) 与 [SAED32](../asic_saed32.md) 的方法。此次只做逻辑映射，未做 ASIC 布局布线或时序分析。

## 复现与验证

```powershell
./script/asic/build.ps1 -SkipArea
Copy-Item build/asic_v6014_soc/firmware_o3 build/asic_v6015_soc/ -Recurse
$env:MAKEFLAGS='VM_PARALLEL_BUILDS=0'
python -B script/asic/benchmark.py build/asic_v6015_soc --coremark-o3
./script/asic/test_shift.ps1
python -B script/asic/ff_inventory.py build/asic_v6015_soc/impl/pnr/MuraxV4.vo
python -B script/asic/nangate45.py build/asic_v6015_soc
python -B script/asic/nangate45.py build/asic_v6015_soc --tech saed32
```

- 布线、位流、移位、916 次乘法、10,240 次分支、PC 和 EX/MEM 交替检查均通过。新增[立即数测试](../../tests/asic/immediate_seed_tb.v)独立遍历两个五位字段，共 4,096 次 I/S/B/J 检查。
- 用两版生成的 CPU 连接相同的随机取指和数据等待信号，逐周期检查 PC、EX、退休、总线和写回。100,000 拍内退休 15,843 条，加载 5,749 次、存储 1,065 次、写回 13,244 次，无差异。临时测试台和日志在本机 `build/asic_v6015_soc/compare_tb.v`、`ref.v`、`compare.log`。
- 布线后网表功能仿真通过 902 次反馈与写回、6 次跳转相关写回、29 次加载相关写回和 2,048 次 LUI/AUIPC 写回。未上板。
