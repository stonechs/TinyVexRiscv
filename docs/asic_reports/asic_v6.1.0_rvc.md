# AsicNano V6.1.0 可选压缩指令实验

> 本文记录 `1b41ee80` 的第一、二阶段测量和复现路径。后续版本见 [V6.1.1 方案 D](asic_v6.1.1_rvc_d.md) 和 [V6.1.2 方案 E](asic_v6.1.2_rvc_e.md)。

2026-12-30，实验分支 `exp/asic610-rvc`。以 [V6.0.41](asic_v6.0.41.md) 的 `ffa5bd8a` 为基线，完成第一、第二阶段。使用 8 KiB IRAM、4 KiB 数据 RAM、PC13、六位状态和独立的低半字地址递增器。默认关闭压缩和中断。未合入正式版本。

**结论**　CoreMark 和 Dhrystone 分别节省 2,270 和 776 字节指令空间。两个程序的运行周期、退休指令数及乘法次数均保持不变。代价为 CPU 增加 204 LUT 和 1 FF。RVC 版通过 16 MHz 静态时序，25 MHz 还有 57 个建立违例。板级 PLL 仍为 27 MHz，本轮没有下载到板卡。

## 取指和执行

- [指令 RAM](../../src/fazy/scala/FazyInstructionRam.scala) 使用原有 4 个 8 位 SP。RAM2/3 读 `PC[12:2]`，RAM0/1 读 `PC[12:2]+PC[1]`，按 11 位回绕。加载器读写仍统一使用对齐地址。CPU 取指与寄存器堆写回均在下降沿。
- [取指器](../../src/fazy/scala/FazyFetch.scala) 使用同期锁存的 PC 位 1 排列两个半字。首半字低两位不等于 3 时调用上游 `RvcDecompressor`，保留原始长度。关闭通用取指缓冲，直接由 RAM DO 在多拍 EX 期间保持指令。复位时基址为 −4，首次非 MEM 取指固定加 4，不依赖 RAM 初值。
- [共享 ALU](../../src/fazy/scala/FazyDatapath.scala) 恢复 PC 位 1，顺序地址和链接地址均按编码长度加 2 或 4。JALR 先完成全宽加法，再清除位 0。IRQ 保存半字 PC，MRET 从保存位置重新取指。C.EBREAK 展开到原 EBREAK。原版调试和异常能力保持不变，未增加非法指令陷阱。
- 本轮保留独立递增器和完整组合解压器，尚未做高位 ALU、移位选择器或译码融合优化。

## FPGA 实测

Gowin Education 1.9.11.03，GW1NSR-4C。各单元格按 CPU / 整机排列。CPU 统计布线 VO 的 `murax/system_cpu/` 层级，CLS 按布局数据库估算并包含与外围共用的位置。整机取 PNR 报告，MUX 统计 VO。IRAM 在 CPU 层级外。

| 指标 | V6.0.41 复建，默认紧凑布局 | 关闭 RVC，原始约束 | 开启 RVC，原始约束 | 开启 RVC，16 MHz 分阶段约束 | RVC + IRQ，原始约束 |
|---|---:|---:|---:|---:|---:|
| LUT | 303 / 516 | 303 / 516 | 507 / 742 | 507 / 742 | 547 / 792 |
| FF | 49 / 177 | 49 / 177 | 50 / 178 | 50 / 178 | 66 / 193 |
| ALU | 32 / 67 | 32 / 67 | 32 / 67 | 32 / 67 | 32 / 67 |
| MUX | 98 / 122 | 98 / 122 | 99 / 123 | 99 / 123 | 99 / 123 |
| LUT + ALU + MUX | 433 / 705 | 433 / 705 | 638 / 932 | 638 / 932 | 678 / 982 |
| CLS | 186 / 328 | 210 / 351 | 325 / 463 | 320 / 460 | 357 / 499 |
| DSP Core | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| BSRAM | 2 / 8 | 2 / 8 | 2 / 8 | 2 / 8 | 2 / 8 |
| 整机 STA 目标 MHz | 25.62 | 27 | 27 | 16 | 27 |
| 整机报告 Fmax MHz | 26.382 | 14.280 | 10.319 | 16.509 | 10.016 |
| 建立 / 保持违例 | 0 / 0 | 160 / 0 | 198 / 0 | 0 / 0 | 207 / 0 |

按相同的板级原始约束、place 2、route 1、无固定位置对照，CPU / 整机增加 **115 / 112 CLS、204 / 226 LUT、1 / 1 FF、1 / 1 MUX**。CPU 共享位置从 34 增到 52，CPU 和整机的 CLS 增量不能直接相减来估算外围变化。16 MHz 版与默认紧凑版相比增加 134 / 132 CLS，其中包括布局差异。

独立递增器在 `system_instructionRam/lowRow*` 映射到 18 个 LUT，整机 ALU 增量为 0。不能将这 18 个实例直接当成将来能节省的 LUT 数量。仅调整此处无法消除 CPU 内部的 204 LUT 增量。

### 时序核查

原始报告把 IRAM DO 到 EX 结果的路径按半周期计时。分阶段约束核对 12 个 PC 触发器、4 个 SP、2 个寄存器堆端口及六位状态的发射和保持条件。PC[1] 与 DO 在同一边沿变化，一起参与指令形成。到寄存器读地址和发射的路径保持半周期，只有确认延后采样的执行端点使用 1.5 周期预算。RVC 未沿用原始指令位对应的 JALR 例外或 PMB 反馈假路径。RVC + IRQ 仅报告板级原始约束，尚未审计其专用 MRET 时序。

16 MHz 建立最差余量 +0.965 ns。文本报告 16.510 MHz，HTML 报告 16.509 MHz，采用较低值。25 MHz 另一轮布线为 322 / 459 CLS，报告 16.595 MHz，57 个建立违例、0 个保持违例。最差路径从 state[5] 经共享加法器和低半字地址逻辑到 RAM0 AD[12]，数据延迟 30.105 ns，余量 −10.129 ns。没有排除这条路径。未将 16.509 MHz 当作已在该频率验收的结果。

## 固件和性能

使用 [项目编译脚本](../../script/asic/firmware.ps1)，仅切换 `rv32i_zmmul` 与 `rv32ic_zmmul`。CoreMark 采用 Clang 23.1.5、-O3、LTO、1 次迭代。Dhrystone 采用 GCC 15.2.0、-O3、100 次。统计 ELF 的 `.text`，数据段定位在 0x2020，整份 BIN 含填充，长度不代表 IRAM 需求。以下均为整机 Verilator 短测。

| 指标 | 关闭 RVC | 开启 RVC | 差异 |
|---|---:|---:|---:|
| CoreMark 代码字节 | 8,012 | 5,742 | −28.33% |
| Dhrystone 代码字节 | 2,640 | 1,864 | −29.39% |
| CoreMark 周期 / 退休指令 | 700,598 / 250,881 | 700,598 / 250,881 | 0 / 0 |
| Dhrystone 周期 / 退休指令 | 73,826 / 36,213 | 73,826 / 36,213 | 0 / 0 |
| CoreMark/MHz | 1.427352 | 1.427352 | 0 |
| DMIPS/MHz | 0.770937 | 0.770937 | 0 |
| 按通过的 STA 目标折算 CoreMark / DMIPS | 36.569 / 19.751 @ 25.62 MHz | 22.838 / 12.335 @ 16 MHz | 频率不同 |
| 按报告 Fmax 折算 CoreMark / DMIPS | 37.656 / 20.339 @ 26.382 MHz | 23.564 / 12.727 @ 16.509 MHz | 仅折算 |

两个版本 CoreMark 均为 EX 449,717 拍、MEM 250,881 拍，乘法 9,468 次。Dhrystone 为 EX 37,613 拍、MEM 36,213 拍，乘法 0 次。补取等待均为 0 拍，未出现 EX 与 MEM 重叠。CoreMark 静态反汇编含 1,135 条短指令，868 条长指令中 436 条跨字。Dhrystone 含 389 条短指令和 271 条长指令，其中 113 条跨字，另有两字节填充。这些是静态计数。

## ASIC 等效门数

同一组 RTL 经 Yosys 0.71+50 和 ABC 映射。按 CPU / 整机给出整数 GE。基准分别为 NAND2_X1、NAND2X0_RVT 和 sky130_fd_sc_hd__nand2_1。沿用原版 RAM、PLL 和 GW_JTAG 硬宏排除范围。未缩减物理指令 RAM，也未计入潜在 ROM 面积收益。

| 工艺与寄存器堆口径 | 关闭 RVC | 开启 RVC | 增量 | RVC + IRQ |
|---|---:|---:|---:|---:|
| Nangate45，单列 | 1,635 / 3,236 | 2,004 / 3,678 | +369 / +442 | 2,193 / 3,870 |
| SAED32/28 RVT SS，单列 | 1,504 / 2,945 | 1,878 / 3,408 | +374 / +463 | 2,008 / 3,547 |
| SKY130 HD，单列 | 1,699 / 3,267 | 2,107 / 3,753 | +408 / +486 | 2,257 / 3,920 |
| Nangate45，展开 | 15,300 / 16,902 | 15,454 / 17,129 | +154 / +227 | 15,627 / 17,304 |
| SAED32/28 RVT SS，展开 | 11,229 / 12,676 | 11,814 / 13,344 | +585 / +668 | 12,026 / 13,564 |
| SKY130 HD，展开 | 15,563 / 17,134 | 16,114 / 17,761 | +551 / +627 | 16,240 / 17,904 |

## 指令、内存和中断回归

[逐固件结果和哈希](asic_v6.1.0_isa.csv)包含 177 项整机 RTL 仿真，175 项通过。原来的 111 个固件逐项对照 [V6.0.41](asic_v6.0.41_isa.md)，SHA-256、状态、详情和周期全部相同。两个 PC13 豁免保留原始失败，未新增豁免。没有复用旧实板结果。

| 验证 | 实际范围 | 结果 |
|---|---|---|
| riscv-tests | 原 RV32UI、四条 MUL 系列 | 45/47 |
| riscv-tests RV32UC | RV32 包装宏，将跨页指令迁至 0x0FFE、可写数据移入 DMEM | 通过，用例号到 42 |
| 本地混合固件 | 跨字 AUIPC、乘移、奇数 JALR、链接和分支 | 通过 |
| riscv-arch-test | 25 种运算，8,396 个 ACT4 向量，原编码和开启 C 重编各 48 份 | 96/96 |
| riscv-dv | PyGen 抽样 16 个种子，4,096 次运算，原编码和开启 C 重编各 16 份 | 32/32 |
| riscv-formal | 15 项原模型和 12 项压缩运算模型，两步 EX 到 MEM | [27/27](asic_v6.1.0_formal.csv) |

64 对重编固件哈希均不同，结果编号和拍数逐项相同。保留的 `ma_data` 在第 91 拍报用例 1 失败，固件须自然对齐。自修改代码 `fence_i` 在第 50,000 拍超时，数据 RAM 不可执行。项目未实现 Zifencei。形式化检查使用符号寄存器操作数和独立半字选择，固定目标寄存器非零的 7 个模型另外证明禁止写回不可达。ACT4、PyGen 和形式化均为子集，未进行官方认证或完整 RVFI 验证。

- 实际 SP 模型通过 2,048 次对齐写读、4,096 个取指偏移及 4,096 次 CE 保持。补测 0x1FFE 上的 C.JAL 回绕至 4，链接保存完整 0x2000，C.NOP 和 C.EBREAK 展开正确。
- IRQ 版在移位和 MULH 期间请求中断，分别恢复到 0x104A 和 0x104E。跨字 MRET 位于 0x2A，短脉冲和 GPIO 读回符合原版行为。
- 16 MHz 布线 VO 无 SDF 功能仿真通过原启动程序的 100 次取指和 48 次 x28 写入。混合固件经实际 SP 运行，观察到 27 次跨行取指窗口，包括从高半字开始的短指令，核对两种返回地址及乘移结果。未做实板验证。

## 复现

在新的实验工作树根目录执行。使用[本机工具链](../environment.md)和[固定测试集](../../tests/asic/isa/upstream.json)。本轮从正式工作树复制已校验的四套源文件和 `build/isa/dvdeps` 到独立目录。新环境可按 V6.0.41 的流程用 `tests/asic/isa/fetch.py` 准备源文件。下列流程不访问板卡。脚本要求目标构建目录尚未包含原布线产物。

~~~powershell
./script/asic/build.ps1 -SkipArea
./script/asic/build.ps1 -ReferenceRoute -SkipArea
./script/asic/build.ps1 -CompressedEnable -SkipArea
./script/asic/build.ps1 -CompressedEnable -InterruptEnable -SkipArea
$base = 'build/asic_v610_soc'
$ref = 'build/asic_v610_ref_soc'
$c = 'build/asic_v610_rvc_soc'
$irq = 'build/asic_v610_rvc_irq_soc'
python -B script/asic/route_state6.py $c build/rvc_phase16 --pc-rules rvc --mhz 16
python -B script/asic/state6_timing.py check build/rvc_phase16 --pc-rules rvc --mhz 16
python -B script/asic/state6_timing.py check $base --mhz 25.62
python -B tests/asic/state6_timing_test.py $base
foreach ($d in $ref,$c,$irq,'build/rvc_phase16') {
  python -B script/asic/cls_audit.py "$d/impl/pnr" "$d/cls.csv"
}
./script/asic/firmware.ps1 -CoreMarkO3 -ReferenceRoute
./script/asic/firmware.ps1 -CoreMarkO3 -CompressedEnable
$env:MAKEFLAGS = 'VM_PARALLEL_BUILDS=0'
python -B script/asic/benchmark.py $ref --coremark-o3
python -B script/asic/benchmark.py $c --coremark-o3
foreach ($d in $base,$c,$irq) {
  foreach ($lib in 'nangate45','saed32','sky130') {
    python -B script/asic/nangate45.py $d --tech $lib
  }
}
$isa = 'tests/asic/isa'
foreach ($gen in 'build_tests','vectors','dv','rvc') {
  python -B "$isa/$gen.py"
}
python -B "$isa/formal.py" $c
# directed returns 1 for the two recorded PC13 failures.
python -B "$isa/run.py" directed --rtl $c
foreach ($s in 'act','dv','rvc','c-act','c-dv') {
  python -B "$isa/run.py" $s --rtl $c
}
python -B "$isa/check_rvc.py"
./script/asic/test_rvc.ps1
# Negative timing probe, expected to return 1.
python -B script/asic/route_state6.py $c build/rvc_phase25 --pc-rules rvc --mhz 25
~~~

`check_rvc.py` 生成 `build/isa/rvc-results.csv`，形式化输出为 `build/isa/formal/results.csv`。用 xPack 的 `riscv-none-elf-size -A` 核对各 `firmware_o3/*.elf` 的 .text。跑分日志位于各构建的 `bench/o3_results.json`。正式默认版和原始约束对照使用相同的 RTL。RVC 实验的原始约束和 16 MHz 布线也使用相同的 RTL。

| 文件 | SHA-256 |
|---|---|
| 关闭 RVC 的 MuraxJtag.v | `d690266e9346898a1fb6eca819d5bf93021c0c2790f0416af3c670e579952e46` |
| RVC MuraxJtag.v | `4e8cf3b39018dfb40fa35aefcc9227a1a23e72c8d3b5cfa1d809aff69f758096` |
| RVC + IRQ MuraxJtag.v | `80b0a77815a13ecf2a929ee1d7cb4bd9cd822813e32fb851fc45e0426fba7a0f` |
| 16 MHz STA 对应的 MuraxV4.fs，PLL 仍为 27 MHz | `d12a4ded1176936c221e2b9c7c9c1fa026a1d084818c43b14768b406fb599d0c` |
| RVC coremark.bin | `566ebc4a080ad50bbcbfa07240185e76251547a6bd2adb9a617981ae1f95d957` |
| RVC dhrystone_100.bin | `fb1190e423f2a0d6b8cf38600d8ad10c2ced9b72db15af7e4a6ca2df500840e4` |
