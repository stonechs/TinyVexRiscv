# 已知问题

## 2026-12-29 Atto V7.1.6 地址与 DSP 预装复用

- `exp/atto-v716-reuse` 的 `build/pc` 将数据 RAM 地址选择结果接到指令 RAM 加载器选择端，DSP 数据地址因此进入下降沿取指路径。整机 341 CLS、21.491 MHz，建立余量 −4.747 ns。将两个地址选择器独立连接后通过，不添加时序例外。尝试串接两个 MUX2_LUT5 时还遇到 CK3001，见 `build/pc_orig_chain/screen.log`。
- `build/via` 借用乘法操作数和下半 DSP 传递预装高 7 位，指令 RAM 到 PC 的组合链过长。整机 349 CLS、24.467 MHz，建立余量 −1.917 ns。最终仅调整原有 24 位预装字段位置。
- 首轮新增的 `encoded_rf_tb` 在 S 型指令 07f08023 上失败。拼接 SAVED_WORD 时会插入 5 位，第二读地址从原字段 [11:7] 移到 [16:12]。测试台误读 [13:9]，修正后 224 组均通过，未修改硬件。

## 2026-12-29 Atto V7.1.5 写回 MUX2_LUT6 的输入限制

在实验分支 `exp/atto-v715-cls` 的 FazyDBus 中，将低字节路径的 `other` 改为 `Mux(lane(1), highByte, raw(i))`，保留末级显式 MUX2_LUT6，按默认脚本构建时 Gowin 报 CK2068，I1 必须由 MUX2_LUT5 驱动。见本地 `build/other/screen.log` 和 `build/infer_other/screen.log`。保留 base 和 other 两个显式 MUX2_LUT5，仅推断更前一级 highByte，已通过综合布线与仿真。

## 2026-12-28 Atto V7.1.1 实验中指令 DO 直连 EX 未通过 27 MHz

在串行基线 `655c4191` 的下降沿取指试验中，将指令 RAM 输出直接送入 EX，最差路径由指令 RAM 经下半 DSP 到 PC，Fmax 16.869 MHz，建立余量 −11.122 ns，184 个建立违例端点。原报告在实验树 `experiments/atto-v710-iram/build/do1/impl/pnr/`。正式设计改用上半 DSP 内部寄存器暂存 EX 指令，MEM 写回仍用 RAM 输出，原 SDC 下建立和保持均通过。

## 2026-12-28 Fazy V5.0.34 关闭显式 MUX2 的 Load 半周期路径

合入 ctrl 时，在同步 RAM 输出与下降沿写 RF 之间，原 Load 符号位依赖低字节写回结果。以内部写回、IRQ=0 和 `-ExplicitMux2 0` 构建，原布局 0、布线 2 的首条路径为 gowinSp16/DO[15] 到 RF/DI[21]，建立余量 −0.014 ns，Fmax 26.979 MHz。布局和布线选项 0、1、2 的九种组合均未通过，旧报告保存在本地 build/v5034_timing_02 及其他 v5034_timing_* 目录。

仅在共享加法器且关闭显式 MUX2 时，从 RAM 四个字节并行选择符号位。原布局下余量变为 0.006 ns，布局 2、布线 2 下为 1.102 ns，保持余量 0.558 ns，Fmax 27.828 MHz。最终采用布局 2、布线 2，时钟和约束未放宽。其他三套配置重新生成的 RTL 与改动前相同。复现命令见 [V5.0.34](fazy_reports/fazy_v5.0.34.md)。

## 2026-12-27 V5.0.30 IRQ 仿真输入及覆盖修正

使用带中断的 RTL 运行 `test_dsp.py --version 5.0.30 --interrupt-enable 1` 时，mem_redirect_tb 曾在 135000 ps 报 wrong-path store or resource conflict。该用例没有驱动新增的 areaInterrupt 端口。用同一份 RTL 仅将中断输入接低，跳转、同寄存器 JALR 和 PC 回绕全部通过。正式测试通过 FAZY_IRQ 给四个新增的非中断激励用例接入低电平，保留 IRQ 专项用例的主动激励。

乘移混合补充测试的取指停顿加边沿中断模式，原本按 3 + (11k mod 13) 间隔触发 100 次。中断进入和返回均为 100 次，移位首拍及第二拍均命中，但大幅左移写回与同步 IRQ 重合 0 次，触发覆盖断言。保持该间隔跑到 200 次仍为 0 次。保留前 100 次激励，后 100 次改为 4 + (7k mod 17) 间隔，原断言全部保留，重合 3 次并通过。电平模式重合 14 次并通过。

## 2026-12-17 V2.3 单板 RAM 回读不一致

在 GW1NSR-4C 上写入 `dist/V2.3/MuraxV2.3.fs` 后，Gowin SRAM Verify success。通过 USER1 下载 50,000 次 Dhrystone 时，首字读回 0x00013117，预期 0x00003117。加载器未恢复 CPU，USER2 STATUS=0x10。

只读复查显示 8 KiB 指令区的 byte lane 2 有 310 个字节不匹配，其余三个通道均匹配。4 KiB 数据区已加载的 128 字节及填充字节匹配。指令区偶数索引与下一字的 lane 2 值经常重复。重复读及单字读取仍可见异常。证据尚不能区分写入、RAM 地址映射和读回路径问题。

本机诊断数据位于 `build/v23_readback.bin` 和 `build/v23-readonly-pairs.log`。未重写 RAM、未再次编程 FPGA、未写 Flash。需要进一步离线检查综合映射及加载时序。后续板测写入需重新授权。

### 只读定位补充（2026-12-17）

CPU 保持暂停（STATUS=0x10），未写 RAM、未重编程 FPGA。对同一内容做 3 次完整回读，与首份镜像相比，分别有 55、50、38 个字节发生变化，全部位于指令区 byte lane 2。四份镜像合计 87 个 lane 2 字节有变化，其中 69 个至少一次等于预期值。另有 255 个 lane 2 字节在这四次中稳定但与固件不符。重复单字读取也可复现，例如偏移 0x0008 的 10 次读取中，0x00002297 出现 7 次，0x00822297 出现 3 次。

首份镜像的 313 个 lane 2 错误中，277 个等于相邻配对字的预期 lane 2 值。降低名义 TCK 至 50 kHz、增加空闲 TCK 至 1024、改变主机逐位采样打包均未消除异常。实际 TCK 未测量。数据见 build/v23-readonly-repeat-*.bin 和 build/v23_readonly_*.py。

与交付位流 SHA256 相同的原始布线报告显示 clk27M 的 Actual Fmax 为 25.734 MHz，27 MHz 下最差 setup slack 为 -1.822 ns。最差路径从 CPU decode_to_execute_INSTRUCTION_22 寄存器到 system_instructionRam/ram_symbol2_ram_symbol2_0_1_s/AD[3]。布线日志同时有 PR1014，提示 clk27M_d 使用通用时钟布线可能造成延迟或偏斜。原报告位于 experiments/v23-alu-sp4k/build/jtag_harvard_three_stage_alu_fast_addr_sel_study_targetstatic_valid_retime_ras_1_v23_no_uart/impl/pnr/murax_jtag_tr_content.html。离线重建的布线报告也给出 25.734 MHz，重建位流哈希不同。

目前定位到指令 RAM 的 lane 2 及其地址/读回链路。已确认回读不稳定和 27 MHz 时序不收敛。最差 STA 路径属于 CPU 取指路径，CPU 暂停时是否导致本次异常尚未证明。现有证据无法区分写入错误、BSRAM 映射/时钟问题和读回采样错误。进一步确认需要带可观测信号的诊断位流或授权后的定点写读实验；均未执行。
