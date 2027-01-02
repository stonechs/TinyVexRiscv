# 已知问题

## 2027-01-02 AsicNano V6.1.9 时钟验证边界

- `./script/fpga/build.ps1 -CompressedEnable -InterruptEnable -SkipArea` 生成用于功能仿真的 RVC 中断实验版。Gowin 的 `build/asic_v619_rvc_d_irq_soc/impl/pnr/MuraxV4.tr` 按 20 MHz 报告 153 个建立违例、0 个保持违例。首条为指令 RAM DO 到流水状态寄存器 D，裕量 −20.633 ns。该配置缺少针对 MRET 的阶段约束审计，不得直接套用无中断版时序例外。历史 `-Ff50 a`、`-Ff50 ac` 是 25 MHz 中间对照，分别有 38、37 个建立违例，不能用作交付位流。三个正式配置的验收数据见[项目状态](project_status.md#clock20)。
- Windows 下用 Icarus vvp 单独运行 Gowin 1.9.11.03 的 PLLVR 模型时进程异常退出（−1073741819）。改用 Verilator `--timing` 加载原厂 `simlib/gw1n/prim_sim.v` 和布线网表中的 PLLVR 实例，仿真观察到锁定以及 50.004 ns 周期。强制驱动 sys_clk 的功能测试无法验证 PLL 频率。

## 2027-01-01 Nangate45 直连输出和时序选择

首次 RF 单列试算中，`RF_Q_33 → DR_storeSource_1` 仅有端口赋值。只改实例输入会漏掉这种连接，OpenSTA 输出 0 ns 保持裕量。现已同时替换直接赋值的右值，测试禁止 RAM 原始数据绕开 `SRAM_DOUT`。共享地址信号连接多个外部端口时逐个计入负载。初次 Tcl 运行也曾因缺少 `global top` 访问失败。已修复并在输出中检查错误、进程状态、同步路径组和裕量异号，舍弃早期试算。

整机正常模式下仍有 9 个异步复位移除违例，最差 −0.12634 ns，5 个端点没有完整约束。时序结果仅供同步建立比较。

## 2027-01-01 V6.1.7 扩展译码初版 C 的额外写回（实验已修复）

扩大优化边界至 RF 写使能后，仅在 MEM 检查写回会漏掉 EX 中的错误写入。`routed_iram_tb.v` 在 845 ns 报告 `bad x28 00000018 at 0`。使用加强后的检查运行 `python -B script/fpga/phase617_check.py C_rejected`，旧候选在 phase=4、rsp=1 出现反例。最终版按正负沿检查包括禁写时段在内的使能，恢复原写使能逻辑，SAT、IRAM、RVC、跑分回归通过。C、D、E 仍有独立的 RF 延迟违例，见[实验报告](asic_reports/asic_v6.1.7_phase.md)。

## 2026-12-31 V6.1.4 开源 FPGA 时序

PC13 无中断版运行 `./script/fpga/build.ps1 -OssCad -OssRoute`，以及追加 `-CompressedEnable` 的配置，均未通过 27 MHz。nextpnr 报告系统时钟仅部分走专用资源，两组各列出 10 条保持违例。保留完整检查和非零退出状态。不要用诊断位流上板。仅输出 Yosys FPGA 网表可省略 `-OssRoute`。见[实测与日志位置](asic_reports/asic_v6.1.4.md)。

V6.1.4 已在顶层分开异步外部复位和同步 PLL 失锁判断，解决下文 2026-12-28 的 Yosys 复位识别问题。旧版临时转换仍可用于历史输入。

## 2026-12-31 V6.1.2 自动提取译码 A、B

- Gowin EX0345。Yosys 生成的 `.ALU_MODE(32'd2)` 在 Gowin Education 1.9.11.03 无法综合。auto_decode.py 在 CPU 等价检查前将 32 位十进制 ALU_MODE 还原成无宽度整数。原版与中间 RTL 分别执行 `python -B tests/asic/auto_decode_syn.py build/final` 已通过。中间版 EX1998 的 8 个无驱动别名在 split.json 无输入负载和输出引用，EX3826 的 parallel_case 经 assertpmux 和 SAT 验证互斥。
- 初版分割后，仿真台读取的 execute_INSTRUCTION 丢失。保留其观测别名，6 个内部位经独立 trace 端口提供，未改变 72 路功能边界。原样 rvc_wrap_tb 及 benchmark_ram_tb 已通过。
- Icarus 四态测试若使用针对 Verilator 的快速 LUT 直接索引副本，原版 rvc_wrap_tb 也可能在首条 PC 看到 X。使用 Gowin 原厂 prim_sim.v 后通过。旧 iram_trace_tb 的随机等待条件与本次固定 PMB、双半字取指环境不同，原版单独试验出现 X 且未过覆盖门槛。该项保留为未通过的辅助试验，未修改或降低其阈值。有效回归见[验证记录](asic_reports/asic_v6.1.2_auto_ab.md)。

## 2026-12-31 AsicNano V6.1.2 译码输出合并

直接将 `pins/joint_shared_resub.blif` 送入 `symbol_route.py` 时，Gowin 把 ABC 的 O39、O55、O63 直连合并，边界只余 70 路。第一次局部重写后 O49 也被合并，只余 69 路。以上结果均弃用。用 `espresso_io.py` 重构独立输出，再检查 73 路、278 个外部负载、锥外连接和下游 SAT。详见[实验报告](asic_reports/asic_v6.1.2_espresso.md)。

## 2026-12-30 AsicNano V6.0.41 指令测试

默认 PC13 版保留以下两项原始失败。仅 `--profile asicnano-pc13` 对已核对的固件和失败特征应用项目豁免。[验收范围、执行轨迹和复现命令](asic_reports/asic_v6.0.41_isa.md)。

- `rv32ui-ma_data` 第 1 项从奇地址取半字时读到 `0x0101`，期望 `0x0201`。RAM 返回正确，FazyDBus 写回时重复选取 raw[15:8]。非对齐写入和跨字访问也可能静默出错。固件必须保证半字和字自然对齐。
- `rv32ui-fence_i` 试图执行数据 RAM 中的指令，取指地址截断后在指令 RAM 内循环。该配置未声明 Zifencei，数据 RAM 不可执行。普通 `fence` 通过。

## 2026-12-28 ASIC V6.0.15 的两项 Gowin 映射限制

在默认 GW1NSR-LV4CQN48PC6/I5、Gowin Education 1.9.11.03 上，用 `DP` 替换指令和数据 `SP`、让 CPU 和加载器各用一个端口，综合在首个数据存储器报 RP0011（器件无 DP 资源）。将两个直接来自寄存器堆的字节位接到 `MUX2_LUT5` 做存储复制则报 CK3001，至少一个数据输入需要由 LUT 驱动。日志分别在本机构建目录 `asic_v6015_dp` 和 `asic_v6015_lanes`。正式版保留单口 RAM 和原写入通路，五个专用选择器用于立即数和计数反馈。

## 2026-12-28 SAED32 RVT SS 的 compact CCS 表

Windows OSS CAD Suite 20261118 的 `yosys-abc.exe -c "read_lib saed32rvt_ss0p75v125c.lib"` 在读取原库时栈溢出，返回 `0xC00000FD`。只移除 `base_curves` 后，ABC 仍会报告 `Table cannot be found`。本次使用的库含 compact CCS 数据。

面积脚本仅在 ABC 使用的临时副本里去掉一组 `base_curves` 和 2,539 组 `timing`，并核对副本 SHA-256。保留单元功能、面积、引脚与禁用标记。两版 ABC 都读取 106 个可用单元，`dfflibmap`、`stat -liberty` 和独立面积复算均使用原库。该方法只适合面积评估，不能从中获取 SS 时序或 Fmax。

## 2026-12-28 ASIC 整机顶层的 Yosys 复位识别

对原始 `rtl/top.v` 执行 Yosys 0.71+50 的 `proc`，`reset_sync` 的 `if (!reset_n || !pll_lock)` 会触发 `Multiple edge sensitive events found for this signal!`。面积脚本只在临时副本中将条件拆为先判 `!reset_n`、再判 `!pll_lock`，两条分支均清零。敏感列表不变，只有 `reset_n` 下降沿异步触发，PLL 失锁仍在时钟沿采样。两版均通过 `check -assert`。

## 2026-12-27 ASIC V6.0.14 首次取指低位未定

早期版本省略直接目标的最低两位选择器后，复位后的第一条取指在 Icarus 四态仿真中出现 `0000000X`。本机 `build/asic_v6014_low_x` 中的 `shared_pc_tb`、`pc_sweep_tb` 和 `fixed_phase_tb` 可复现。修正后由 PC 计算时隙控制 A 端使能，顺序取指和直接目标的两个操作数低两位都明确为零。JALR 仍对未对齐的 rs1 与立即数做完整加法后再对齐。

新预取时序下，AUIPC 在 MEM 发出后继请求。原 PC 遍历测试在最后一次写回时就检查阻塞总数，早于最后一次请求被阻塞的时刻。现等待最后一个回绕地址真正被接受，再核对 4,096 次写回和 2,048 次阻塞。

## 2026-12-27 ASIC V6.0.13 跳转写回混入立即数

首次生成 RTL 报 `Missing inserts : HIGH_IMM`。新字段由 EX 本地产生，在 EX 用 `execute.insert` 驱动，无需替换上一级的默认输入。

随后一版将两段立即数合并暂存于写回位 24 至 15，跳转时只清除了位 24 至 20。以 `tests/asic/routed_pc_tb.v` 运行本机 `build/asic_v6013_incomplete_mask` 的布线网表，在 PC=4 的 `jalr x5,1(x5)` 看到 `bad link x5=00028008`。期望值 8 多出了寄存器号 5 左移 15 位。跳转目标延后一拍计算，暂存偏移要跨过 MEM 写回，凡是保留到该拍的字段都必须从链接值中排除。

正式实现仍让位 19 至 15 在 EX 结束时由计算结果正常覆盖，位 31 至 27 保持偏移，利用已有加载扩展逻辑在写回链接值时清零这 5 位。回归同时检查负偏移和 PC=0x1FFC 的链接进位。

## 2026-12-27 ASIC V6.0.12 立即数字段与加法结果的专用选择器

在 Gowin Education 1.9.11.03 默认配置中，将写回位 15 至 19 分成两路 MUX2_LUT5，再用 MUX2_LUT6 选择。第一路直接连接加法器 SUM 与指令 RAM 的 Decode 输出，第二路连接逻辑运算结果与 Decode 输出。运行 `./script/fpga/build.ps1` 时，第一路的 `wideMux_47` 在位 15 报 CK3001，两个数据输入中至少一个需要由 LUT 驱动。失败构建和补丁保留在本机 `build/asic_v6012_mux_fail`。改回原有的加法与逻辑结果选择，在反馈寄存器输入端用普通选择逻辑装入 5 位立即数。

## 2026-12-27 ASIC V6.0.8 的专用选择器接线

在移位反馈的 `MUX2_LUT5` 后接 `MUX2_LUT6`，将 PC 寄存器直接连到其 I1，Gowin Education 1.9.11.03 综合报 CK2068。该输入要求由 `MUX2_LUT5` 驱动。最终实现把取指增量选择移到现有右移反馈输入，保留原来的 `MUX2_LUT5`，综合和布线通过。

## 2026-12-27 ASIC V6.0.7 仿真模型编译空间不足

本机 D 盘剩余空间不足以生成 Verilator 模型的两份预编译头。若 `bench/compile.log` 出现 `cannot write PCH file: No space left on device`，可以仅在当前 PowerShell 进程中让 Make 合并模型源文件编译。本次按以下方式通过，RISC-V 固件和 RTL 不变。

```powershell
$oldFlags = $env:MAKEFLAGS
try {
  $env:MAKEFLAGS = 'VM_PARALLEL_BUILDS=0'
  python -B script/fpga/benchmark.py build/asic_v607_soc --coremark-o3
} finally {
  $env:MAKEFLAGS = $oldFlags
}
```

独立调用 Icarus 时，应从包含 `MuraxJtag.v` 和寄存器堆初始化文件的构建目录运行 vvp。在仓库根目录运行会导致初始化文件相对路径失效。正式测试脚本已切换工作目录。

## 2026-12-27 ASIC V6.0.6 开发版高半乘法误选比较结果（已修复）

将右移移到反馈端后，原来的右移写回覆盖逻辑被移除。MULHSU 和 MULHU 与 SLT 和 SLTU 共用 funct3，首版仍按比较指令选择输出。在 serial_mul_tb 的第一组零操作数上，第 5 次写回 x3 得到 1，预期为 0。失败产物保存在本机 `build/asic_v606_slt_failed`。

FazyAlu 在寄存器运算的 bit 25 为 1 时排除 SLT/SLTU，立即数指令保留 bit 25。运行 `./script/fpga/test_shift.ps1`，回归覆盖四类乘法、SLTI/SLTIU 的立即数位、符号位复用及物理写回端口。

## 2026-12-27 ASIC V6.0.5 开发版 SRAI 错加 0x400（已修复）

移位复用整数加法器后，第一版仅屏蔽了寄存器输入和立即数低 5 位，SRAI 编码的 bit 30 仍进入加法器 B 端的 bit 10。对 `0x89abcdef` 执行 `srai x3,x1,0` 得到 `0x89abd1ef`。CoreMark 的 RAM 状态检查也失败。

修复后移位指令禁用整条 I/S 立即数通路，移位量直接取指令位 24 至 20 或 rs2 低 5 位。运行 `./script/fpga/test_shift.ps1` 的 `serial_mul_tb` 可回归六种移位编码和全部 32 个移位量。旧的失败版输出保留在本机 `build/asic_v605_soc_srai_failed`。

## 2026-12-17 V2.3 单板 RAM 回读不一致

在 GW1NSR-4C 上写入 `dist/V2.3/MuraxV2.3.fs` 后，Gowin SRAM Verify success。通过 USER1 下载 50,000 次 Dhrystone 时，首字读回 0x00013117，预期 0x00003117。加载器未恢复 CPU，USER2 STATUS=0x10。

只读复查显示 8 KiB 指令区的 byte lane 2 有 310 个字节不匹配，其余三个通道均匹配。4 KiB 数据区已加载的 128 字节及填充字节匹配。指令区偶数索引与下一字的 lane 2 值经常重复。重复读及单字读取仍可见异常。证据尚不能区分写入、RAM 地址映射和读回路径问题。

本机诊断数据位于 `build/v23_readback.bin` 和 `build/v23-readonly-pairs.log`。未重写 RAM、未再次编程 FPGA、未写 Flash。需要进一步离线检查综合映射及加载时序。后续板测写入需重新授权。

### 只读定位补充（2026-12-17）

CPU 保持暂停（STATUS=0x10），未写 RAM、未重编程 FPGA。对同一内容做 3 次完整回读，与首份镜像相比，分别有 55、50、38 个字节发生变化，全部位于指令区 byte lane 2。四份镜像合计 87 个 lane 2 字节有变化，其中 69 个至少一次等于预期值。另有 255 个 lane 2 字节在这四次中稳定但与固件不符。重复单字读取也可复现，例如偏移 0x0008 的 10 次读取中，0x00002297 出现 7 次，0x00822297 出现 3 次。

首份镜像的 313 个 lane 2 错误中，277 个等于相邻配对字的预期 lane 2 值。降低名义 TCK 至 50 kHz、增加空闲 TCK 至 1024、改变主机逐位采样打包均未消除异常。实际 TCK 未测量。数据见 build/v23-readonly-repeat-*.bin 和 build/v23_readonly_*.py。

与交付位流 SHA256 相同的原始布线报告显示 clk27M 的 Actual Fmax 为 25.734 MHz，27 MHz 下最差 setup slack 为 -1.822 ns。最差路径从 CPU decode_to_execute_INSTRUCTION_22 寄存器到 system_instructionRam/ram_symbol2_ram_symbol2_0_1_s/AD[3]。布线日志同时有 PR1014，提示 clk27M_d 使用通用时钟布线可能造成延迟或偏斜。原报告位于 experiments/v23-alu-sp4k/build/jtag_harvard_three_stage_alu_fast_addr_sel_study_targetstatic_valid_retime_ras_1_v23_no_uart/impl/pnr/murax_jtag_tr_content.html。离线重建的布线报告也给出 25.734 MHz，重建位流哈希不同。

目前定位到指令 RAM 的 lane 2 及其地址/读回链路。已确认回读不稳定和 27 MHz 时序不收敛。最差 STA 路径属于 CPU 取指路径，CPU 暂停时是否导致本次异常尚未证明。现有证据无法区分写入错误、BSRAM 映射/时钟问题和读回采样错误。进一步确认需要带可观测信号的诊断位流或授权后的定点写读实验；均未执行。
