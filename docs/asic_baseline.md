# ASIC V6.0.0 基线对比

2026-12-27，基于 Fazy V5.0.29 后的源码整理提交 9cd70778。ASIC 分支移除乘法及 DSP，移位在 EX 每拍处理一位。默认配置，IRQ 关闭，27 MHz 约束，GW1NSR-LV4CQN48PC6/I5，Gowin 1.9.11.03 Education，布局布线选项 2。

## 资源与时序

| 项目 | V5.0.29 | V6.0.0 | 变化 |
|---|---:|---:|---:|
| CPU LUT | 290 | 426 | +136 |
| CPU FF | 66 | 135 | +69 |
| CPU ALU | 43 | 43 | 0 |
| CPU DSP | 1 个 MULT36X36 | 0 | -1 |
| CPU BSRAM | 2 | 2 | 0 |
| 整机 LUT | 501 | 693 | +192 |
| 整机 FF | 196 | 265 | +69 |
| 整机 ALU | 79 | 79 | 0 |
| 整机 DSP | 2 | 0 | -2 |
| 整机 BSRAM | 8 | 8 | 0 |
| 整机 CLS | 399 | 483 | +84 |
| 全局 Fmax MHz | 30.878 | 30.342 | -0.536 |

CPU 来自综合层级 system_cpu，整机 LUT/FF/ALU/CLS 来自布局布线报告。Fmax 为整机静态时序值。旧版 CPU 内的 MULT36X36 是一个原语，Gowin 整机 DSP 资源计数为 2。

## 同固件对比

使用同一套 RV32I/ILP32 固件，CoreMark 为 LLVM 23.1.5 -Os -flto，Dhrystone 为 GCC 15.2.0 -O3 -fno-inline，100 次。两套 RTL 均用 Verilator 5.055 运行，返回 PASS，APB 读回检查通过。反汇编未发现 M 扩展乘除指令。

| 指标 | V5.0.29 | V6.0.0 | 变化 |
|---|---:|---:|---:|
| CoreMark 周期 | 1,056,338 | 1,786,342 | +69.10% |
| CoreMark/MHz | 0.946667 | 0.559803 | -40.87% |
| CoreMark @27 MHz | 25.56 | 15.11 | -40.87% |
| Dhrystone 100 周期 | 47,816 | 48,216 | +0.84% |
| DMIPS/MHz | 1.190296 | 1.180421 | -0.83% |
| DMIPS @27 MHz | 32.14 | 31.87 | -0.83% |
| CoreMark @全局 Fmax | 29.23 | 16.99 | -41.89% |
| DMIPS @全局 Fmax | 36.75 | 35.82 | -2.55% |

CoreMark 退休指令均为 763,274，Dhrystone 均为 36,213。软件乘法和逐位移位均计入运行周期。短测未满足 CoreMark 正式计分的 10 秒要求。

V5.0.29 发布时使用含硬件乘法的固件，CoreMark 为 345,058 周期、2.898064/MHz、78.25 @27 MHz。该数字与上表的 RV32I 同固件对照条件不同。发布版 Dhrystone 为 47,816 周期、1.190296 DMIPS/MHz。

## 复现

在工作树根目录运行以下命令。已有布线结果时无需重新构建。

```powershell
./script/fpga/firmware.ps1
python -B script/fpga/benchmark.py build/asic_soc
```

本次同固件对照使用 `build/asic_compare_fazy` 中的 V5.0.29 RTL 和同一组固件。结果见两个目录的 `bench/results.json` 与 `bench/*.log`。未进行实板测试。

## FF 增量归属

Gowin 布线网表 `impl/pnr/MuraxV4.vo` 中的 `system_cpu` 实例逐个统计 DFF 原语。两版共有 65 个同名 FF，包括流水线指令、PC 和控制位。

| 寄存器 | V5.0.29 | V6.0.0 | 变化 |
|---|---:|---:|---:|
| EX 移位中间值 `execute_FazyShift_value` | 0 | 32 | +32 |
| EX→MEM 写回数据 `_zz_memory_REGFILE_WRITE_DATA` | 0 | 32 | +32 |
| 移位次数 `execute_FazyShift_count` | 0 | 5 | +5 |
| 移位运行标志 `execute_FazyShift_running` | 0 | 1 | +1 |
| DSP 结果选择 `lowReg` | 1 | 0 | -1 |
| 其余 FF | 65 | 65 | 0 |
| CPU FF | 66 | 135 | +69 |

V5 的乘积寄存器位于 DSP 原语内部，不计入上述 FF。V6 将普通运算、地址和移位结果统一写入 EX→MEM 的 32 位寄存器。逐位移位又使用独立的 32 位暂存器，在 EX 停顿期间保存每一步结果。两组寄存器目前独立，因此多出两组 32 位 FF。

复核命令如下。

```powershell
python -B script/fpga/ff_inventory.py build/asic_soc/impl/pnr/MuraxV4.vo
python -B script/fpga/ff_inventory.py build/v5029_socdsp0_soc/impl/pnr/MuraxV4.vo
./script/fpga/test_shift.ps1
```

移位专项仿真覆盖 128 组输入和移位量，分别检查 SLL、SRL、SRA，共 384 次结果比较。
