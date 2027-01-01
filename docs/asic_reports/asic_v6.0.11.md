# ASIC V6.0.11 分段复用 PC

2026-12-27，基于 [V6.0.10](asic_v6.0.10.md) 的 `35fd1c80`，合入 PC 实验方案 B。以独立实验的 `build/split/pc2.diff` 恢复三份 Scala 源码，核对 Git 文件哈希后补充注释。实验标签 `exp/asic-v6010-pc` 保存的是方案 C，本版只从该标签引入通用 PC 遍历测试及其测试入口。

## 寄存器与地址还原

默认 8 KiB 指令 RAM 使用 PC[12:2]。原来取指与 EX 各有 11 FF。现在取指保留 11 FF，EX 单独保存 PC[12:11]，另用 1 FF 记录发射同拍是否成功预取，合计 14 FF，净省 8 FF。

[取指逻辑](../../src/fazy/scala/FazyFetch.scala)在 Decode 发射时锁存原地址高两位和 `iBus.cmd.fire`。若预取成功，EX 及跳转重试时将取指字地址的低九位减一，借位止于位 10。预取受阻时直接使用低九位。比如执行 0x07FC 时预取已到 0x0800，保存的高两位仍为 0，低九位从 0 回绕到 511，拼回 0x07FC。同样的方法覆盖 0x1FFC 到 0 的整段回绕。

[执行级](../../src/fazy/scala/FazyPipeline.scala)使用还原地址。[加法器输入](../../src/fazy/scala/FazyDatapath.scala)在普通顺序取指拍直接选取指基址的高两位，低九位复用原选择器。单条预取、固定 4 字节指令和 EX、MEM 交替的前提不变。

## 资源与时序

Tang Nano 4K，GW1NSR-LV4CQN48PC6/I5，Gowin Education 1.9.11.03。两版均关闭 IRQ 和越界检查，保留 32 位定时器，布局 2、布线 1，约束 27 MHz。CPU 取综合报告 `impl/gwsynthesis/MuraxV4_syn_rsc.xml` 的 system_cpu，整机资源和时序取 `impl/pnr/MuraxV4.rpt.txt` 和 `impl/pnr/MuraxV4_tr_content.html`。

| 指标 | V6.0.10 | V6.0.11 方案 B | 变化 |
|---|---:|---:|---:|
| CPU LUT / FF / ALU | 323 / 95 / 32 | 325 / 87 / 32 | +2 / −8 / 0 |
| CPU BSRAM / DSP | 2 / 0 | 2 / 0 | 0 / 0 |
| 整机 LUT / FF / ALU | 575 / 225 / 67 | 579 / 217 / 67 | +4 / −8 / 0 |
| 整机 BSRAM / DSP | 8 / 0 | 8 / 0 | 0 / 0 |
| 整机 CLS | 423 | 420 | −3 |
| 全局 Fmax（MHz） | 31.526 | 30.780 | −0.746 |
| 最小 setup / hold 余量（ns） | 2.659 / 0.709 | 2.274 / 0.418 | −0.385 / −0.291 |

布线网表复核 CPU 使用 87 FF，含取指地址 11、EX 高位 2 和预取标志 1。整机 setup、hold 违例端点均为零。最紧 setup 路径从数据 RAM DO[15] 到寄存器堆 DI[29]，跨上升沿至下降沿。正式版与实验 B 的布线网表和位流分别仅有生成时间注释不同。

## 同固件整机 RTL 短测

CoreMark 使用 RV32I + Zmmul、ILP32、Clang 23.1.5、`-O3 -flto` 和一次迭代。Dhrystone 使用 GCC 15.2.0、`-O3 -fno-inline` 和 100 次。Verilator 5.055 跑分 JSON 与上版完全一致。总分按周期和频率折算，CoreMark 短测未达到正式计分的 10 秒要求。

| 指标 | V6.0.10 | V6.0.11 |
|---|---:|---:|
| CoreMark 周期 / 退休指令 / 乘法 | 948,220 / 250,881 / 9,468 | 948,220 / 250,881 / 9,468 |
| CoreMark/MHz | 1.054608 | 1.054608 |
| CoreMark @27 MHz / 各自 Fmax | 28.47 / 33.25 | 28.47 / 32.46 |
| Dhrystone 周期 / 退休指令 | 78,928 / 36,213 | 78,928 / 36,213 |
| DMIPS/MHz | 0.721103 | 0.721103 |
| DMIPS @27 MHz / 各自 Fmax | 19.47 / 22.73 | 19.47 / 22.20 |

## 构建与回归

正式输出目录为 `build/asic_v6011_soc`。首次构建可以用 [README](../../README.md) 中的固件生成命令。本次直接使用上版固件。

```powershell
./script/fpga/build.ps1
Copy-Item build/asic_v6010_soc/firmware_o3 build/asic_v6011_soc/ -Recurse
$env:MAKEFLAGS='VM_PARALLEL_BUILDS=0'
python -B script/fpga/benchmark.py build/asic_v6011_soc --coremark-o3
./script/fpga/test_shift.ps1
python -B script/fpga/ff_inventory.py build/asic_v6011_soc/impl/pnr/MuraxV4.vo
```

- [地址遍历测试](../../tests/asic/pc_sweep_tb.v)遍历所有 2,048 个指令字地址两次，覆盖预取成功和阻塞，检查 4,096 条 AUIPC 的 EX、MEM 地址和写回值。另通过 17 条取指及 12 拍跳转重试、11 条固定时序指令、96 个移位反馈步骤、916 次乘法和 10,240 次分支检查。
- 与 V6.0.10 逐拍对照 30,000 拍随机指令和总线等待，退休 4,868 条，加载 1,716 次、存储 337 次、写回 4,029 次，未发现差异。临时测试台和日志保留于本机构建目录的 `compare_tb.v`、`ref.v` 和 `compare.log`。
- 无 SDF 的布线网表功能仿真通过 902 次反馈检查、JALR 同寄存器读写及加载测试的 29 次有效写回。未验证 IRQ 配置，未上板。
- 默认位流 `impl/pnr/MuraxV4.fs` 的 SHA-256 为 `eee88a10c9de2ace1182997b3e7e85bf3d1f7472e2c7f41572cdea7ecedd3bff`。
