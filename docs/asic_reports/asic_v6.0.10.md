# ASIC V6.0.10 正式构建

2026-12-27，`asic` 从 [V6.0.9](asic_v6.0.9.md) 的 `97900b38` 快进到 `4ee6d0df`，采用[五轮实验](asic_v609_compact.md)的最后一组。保留固定交替的 EX、MEM、逐位移位、支持提前结束的多拍乘法及共享整数加法器。MEM 复用 EX 指令，加载选择器共用符号位，顺序 PC 低两位清零并入原有逻辑。

## 资源和时序

Tang Nano 4K，GW1NSR-LV4CQN48PC6/I5，Gowin Education 1.9.11.03，默认关闭 IRQ 和越界检查，定时器 32 位。两版均使用 27 MHz 约束、布局 2、布线 1。CPU 指标取综合报告 `impl/gwsynthesis/MuraxV4_syn_rsc.xml` 中的 system_cpu。整机资源和时序分别取 `impl/pnr/MuraxV4.rpt.txt` 与 `impl/pnr/MuraxV4_tr_content.html`。

| 指标 | V6.0.9 | V6.0.10 |
|---|---:|---:|
| CPU LUT / FF / ALU | 353 / 104 / 32 | 323 / 95 / 32 |
| CPU BSRAM / DSP | 2 / 0 | 2 / 0 |
| 整机 LUT / FF / ALU | 603 / 234 / 67 | 575 / 225 / 67 |
| 整机 BSRAM / DSP | 8 / 0 | 8 / 0 |
| 整机 CLS | 435 | 423 |
| 全局 Fmax（MHz） | 30.896 | 31.526 |
| 最小 setup / hold 余量（ns） | 2.335 / 0.414 | 2.659 / 0.709 |

CPU 节省 8.50% LUT 和 8.65% FF。布线网表复核 CPU 使用 95 FF。整机 setup 和 hold 的违例端点均为零。最紧 setup 路径由数据 RAM DO[7] 到寄存器堆 DI[19]，从上升沿到下降沿。

## 同固件整机 RTL 短测

CoreMark 为 RV32I + Zmmul、ILP32、Clang 23.1.5、`-O3 -flto`、一次迭代。Dhrystone 为 GCC 15.2.0、`-O3 -fno-inline`、100 次。Verilator 5.055 计时，按各自的全局 Fmax 折算上限。板上配置仍为 27 MHz，CoreMark 短测未达到正式计分的 10 秒要求。

| 指标 | V6.0.9 | V6.0.10 |
|---|---:|---:|
| CoreMark 周期 / 退休指令 / 乘法 | 948,220 / 250,881 / 9,468 | 948,220 / 250,881 / 9,468 |
| CoreMark/MHz | 1.054608 | 1.054608 |
| CoreMark @27 MHz / 各自 Fmax | 28.47 / 32.58 | 28.47 / 33.25 |
| Dhrystone 周期 / 退休指令 | 78,928 / 36,213 | 78,928 / 36,213 |
| DMIPS/MHz | 0.721103 | 0.721103 |
| DMIPS @27 MHz / 各自 Fmax | 19.47 / 22.28 | 19.47 / 22.73 |

## 复现与验证

按 [README](../../README.md) 在正式工作树构建，输出位于 `build/asic_v6010_soc`。本次用以下步骤复用上版固件。目录中的 9 个文件与上版 SHA-256 一致，两次 `bench/o3_results.json` 内容完全一致。

```powershell
./script/asic/build.ps1
Copy-Item build/asic_v609_soc/firmware_o3 build/asic_v6010_soc/ -Recurse
$env:MAKEFLAGS='VM_PARALLEL_BUILDS=0'
python -B script/asic/benchmark.py build/asic_v6010_soc --coremark-o3
./script/asic/test_shift.ps1
python -B script/asic/ff_inventory.py build/asic_v6010_soc/impl/pnr/MuraxV4.vo
```

- RTL 通过汇编移位、96 个反馈步骤、916 次乘法、10,240 次分支、17 条取指和 11 条固定时序指令检查，覆盖总线命令和响应等待。
- 无 SDF 的布线网表功能仿真通过 902 次反馈检查、JALR 同寄存器读写和[加载测试](../../tests/asic/routed_load_tb.v)的 29 次写回检查。未验证 IRQ 配置，未上板。
- 正式版和实验版的 `MuraxJtag.v` 字节相同，`MuraxV4.vo` 与 `MuraxV4.fs` 各仅有生成时间注释不同。正式位流 `impl/pnr/MuraxV4.fs` 的 SHA-256 为 `3df9a349cb1d68f7c1ca0d68c6e8f694921a4e7b68edb2e9fe6f5093e9e3853d`。
