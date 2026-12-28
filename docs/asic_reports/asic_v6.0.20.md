# ASIC V6.0.20 整机写入通路和加载器优化

2026-12-28。基于 [V6.0.19](asic_v6.0.19.md)（`f790dc4d`）。默认版保留 RV32I + Zmmul、32 位共享加减法器、13 位 PC、32 位计时器、8 KiB 指令 RAM、4 KiB 数据 RAM、USER1 加载和 USER2 状态功能。IRQ 和越界检查保持关闭。

## FPGA 布线结果

| 层级 | 版本 | LUT | FF | ALU | BSRAM | DSP | CLS | 全局 Fmax (MHz) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| CPU | V6.0.18 | 271 | 66 | 32 | 2 | 0 | — | — |
| CPU | V6.0.19 | 249 | 66 | 32 | 2 | 0 | — | — |
| **CPU** | **V6.0.20** | **254** | **66** | 32 | 2 | 0 | — | — |
| 整机 | V6.0.18 | 528 | 195 | 67 | 8 | 0 | 412 | 27.047 |
| 整机 | V6.0.19 | 506 | 195 | 67 | 8 | 0 | 413 | 28.227 |
| **整机** | **V6.0.20** | **485** | **193** | 67 | 8 | 0 | **408** | **27.089** |

Gowin Education 1.9.11.03，GW1NSR-LV4CQN48PC6/I5，布局 2、布线 1。CPU 取综合 `system_cpu`，并核对布线后网表。整机取 PnR，已含 CPU。相比 V6.0.19 少 21 LUT（4.15%）、2 FF 和 5 CLS（1.21%）。整机专用 MUX2_LUT5 从 172 增至 196，MUX2_LUT6/7/8 保持 52/13/2。

约束文件及构建 Tcl 与上一版相同。全部时钟建立和保持检查通过。27 MHz 最小建立余量从 1.611 降到 0.122 ns，保持余量从 0.561 降到 0.558 ns。最紧建立路径从 `murax/system_spRam/gowinSp16_1/DO[15]` 到 `murax/system_cpu/FazyFetch_pending_s1/CE`。Fmax 下降 1.138 MHz（4.03%）。本次优先降低整机实际占用，余量较小，后续改动需重新布线。

## 资源变化来源

| 综合层级 | V6.0.19 LUT | V6.0.20 LUT | 变化 |
|---|---:|---:|---:|
| CPU | 249 | 254 | +5 |
| Murax 连接逻辑 | 130 | 111 | -19 |
| 加载器扫描及控制 | 69 | 68 | -1 |
| 加载器 RAM 控制器 | 38 | 36 | -2 |
| 板级顶层 | 7 | 3 | -4 |
| 指令 RAM 接口、APB 桥、GPIO、计时器 | 13 | 13 | 0 |
| 合计 | 506 | 485 | -21 |

### CPU 的 5 个 LUT

对比生成文件 `MuraxJtag.v` 中的 `module VexRiscv`，仅增加以下两行。

```verilog
output wire [31:0] storeSource,
assign storeSource = execute_RS2;
```

按 LF 读取，从 `module VexRiscv (` 到 `endmodule`，删除上述两行后两版均为 262,072 字节，SHA-256 均为 `428a9a557d1d320b015051106839f3ba5a83af5ebb7af49575b48689288508ed`。布线后第二个 SDPB 的 DO 直接驱动 `system_cpu_storeSource[31:1]` 和与 APB 共用的最低位。没有增加运算器或寄存器。

但整机综合会随扇出和逻辑边界重新映射。CPU 的 LUT4/3/2/1/INV 从 204/29/14/1/1 变成 207/27/18/1/1，控制逻辑的组合方式有所变化。网表内确实多计 5 LUT，无法认定为同一批单元简单改名。因此仍按 254 LUT 报告。CPU 外围由 257 降至 231 LUT。

### 数据 RAM 写入

[SoC](../../src/fazy/scala/FazySoC.scala)原先先在 CPU 数据总线上扩展 SB、SH，再逐位选择 CPU 或加载器。新通路先在加载器数据和原始 RS2 之间选 32 位整字，随后用 8 个专用选择器复制低字节、16 个复制低半字。只有 CPU 窄写入才复制，加载器和 SW 保留四个独立字节。原字节掩码、MMIO 数据和 CPU 总线接口的写数据语义保持不变。

布线网表原 `system_ramBus_cmd_payload_data_*` 有 56 个 LUT，新 `system_baseStore_*` 有 32 个 LUT，另用 24 个专用选择器。局部差额已计入上表，不能重复相加。

### 加载器

- [板级顶层](../../src/board/tangnano4k/rtl/top.v)删除 `loader_ack_q`。RAM 控制器只会在 `wb_cycle_pending` 有效时采纳 ACK，仍在请求后的时钟沿完成事务。
- [同步扫描控制器](../../src/board/tangnano4k/rtl/jtag_user1_word_loader_sync_ip.v)成对译码读写和暂停恢复命令。忙时在 Capture 拒收整帧并保持溢出状态。该实例在 [RAM 控制器](../../src/board/tangnano4k/rtl/jtag_user1_word_loader_ram.v) 中启用 `SERIAL_TOKENS`，省去重复检测和 `o_overflow_set` 寄存器。独立 RAM 控制器默认保留重叠请求检测。
- 对默认配置的加载器做了 Yosys SAT 时序归纳。在挂起期间，扫描相位只能为 IDLE 或 DROP，不能同时出现 `token_valid`。处于挂起且保持 CPU 时，上一拍已发出保持状态下的请求。三项断言通过。临时检查文件及日志在 `build/asic_v6020_soc/loader_invariant.{v,ys,log}`。该验证只覆盖上述控制条件。

## 候选取舍

| 方案 | CPU LUT | 整机 LUT | 整机 FF | CLS | Fmax (MHz) |
|---|---:|---:|---:|---:|---:|
| 在原有通路末级换选择器（st8_24） | 269 | 491 | 195 | 421 | 27.082 |
| 复用扫描输入组合逻辑（jma） | 254 | 476 | 194 | 419 | 27.022 |
| 强制第二字节用 LUT4（ex2） | 252 | 482 | 193 | 410 | 26.943 |
| 先选整字再复制（正式版） | 254 | 485 | 193 | 408 | 27.089 |

候选使用生成的 Verilog 筛选，目录前缀 `build/asic_v6020_`。476 LUT 方案比正式版多用 11 CLS，482 LUT 方案未满足 27 MHz。正式版从 Scala 和板级 RTL 重新生成并完成回归。

## 跑分

两版的 Gowin Tcl、时序约束、两份 ILP32 固件及 Verilator 5.055 的 `bench/o3_results.json` 逐字节相同。CoreMark 采用 Zmmul，Clang 23.1.5 `-O3 -flto`，仅一次迭代，未达到正式计分时长。Dhrystone 使用 GCC 15.2.0 `-O3 -fno-inline`。总分按仿真周期和给定频率折算，未在板上测量。

| 指标 | V6.0.19 | V6.0.20 |
|---|---:|---:|
| CoreMark 周期 / 退休指令 / 乘法 | 972,637 / 250,881 / 9,468 | 972,637 / 250,881 / 9,468 |
| CoreMark/MHz | 1.028133 | 1.028133 |
| CoreMark @27 MHz / 各自 Fmax | 27.76 / 29.02 | 27.76 / 27.85 |
| Dhrystone 100 周期 / 退休指令 | 81,629 / 36,213 | 81,629 / 36,213 |
| DMIPS/MHz | 0.697242 | 0.697242 |
| DMIPS @27 MHz / 各自 Fmax | 18.83 / 19.68 | 18.83 / 18.89 |

## ASIC 等效门数

FPGA 回归通过后，用 Yosys 0.71+50 和 ABC 映射同一组默认 RTL。按 [Nangate45](../asic_nangate45.md) 的 NAND2_X1 和 [SAED32 RVT SS](../asic_saed32.md) 的 NAND2X0_RVT 分别折算。RF 单列时不计 32 × 32 寄存器堆及同步读端口，展开时用标准单元实现。整机包括一份 CPU，均排除 6 个 SP、PLLVR 和 GW_JTAG 硬宏。

| 单元库 | RF | 层级 | 组合 GE 旧 → 新 | 时序 GE 旧 → 新 | 总 GE 旧 → 新 | 变化 GE |
|---|---|---|---:|---:|---:|---:|
| Nangate45 | 单列 | CPU | 1,561.00 → 1,510.67 | 391.00 → 391.00 | 1,952.00 → 1,901.67 | -50.33 |
| Nangate45 | 单列 | 整机 | 2,400.67 → 2,396.67 | 1,116.67 → 1,105.33 | 3,517.33 → 3,502.00 | -15.33 |
| Nangate45 | 展开 | CPU | 9,030.67 → 8,990.33 | 6,556.33 → 6,556.33 | 15,587.00 → 15,546.67 | -40.33 |
| Nangate45 | 展开 | 整机 | 9,885.33 → 9,883.00 | 7,282.00 → 7,270.67 | 17,167.33 → 17,153.67 | -13.67 |
| SAED32 | 单列 | CPU | 1,569.83 → 1,522.83 | 291.67 → 291.67 | 1,861.50 → 1,814.50 | -47.00 |
| SAED32 | 单列 | 整机 | 2,448.00 → 2,456.17 | 844.00 → 835.33 | 3,292.00 → 3,291.50 | -0.50 |
| SAED32 | 展开 | CPU | 7,352.33 → 7,320.00 | 5,006.33 → 5,006.33 | 12,358.67 → 12,326.33 | -32.33 |
| SAED32 | 展开 | 整机 | 8,232.00 → 8,232.17 | 5,558.67 → 5,550.00 | 13,790.67 → 13,782.17 | -8.50 |

已用原始 Liberty 和单元数量独立复算，差值按未舍入数据计算。CPU 输出直接引出 RS2 后，原数据总线部分高位不再被外部消费，综合可裁剪相应逻辑。CPU GE 的变化受映射边界影响。整机时序 GE 随两个 FF 删除而下降。SAED32 的整机组合 GE 略升，RF 单列时整机总量仅减少 0.50 GE。未做 ASIC 布局布线或时序分析。

## 验证及复现

```powershell
./script/asic/build.ps1 -SkipArea
Copy-Item build/asic_v6019_soc/firmware_o3 build/asic_v6020_soc/ -Recurse
$env:MAKEFLAGS='VM_PARALLEL_BUILDS=0'
python -B script/asic/benchmark.py build/asic_v6020_soc --coremark-o3
./script/asic/test_shift.ps1
python -B script/asic/ff_inventory.py build/asic_v6020_soc/impl/pnr/MuraxV4.vo
python -B script/asic/nangate45.py build/asic_v6020_soc
python -B script/asic/nangate45.py build/asic_v6020_soc --tech saed32
```

- 复用上一版固件。若没有旧构建，可改用 `./script/asic/firmware.ps1 -CoreMarkO3` 生成。
- [加载器与存储](../../tests/fazy/loader_bus_tb.v)通过 587 次传输，覆盖全字节掩码、窄写入、交替 RAM 访问和延迟读取。另通过 418 次标签、334 次总线检查。
- [JTAG](../../tests/jtag/murax_jtag_status8_tb.v)验证忙时丢帧、应答在丢帧过程中到达、状态读回、地址边界及最高有效字。补测旧延迟 ACK、CPU 装载执行再暂停读回、独立 RAM 控制器四组边界配置，均通过。
- CPU 通过 198 次移位时长、916 次乘法、10,240 次分支、4,096 次立即数、PC 和交替流水线检查。布线后功能仿真通过 902 次反馈、6 次跳转、[35 次访存相关写回](../../tests/asic/routed_load_tb.v)及 2,048 次 LUI/AUIPC 写回。新增的 6 次检查分别在四个 SB 和两个 SH 后用 LW 回读完整字。
- 正式版 `build/asic_v6020_soc/MuraxJtag.v` 的 SHA-256 为 `74df420de12dbd2dd19879286a94c22516415adcc5ff21ddbf08a0871ef2a60e`。已生成位流，未上板。
