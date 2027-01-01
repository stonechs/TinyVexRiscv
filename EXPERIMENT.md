# Atto V7.1.18 · 可选 RV32C 展开逻辑

2027-01-01，基于 V7.1.17（a821b140）合入 [b300 面积版](docs/atto_rvc_dc/bdd3.md)。默认交付仍关闭 RV32C。启用压缩指令后，`RvcOptimize` 默认取 1。取 0 可直接使用原来的 [FazyRvc.scala](src/fazy/scala/FazyRvc.scala)。[FazyRvcB300.scala](src/fazy/scala/FazyRvcB300.scala) 独立存放化简结果，在 SpinalHDL 生成 Verilog 后替换展开字的唯一驱动，综合器消除未使用的参考逻辑。选择发生在生成期，无运行时选择器。修改参考译码或总线后需重新验证两种实现。

```powershell
./script/release_fazy/build.ps1 -Version 7.1.18
./script/release_fazy/build.ps1 -Version 7.1.18 -Compressed
./script/release_fazy/build.ps1 -Version 7.1.18 -Compressed -RvcOptimize 0
```

| 配置 | CPU LUT / MUX / ALU / 合计 | CPU FF | CPU CLS 估算 | 整机 LUT / MUX / ALU / 合计 | 整机 FF | 整机 CLS | Fmax MHz | 27 MHz 建立 / 保持 ns |
|---|---|---:|---:|---|---:|---:|---:|---|
| 默认 | 312 / 80 / 11 / 403 | 13 | 208 | 499 / 138 / 45 / 682 | 142 | 327 | 33.250 | +6.962 / +0.587 |
| RV32C 可读版（0） | 492 / 80 / 12 / 584 | 14 | 314 | 690 / 138 / 46 / 874 | 144 | 430 | 26.827 | −0.119 / +0.558 |
| RV32C b300（1） | 458 / 80 / 12 / 550 | 14 | 294 | 657 / 138 / 46 / 841 | 144 | 416 | 27.060 | +0.041 / +0.709 |

三者均用 8 BSRAM、1 DSP block。两种 RV32C 使用相同的 13 对时序约束。可读版 RTL 与 V7.1.17 一致，复现 7 条建立违例，构建脚本会返回失败。b300 与实验版 RTL、SDC 逐行一致，独立真值表 Gowin LUT 从 137 降至 120，整机少 14 CLS（3.26%）。最差建立路径终点为定时器 counter_24 的 RESET，余量仅 41 ps。

- 适用范围沿用[无关项验证](docs/atto_rvc_dc/bdd3.md)的 65,536 个半字仿真和掩码 SAT 检查。C.NOP 顺序前进 2 字节，无写回和访存。20,692 个全 X 编码可能有副作用，例如 C.EBREAK 可展开为 0x000000E7 并跳转、写回。C.LWSP 使用 size=11，当前总线按整字处理，换总线时需复核。
- 正式工作树回归通过默认版 24 项定向测试、JTAG，b300 的 3 个压缩及混合程序、45 个原生程序和 JTAG，可读版的 2 个程序。默认及 b300 各自固件的 CoreMark 1 次、Dhrystone 100 次仿真分别为 501762、72426 周期。未上板。
- 默认交付件位于 `dist/V7.1.18/release/`。内外 SHA256 校验通过，解压重建的位流除创建时间外一致，7 对时序约束检查通过。

# Atto V7.1.17 · 可选 RV32C 取指与组合展开实验

2026-12-31，实验分支 `exp/atto-v7116-rvc` 基于 `8cdf8cb6`。参考 AsicNano V6.1.4（`8e2236f1`）的半字交错和整数展开。默认关闭。RTL 功能测试通过，27 MHz 静态时序未通过，未上板。V7.1.17 合入源码，默认关闭 RV32C，交付包仅包含通过 27 MHz 检查的默认配置。

| 同机复建 | CPU LUT / MUX / ALU / 合计 | CPU FF | CPU CLS 估算 | 整机 LUT / MUX / ALU / 合计 | 整机 FF | 整机 CLS | Fmax MHz | 27 MHz 建立 / 保持 ns |
|---|---|---:|---:|---|---:|---:|---:|---:|
| 默认 | 312 / 80 / 11 / 403 | 13 | 208 | 499 / 138 / 45 / 682 | 142 | 327 | 33.250 | +6.962 / +0.587 |
| RV32C | 492 / 80 / 12 / 584 | 14 | 314 | 690 / 138 / 46 / 874 | 144 | 430 | 26.827 | −0.119 / +0.558 |

两版均为 8 BSRAM 和 2 个 MULTALU36X18 宏。CPU LUT、FF、ALU 来自综合层次，MUX 按布线网表 MUX2_LUT5/6 统计，CPU CLS 使用 Fazy 的 cls_audit.py 估算，整机 CLS 取 Gowin 布线报告。V7.1.16 历史 Fmax 为 33.320 MHz，本表使用本次复建值。

- 在 4 个 8 位 IRAM bank 上按半字交错，PC=4n+2 时高半字读 n、低半字读 n+1（模 2048）。加载器仍按字访问。下降沿随 RAM CE 同步保持 rvcHalf，避免 heldPc 先于 MEM 写回更新导致交换方向改变。CPU 增加 PC[1]，整机另增 rvcHalf。
- 组合展开后走现有译码，SHORT_INST 控制顺序 PC 和链接地址加 2 或 4。JALR 保留 bit 0 加法的进位。无解压流水级、DSP 预装或 RF 额外存储。只验证 IRQ 关闭的 RV32IC_Zmmul 整数配置。C.EBREAK 只检查展开，不提供断点或非法指令异常。
- rvcHalf 和 IRAM DO 同沿、同使能，沿用相同的六组特定多周期终点或途经点，含原有 RF 规则共 13 对。未放宽 IRAM 到寄存器堆读地址和外设控制的半拍约束。27 MHz 有 7 个 setup 违例，3 个 RF ADB、4 个 Timer RESET，hold 违例为 0。最差路径是 ram_ram_3/DO[6] 到 RF ADB[8]，数据延迟 18.575 ns，半拍 18.518 ns，计入时钟偏斜和建立时间后差 0.119 ns。
- 默认布局/布线 2/2。相同 RTL 的 2/1、2/0、0/2、0/1、1/2 分别为 26.407、25.497、24.955、24.654、26.827 MHz。提前生成 RF 地址为 445 整机 CLS、25.974 MHz，并行判断两半字原生命令为 448 整机 CLS、26.682 MHz，均未采用。

## RTL 验证与代码密度

默认版 24 项和 JTAG 通过。RVC 版通过 rv32uc-rvc（包含 0xFFE 跨 4 KiB 的 32 位 ADDI）、rvc-mixed、45 个 RV32I/Zmmul 镜像、JTAG 和 8 KiB 地址回绕测试。IRAM 独立检查了加载器 2048 写读、4096 个半字地址和 4096 次 CE 保持。原生组排除 ma_data、fence_i、除法和余数指令。测试使用 AsicNano 工作树内的 riscv-tests、编译辅助程序及混合汇编。

| 短测 | 原生 → 压缩 .text 字节 | 压缩退休 / 总退休 | 周期 | 每 MHz | 27 MHz 算术折算 | 默认 / RV32C 各自 Fmax 折算 |
|---|---|---|---:|---:|---:|---:|
| CoreMark 1 次 | 8012 → 5742（−28.33%） | 106016 / 250881 | 501762 | 1.992977 | 53.810 | 66.266 / 53.466 |
| Dhrystone 100 次，DMIPS | 2640 → 1864（−29.39%） | 22107 / 36213 | 72426 | 0.785839 | 21.218 | 26.129 / 21.082 |

两组按相同选项分别编译，原生 bin 的 SHA-256 与仓库固件一致。比较 ELF .text，bin 包含固定数据区偏移。压缩版实测 CPI 均为 2，和默认短测周期数一致。折算不代表实板跑分或 27 MHz 已收敛。

## 实验复现

在 atto 工作树根目录运行。使用本机 Java 17、Gowin Education 1.9.11.03、OSS CAD Suite 的 Icarus 和 Verilator、xPack GCC 15.2 和 LLVM。生成目录须为空。仿真需要 GOWIN_IDE、OSS_CAD_SUITE 及对应 PATH。默认 AsicNano 位置为 `../asic_worktree`，可用 `--asic` 指定。压缩版布线完成后时序审计会返回非零，仍可使用已生成的 RTL 仿真。

```powershell
./script/release_fazy/build.ps1 -Version 7.1.17
./script/release_fazy/build.ps1 -Version 7.1.17 -Compressed
$d = 'build/v7117_socdsp0_rv32c_soc'
python -B script/release_fazy/test_dsp.py --version 7.1.17
python -B tests/jtag/test_sync_ack.py build/v7117_socdsp0_soc
python -B tests/fazy/atto_rvc.py $d
python -B tests/fazy/atto_rvc.py $d --native
python -B tests/jtag/test_sync_ack.py $d
./script/release_fazy/rvc_firmware.ps1 -Native
./script/release_fazy/rvc_firmware.ps1
python -B script/release_fazy/benchmark.py $d --firmware build/rvc_firmware/rv32ic_zmmul
python -B script/release_fazy/check_serial_timing.py $d
```

# Atto V7.1.16 支持 Yosys FPGA 综合

基于 `2e697efd` 增加 `-OssCad`。默认配置的三种板级仿真均回读 123，Gowin 复建为 327 CLS、33.320 MHz。详见[综合流程和测试范围](docs/oss_fpga.md)。

# Atto V7.1.15 · 可选外部中断

2026-12-30，基于 atto-v7.1.14（632b797b），一次合入 exp/atto-v7114-irq 的回归修正 72e6183e、A 方案 edc5ea2a、C 增量 5d6d7b84 和实验记录 2568c957。默认关闭中断，交付目录为 dist/V7.1.15/release/。以下先列正式构建，再保留 V7.1.14 基线上的实验数据和诊断。未上板，未推送。

| 正式配置 | CPU LUT / MUX / ALU / 合计 | CPU FF | CPU CLS 估算 | 整机 LUT / MUX / ALU / 合计 | 整机 FF | 整机 CLS | Fmax MHz | 27 MHz 建立 / 保持 ns |
|---|---|---:|---:|---|---:|---:|---:|---|
| 默认 | 312 / 80 / 11 / 403 | 13 | 208 | 499 / 138 / 45 / 682 | 142 | 327 | 33.320 | +7.025 / +0.587 |
| 外部中断 | 354 / 80 / 11 / 445 | 27 | 243 | 543 / 138 / 45 / 726 | 156 | 361 | 32.054 | +5.840 / +0.558 |

两版共用下降沿取指、DSP 零预装及两拍执行。外部中断与 GPIO 共用同步器。中断版要求固件在 0x20 安排服务入口并以 MRET 返回。默认 boot.hex 没有中断处理程序，外部请求应在固件就绪后再置高，维持到软件确认，返回前撤销。本次未增加 pending 锁存和软件使能。

正式版两次独立构建均通过 7 对时序检查，建立与保持违例均为 0。默认版 24 项、中断版 28 项定向回归及两版 JTAG 仿真通过。默认版重跑 CoreMark 和 100 轮 Dhrystone，分别为 501762 和 72426 拍，1.992977 CoreMark/MHz 和 0.785839 DMIPS/MHz。27 MHz 折算 53.81 和 21.22，默认版 Fmax 折算 66.41 和 26.18。中断版沿用 A+C 的 IRQ 拉低短测，已逐字节核对生成 RTL、寄存器初始化、跑分程序和仿真入口，输入相同。按中断版 Fmax 折算 63.88 和 25.19。

默认交付工程及 release 的 SHA256SUMS 已验证。ZIP 的 23 个文件与工程一致，解压重建位流与交付位流、上一版默认位流均仅生成时间注释不同。中断版位流同样与 A+C 仅生成时间注释不同。

```powershell
./script/release_fazy/build.ps1 -Version 7.1.15 -Gowin (Get-Command gw_sh.exe).Source
./script/release_fazy/build.ps1 -Version 7.1.15 -InterruptEnable 1 -Gowin (Get-Command gw_sh.exe).Source
python -B script/release_fazy/test_dsp.py --version 7.1.15
python -B script/release_fazy/test_dsp.py --version 7.1.15 --interrupt-enable 1
python -B tests/jtag/test_sync_ack.py build/v7115_socdsp0_soc
python -B tests/jtag/test_sync_ack.py build/v7115_socdsp0_irq_soc
python -B script/release_fazy/benchmark.py build/v7115_socdsp0_soc
python -B script/release_fazy/package_atto.py --version 7.1.15
```

---

# Atto V7.1.14 可选中断 A、C 与组合实测

2026-12-30，实验分支 exp/atto-v7114-irq，基线 72e6183e（硬件与 632b797b 相同）。仅开启 InterruptEnable，其余参数为默认值。独立生成 C、A、A+C，不复用旧构建产物。正式分支、版本、交付件未修改，未上板。

## 实现与选择

- A 在 PC13 和 DSP 输出寄存器配置下保留下降沿取指、指令 RAM DO 直连、DSP 零预装。正常 EX 完成时更新 heldPc。接受中断和 MRET 时取消 Decode 发射，直接将原 irqTarget 写入 heldPc，同一上升沿更新 irqTarget 和 irqActive。下一下降沿取目标指令。保留 EX、MEM 有效位和原有停顿控制。
- C 将 CPU 第二级同步结果接到 GPIO 的读口。关闭中断时 GPIO 仍保留自己的同步器。C 单独减少整机 2 FF，但整机多 4 CLS。
- A 和 A+C 都比原 IRQ 少 42 个整机 CLS。A 比组合少 4 个整机 LUT、6 个 CPU LUT 和 6 个 CPU 估算位置，Fmax 高 0.867 MHz。组合少 2 个整机 FF，GPIO 与中断只采样一次。若优先兼顾 CPU 面积和时序，推荐 A。若要求统一采样，选 A+C。

## Gowin 布线

Tang Nano 4K，Gowin Education 1.9.11.03，布局与布线均为 2。CPU LUT / ALU / FF 取综合 XML，MUX 统计 VO 的 MUX2_LUT5 和 MUX2_LUT6，CPU CLS 取 cls_audit.py 的独占加共享位置估算。整机 CLS 取 PNR。8 BSRAM 和两个 MULTALU36X18 保持不变。

| 配置 | CPU LUT / MUX / ALU | 合计 | CPU FF | CPU CLS（独占+共享） | 整机 LUT / MUX / ALU | 合计 | 整机 FF | 整机 CLS | MHz | 27 MHz 建立 / 保持 ns |
|---|---|---:|---:|---|---|---:|---:|---:|---:|---|
| 默认关 | 312 / 80 / 11 | 403 | 13 | 208 (128+80) | 499 / 138 / 45 | 682 | 142 | 327 | 33.320 | +7.025 / +0.587 |
| 原 IRQ | 362 / 142 / 11 | 515 | 43 | 280 (205+75) | 555 / 200 / 45 | 800 | 174 | 403 | 29.105 | +2.679 / +0.558 |
| A | 348 / 80 / 11 | 439 | 27 | 237 (154+83) | 539 / 138 / 45 | 722 | 158 | 361 | 32.921 | +6.662 / +0.709 |
| C | 364 / 142 / 11 | 517 | 43 | 281 (210+71) | 556 / 200 / 45 | 801 | 172 | 407 | 28.790 | +2.304 / +0.558 |
| A+C | 354 / 80 / 11 | 445 | 27 | 243 (158+85) | 543 / 138 / 45 | 726 | 156 | 361 | 32.054 | +5.840 / +0.558 |

所有配置建立及保持违例均为零。A 和组合重新使用原下降沿设计的 7 对约束，检查通过。两版最差建立路径均为 RF DO[0] 至 heldPc[6]。核对两份 PNR 网表，11 位 heldPc 各自的 D 前均为 LUT3，输入为 irqTarget、PC 加法结果和已寄存的 EX 有效位。MRET 判定控制 CE，不通过 IRAM DO 到 heldPc/D 的多周期例外。C 与原 IRQ 使用上升沿指令 RAM，未加这 7 对例外。关闭 IRQ 重新生成后，RTL 仅源码行号派生的内部名称变化，位流与正式版逐行对照仅 Created Time 注释不同。

## 仿真和性能

IRQ 拉低，CoreMark 和 Dhrystone 100 轮均分别退休 250881 和 36213 条。以下均为短程 RTL 仿真，按频率换算的分数未上板确认。

| 版本 | CoreMark 拍 / 每 MHz | Dhrystone 拍 / DMIPS 每 MHz | 27 MHz 两项 | Fmax 两项 |
|---|---|---|---|---|
| A | 501762 / 1.992977 | 72426 / 0.785839 | 53.81 / 21.22 | 65.61 / 25.87 |
| C | 533375 / 1.874854 | 77527 / 0.734134 | 50.62 / 19.82 | 53.98 / 21.14 |
| A+C | 501762 / 1.992977 | 72426 / 0.785839 | 53.81 / 21.22 | 63.88 / 25.19 |

A 和 A+C 都恢复到每条指令两拍。两版各通过 28 项定向仿真，C 通过 27 项，三者均通过 JTAG。A 和组合各覆盖 2048 个对齐返回地址、32 个 MRET 相近编码、复位、100 次进出、取指和访存停顿、分支冲突、高位 EPC、GPIO 及整机返回。旧测试的 rsp 初始常量在 Icarus 中使未触发的组合 halt 信号保持 X，现改为由复位时钟沿驱动。

额外压力仿真在 v5025_irq_tb 基础上把读响应延迟三拍，保持 loadPending 到返回。单一刺激间隔未同时覆盖停顿和跳转，改用前 50 次 3+(k*11)%13 拍、后 50 次 7+(k*11)%23 拍。两版均通过 100 次进出、102 次存储，43 拍同步请求与等待数据重叠，期间未取指或接受中断。HELD 仿真仍重入 10 次。未新增 pending 或软件使能，短脉冲仍可能丢失。boot.hex 仍无 ISR，整机中断测试通过加载器安装 0x20 入口和 MRET。

## 复现

A 对应 edc5ea2a。5d6d7b84 为其上的 C 增量，检出该提交就是组合。单测 C 时使用 72e6183e 加 C 的三处 irqSample 引出及 FazySoC GPIO 改动，保留原缓冲取指。

使用独立构建目录，实验输出依次为 build/try_C、build/try_A、build/try_AC，关闭中断复核为 build/check_default。实验脚本仅替换输出路径并修正临时脚本根目录。以下为新工作树标准入口，已有旧版同名构建时请使用独立目录。

```powershell
./script/release_fazy/build.ps1 -Version 7.1.14 -InterruptEnable 1 -Gowin (Get-Command gw_sh.exe).Source
$d = "build/v7114_socdsp0_irq_soc"
python -B script/release_fazy/test_dsp.py --version 7.1.14 --interrupt-enable 1 --rtl "$d/MuraxJtag.v"
python -B tests/jtag/test_sync_ack.py $d
python -B script/release_fazy/benchmark.py $d
```

---

# Atto V7.1.14 可选外部中断诊断

2026-12-30，exp/atto-v7114-irq，基线 632b797b。仅在构建命令中传入 -InterruptEnable 1。默认开关、硬件、固件与时序约束均未改动。测试修改仅在实验分支。未上板、未推送。

## 实测

Tang Nano 4K，Gowin Education 1.9.11.03，布局 / 布线 2 / 2。基线取同一提交已有默认报告。CPU LUT、FF、ALU 取综合 XML，MUX 取布线 VO，CPU CLS 用 cls_audit.py 从位置估计，含共享。整机数据取 PNR。8 BSRAM、两个 MULTALU36X18 不变。

| 范围 | LUT | MUX | ALU | LUT+MUX+ALU | FF | CLS |
|---|---:|---:|---:|---:|---:|---:|
| CPU 默认 | 312 | 80 | 11 | 403 | 13 | 208 |
| CPU IRQ | 362 | 142 | 11 | 515 | 43 | 280 |
| 整机默认 | 499 | 138 | 45 | 682 | 142 | 327 |
| 整机 IRQ | 555 | 200 | 45 | 800 | 174 | 403 |

IRQ 的 CPU 位置为 205 独占 + 75 共享。整机 27 MHz 建立 / 保持最差余量 +2.679 / +0.558 ns，均无违例，报告 Fmax 29.105 MHz。最差建立路径从执行指令寄存器到指令 RAM AD[3]，上升沿到上升沿。默认版 33.320 MHz。IRQ 采用上升沿 IRAM，build.ps1 不附加默认下降沿设计的 7 对多周期约束，两版的时序差不能全归因于 IRQ 门控。

IRQ pin 拉低的 RTL 短测，CoreMark 501762 → 533375 拍，均退休 250881 条，1.99298 → 1.87485/MHz，下降 5.93%。Dhrystone 100 轮 72426 → 77527 拍，均退休 36213 条，0.78584 → 0.73413 DMIPS/MHz，下降 6.58%。IRQ 配置按 27 MHz 折算 50.62 CoreMark 和 19.82 DMIPS，按报告频率折算 54.57 和 21.37。没有发生实际中断，这部分是配置本身的成本。

## 原因

- GenerateFazy.scala 的 heldIram(shared && !interruptEnable) 关闭了下降沿取指和指令 DO 直连。FazyPipeline.scala 切回指令暂存与 PC 反推，ExMulShift.scala 恢复 DSP 预装。EX 仍与 MEM 串行。JAL 重定向后观察到一个 EX 空拍，未对所有额外周期分类。
- 从 VO 逐项核对，CPU 多的 30 FF 中，irqTarget[12:2] 11、irqActive 1、同步 2，共 14。余下为指令 12、exPcParity 1、fetchPc_booted 与 inc 各 1、lowReg 1，共 16。原 PC 11 和 EX/MEM 有效 2 仍在。GPIO 另有两级同步。irqPending 是组合条件，没有锁存事件。
- 外部引脚 23，高有效，CPU 在 Decode 有效且没有阻塞时接受。较老 EX 跳转优先，取消被中断的 Decode 指令，保存其 PC，入口固定 0x20。仅处理中识别完整 0x30200073 并返回。没有可编程使能、向量、嵌套或定时器中断。
- 直接运行 boot.hex，复位释放 300 拍后置高 10 拍，再观察 1000 拍。中断打断 0x1c，EX 依次执行 0x20、0x24、0x10。0x20 是 addi x7,x7,1，0x24 是向后跳转。记录 1 次进入、0 次退出，irqActive 保持为 1。需要为 ISR 预留入口并在程序就绪前保持外部中断无效。
- 改用加载器写入的 ISR。单拍请求同步后与 MULH 的 EX 重叠，在可接受时已经撤销。该电平接口要求请求保持至确认。持续置高则在 MRET 后重入，HELD 仿真实测 10 次。若需要脉冲语义，还要定义清除、再触发及同时置位的优先级。

## AsicNano V6.0.41 借鉴

对照 67643c1e 的 FazyFetch.scala、FazySoC.scala 和 tests/asic/irq_state6_tb.v。优先恢复 Atto 的 heldIram 路径，进入及返回时禁止该条指令进入 EX，单独更新 heldPc 并安排下一次有效取指。当前 heldPc 仅在 EX firing 更新，直接取消生成器条件会漏掉被取消指令的重定向。保留 EX/MEM 有效位与慢访存停顿。AsicNano 的六位状态依赖板级固定响应，不能直接替换。Atto 已经复用向量和 EPC 这 11 个 FF，没有第二组地址可删。可以共享 CPU 和 GPIO 的两级同步，预计省整机 2 FF，需验证复位释放和 GPIO 采样相位。

## 验证与复现

原套件引用已删除的 rawStall。改为给 Atto 的 irq_tb 单独启用串行监测和取指背压。固定就绪刺激完成 100 次进出但未覆盖跳转冲突，加入取指背压后覆盖 4 次。复位测试原来异步 wait 捕获组合变化，在 Decode 仍停顿时提前检查返回。改为上升沿采样后通过。移植 AsicNano 的整机测试，根据两级同步和缓冲取指调整观察点。SLLI 期间拉高后保存 0x104c，MULH 期间拉高后先执行 JAL，再保存目标 0x1040。两次均验证 GPIO 读写和 MRET 后首条 EX 地址。

修正后 26 项定向用例、JTAG 回归通过。新增整机 IRQ 用例单独编译运行通过，已接入同一脚本。2048 个返回地址、32 个相近 MRET 编码、复位重入与跳转优先级均覆盖。

```powershell
./script/release_fazy/build.ps1 -Version 7.1.14 -InterruptEnable 1 -Gowin (Get-Command gw_sh.exe).Source
python -B script/release_fazy/test_dsp.py --version 7.1.14 --interrupt-enable 1
python -B tests/jtag/test_sync_ack.py build/v7114_socdsp0_irq_soc
python -B script/release_fazy/benchmark.py build/v7114_socdsp0_irq_soc
```

---

# Atto V7.1.14 默认版 · 复用访存译码并直连移位立即数

2026-12-30，基于 atto-v7.1.13（3030ed99）合入 exp/atto-v7113-cls 的 SR 组合（415ab48e）。只测默认配置，目标是降低 CPU CLS，兼顾整机面积和时序。沿用零预装、组合取指响应、两周期执行和原有 7 对多周期约束。交付目录 dist/V7.1.14/release/。未上板、未推送。

## 选择 SR 的依据

- S 将移位量选择器的立即数输入直接接到指令 [24:20]。当 bit 5 为 0 时，原 lowImm 必然已经选中该字段。当 bit 5 为 1 时，选择器取 RS2，因而无须经过 lowImm。
- R 在 bit 5 置位且 bit 2 清零的范围内，用已有的 MEMORY_ENABLE 排除存储指令，保留 OP 和条件分支的 RS2 选择。适用范围为本核已支持的指令。未实现的主操作码不保证别名行为。对 11 个主操作码和 [24:20]、[11:7]、RS2 低 5 位做 360448 组组合枚举，两个选择结果与原逻辑相同。
- SA 的 CPU 位置少 1 个，但整机多 4 个 CLS，Fmax 低 3.224 MHz。SR 同时节省 CPU 和整机位置，频率保持在 33 MHz 以上。一次布线的变化不能视为每次综合都能复现的保证。

## 默认版布线

Tang Nano 4K，Gowin Education 1.9.11.03，布局 2、布线 2。CPU LUT、FF 和 ALU 取综合报告 system_cpu，MUX 按网表的 MUX2_LUT5/6 实例计数。CPU CLS 是通过布局数据库、网表和时序报告估算的占用位置，含与外围共享的位置。整机 CLS 以布线报告为准。

| 指标 | V7.1.13 | SR | 变化 |
|---|---:|---:|---:|
| CPU LUT / MUX / ALU | 317 / 80 / 11 | 312 / 80 / 11 | -5 / 0 / 0 |
| CPU LUT+MUX+ALU | 408 | 403 | -5 |
| CPU LUT4 子集 | 220 | 216 | -4 |
| CPU FF | 13 | 13 | 0 |
| CPU CLS 估算（独占 + 共享） | 217 (130 + 87) | 208 (128 + 80) | -9 |
| 整机 LUT / MUX / ALU | 507 / 138 / 45 | 499 / 138 / 45 | -8 / 0 / 0 |
| 整机 LUT+MUX+ALU | 690 | 682 | -8 |
| 整机 FF | 142 | 142 | 0 |
| 整机 CLS | 332 | 327 | -5 |
| Fmax (MHz) | 34.166 | 33.320 | -0.846 |
| 27 MHz Setup / Hold (ns) | +7.768 / +0.594 | +7.025 / +0.587 | -0.743 / -0.007 |

保留 8 BSRAM 和 2 MULTALU36X18。最差建立路径为 RF DO[0] 至 heldPc[10]，上升沿至上升沿。去除实验开关后重新构建，生成的 MuraxJtag.v 与候选 SR 逐字节一致。

## 验证与复现

SR 的 24 项定向仿真、JTAG、7 对时序检查和两项短测通过。CoreMark 501762 周期，250881 条，1.992977/MHz，27 MHz 折算 53.81，Fmax 折算 66.41。Dhrystone 100 次 72426 周期，36213 条，0.785839 DMIPS/MHz，27 MHz 折算 21.22 DMIPS，Fmax 折算 26.18 DMIPS。两项 CPI 均为 2。

```powershell
./script/release_fazy/build.ps1 -Version 7.1.14 -Gowin (Get-Command gw_sh.exe).Source
$d = 'build/v7114_socdsp0_soc'
python -B script/release_fazy/check_serial_timing.py $d
python -B script/release_fazy/test_dsp.py --version 7.1.14
python -B tests/jtag/test_sync_ack.py $d
python -B script/release_fazy/benchmark.py $d
python -B script/release_fazy/package_atto.py --version 7.1.14
python -B ../fazy_worktree/script/release_fazy/cls_audit.py build/v7113_socdsp0_soc $d
```

## 布线对照

实验工作树 build/try_* 为各次输出。S、R 见上。A 为低位算术操作数复用移位输入，D 为化简 ALU 选择，W 为显式 LUT 门控写回高低字，F 为提取移位译码公共条件，B 为调整 DSP 高位清零条件，P 为将 PC 偏移 bit 3、4 的门控和选择直接放入 LUT4，J 为 JALR 进位直取原始立即数。字母组合表示同时启用。A 和 SR 运行定向及 JTAG 回归，其余仅作布线筛选。

| 组合 | CPU CLS | 独占 | 共享 | 整机 CLS | CPU LUT | 整机 LUT | MHz | Setup ns | Hold ns |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| SA | 207 | 127 | 80 | 331 | 308 | 498 | 30.096 | 3.810 | 0.558 |
| SR | 208 | 128 | 80 | 327 | 312 | 499 | 33.320 | 7.025 | 0.587 |
| J | 208 | 127 | 81 | 333 | 317 | 507 | 33.938 | 4.083 | 0.710 |
| P | 209 | 127 | 82 | 333 | 313 | 503 | 34.383 | 7.954 | 0.708 |
| A | 210 | 128 | 82 | 331 | 312 | 502 | 32.460 | 6.231 | 0.709 |
| WJ | 210 | 126 | 84 | 333 | 314 | 504 | 30.427 | 4.171 | 0.558 |
| WR | 211 | 129 | 82 | 327 | 314 | 504 | 31.173 | 4.959 | 0.567 |
| SW | 211 | 127 | 84 | 332 | 314 | 504 | 32.711 | 6.467 | 0.710 |
| DW | 211 | 129 | 82 | 333 | 314 | 504 | 32.472 | 6.241 | 0.558 |
| AW | 212 | 133 | 79 | 330 | 317 | 504 | 31.642 | 5.433 | 0.587 |
| SAJ | 212 | 134 | 78 | 332 | 315 | 498 | 30.759 | 2.263 | 0.558 |
| BWJ | 213 | 130 | 83 | 330 | 317 | 504 | 31.017 | 4.798 | 0.558 |
| SB | 213 | 128 | 85 | 330 | 313 | 498 | 28.919 | 2.458 | 0.558 |
| W | 213 | 124 | 89 | 333 | 314 | 504 | 30.726 | 4.491 | 0.558 |
| SJ | 213 | 129 | 84 | 334 | 317 | 507 | 33.420 | 3.558 | 0.558 |
| AJ | 214 | 130 | 84 | 326 | 317 | 500 | 30.206 | 3.932 | 0.558 |
| WP | 214 | 130 | 84 | 330 | 316 | 504 | 32.410 | 6.182 | 0.709 |
| S | 214 | 129 | 85 | 333 | 317 | 507 | 31.317 | 5.106 | 0.710 |
| SD | 214 | 129 | 85 | 333 | 317 | 507 | 31.317 | 5.106 | 0.710 |
| SF | 214 | 129 | 85 | 333 | 317 | 507 | 31.317 | 5.106 | 0.710 |
| WRP | 215 | 128 | 87 | 328 | 316 | 503 | 31.984 | 5.772 | 0.709 |
| WB | 215 | 127 | 88 | 330 | 317 | 504 | 30.438 | 4.184 | 0.565 |
| SJW | 215 | 128 | 87 | 332 | 314 | 504 | 31.104 | 4.887 | 0.709 |
| RWJ | 215 | 128 | 87 | 333 | 314 | 504 | 34.181 | 7.860 | 0.708 |
| SAW | 215 | 135 | 80 | 336 | 319 | 503 | 32.756 | 6.509 | 0.558 |
| RP | 215 | 136 | 79 | 337 | 324 | 513 | 34.007 | 8.512 | 0.708 |
| SP | 216 | 125 | 91 | 329 | 313 | 503 | 32.403 | 6.177 | 0.709 |
| R | 216 | 128 | 88 | 334 | 312 | 499 | 32.174 | 5.956 | 0.558 |
| D | 217 | 130 | 87 | 332 | 317 | 507 | 34.166 | 7.768 | 0.594 |
| F | 217 | 130 | 87 | 332 | 317 | 507 | 34.166 | 7.768 | 0.594 |
| FD | 217 | 130 | 87 | 332 | 317 | 507 | 34.166 | 7.768 | 0.594 |
| AJP | 217 | 130 | 87 | 333 | 326 | 516 | 33.161 | 3.729 | 0.558 |
| B | 217 | 132 | 85 | 336 | 313 | 498 | 30.959 | 4.737 | 0.565 |
| SAJP | 219 | 136 | 83 | 340 | 327 | 515 | 33.248 | 6.960 | 0.558 |
| AP | 220 | 134 | 86 | 333 | 328 | 516 | 29.015 | 1.287 | 0.709 |
| SAP | 223 | 131 | 92 | 335 | 324 | 512 | 33.158 | 3.439 | 0.558 |

---

# Atto V7.1.13 默认版 · 取消取指响应 FF

2026-12-30，从 atto-v7.1.12（18440458）合入 exp/atto-v7112-rsp 的直接连接方案（77c7922e）。本地交付目录 dist/V7.1.13/release/。

## 结果

直接用 fetchRamEnable 驱动 iBus.rsp.valid。CPU 布线网表仍有 11 个 heldPc FF 和 execute_arbitration_isValid、memory_arbitration_isValid 两个 DFFC。整机删除原先的 _zz_iBus_rsp_valid_s0。未改时钟、DSP、BSRAM、7 对多周期约束或流水寄存器。正式版节省 1 个整机 FF，整机增加 4 个 CLS。未上板、未推送。

Gowin Education 1.9.11.03，Tang Nano 4K，布局 2、布线 2。CPU LUT/FF/ALU 取综合 XML 的 system_cpu，MUX 取布线网表 MUX2_LUT5/6。CPU CLS 估算为独占加共享，整机 CLS 取布线报告。三类逻辑合计为 LUT+MUX+ALU。

| 写法 | CPU LUT/MUX/ALU/合计 | CPU CLS | 整机 LUT/MUX/ALU/合计 | 整机 CLS | 整机 FF | MHz | Setup / Hold ns |
|---|---|---|---|---:|---:|---:|---:|
| 基线 | 308/80/11/399 | 207 (124+83) | 496/138/45/679 | 328 | 143 | 30.507 | 4.258/0.708 |
| 直接连接 | 317/80/11/408 | 217 (130+87) | 507/138/45/690 | 332 | 142 | 34.166 | 7.768/0.594 |
| gate | 314/80/11/405 | 216 (129+87) | 500/138/45/683 | 335 | 142 | 27.907 | 1.204/0.565 |
| split | 314/80/11/405 | 216 (129+87) | 500/138/45/683 | 335 | 142 | 31.771 | 5.562/0.565 |
| local | 317/80/11/408 | 217 (130+87) | 507/138/45/690 | 332 | 142 | 34.166 | 7.768/0.594 |

gate 用显式 LUT 对请求和加载器保持信号门控，同时驱动 RAM 使能和响应。split 仅在响应侧显式门控。local 在 CPU 内将请求与加载器空闲条件相与。三项仅做布线对照，输出在实验工作树 build/try_*，未保留试验开关。所有方案 CPU 13 FF、整机 8 BSRAM、两个 MULTALU36X18。直接连接最差建立路径为 RF DO[3] 到 heldPc[10]，上升沿到上升沿。单次布线的频率提升不能推断为消除 FF 的必然收益。

## 边沿与测试

只针对默认板级固定延迟指令 RAM。取指在下降沿，下一上升沿采纳。EX 占用时禁止取指，MEM 等待条件由 readPending 决定，系统复位和实际加载器 serv_hold 在上升沿更新。响应有效在两个采样沿之间依赖请求不变。异步接管、可变延迟指令总线或修改停顿逻辑时需重新检查。不能从本实验推断任意时刻响应波形相同。

新增 iram_valid_tb 在下降沿记录实际取指，在上升沿对比响应有效、指令数据及 EX 接受或保持，并在不同执行阶段接管和释放加载器 12 次。初版断言漏掉已在 EX 的访存命令因加载器接管而停顿，基线和实验同时触发，已按保持规则修正。两版均通过，306 次请求，48 个加载器阻塞采样，46 次到达跳转目标，52 次取到加载指令。

CPU 端另测等待三拍，V7.1.12 和 V7.1.13 在响应到达前都保持 PC 且不进入 EX。cmd.ready 持续为高时同一地址被接受 3 次，首次请求后拉低则只接受 1 次。测试只送回一次响应。可变延迟存储器仍须提供真实返回有效位并防止重复接受请求。

直接连接版 24 项仿真、JTAG、时序检查和短测通过。CoreMark 501762 周期、250881 条，1.992977/MHz，27 MHz 折算 53.81，Fmax 折算 68.09。Dhrystone 100 次 72426 周期、36213 条，0.785839 DMIPS/MHz，27 MHz 折算 21.22 DMIPS，Fmax 折算 26.85 DMIPS。CPI 均为 2。

```powershell
./script/release_fazy/build.ps1 -Version 7.1.13 -Gowin (Get-Command gw_sh.exe).Source
$d = 'build/v7113_socdsp0_soc'
python -B script/release_fazy/check_serial_timing.py $d
python -B script/release_fazy/test_dsp.py --version 7.1.13
python -B tests/jtag/test_sync_ack.py $d
python -B script/release_fazy/benchmark.py $d
python -B script/release_fazy/package_atto.py --version 7.1.13
python -B ../fazy_worktree/script/release_fazy/cls_audit.py build/v7112_socdsp0_soc $d
```

---

# Atto V7.1.12 默认版 · 复用写回译码与 PC 偏移选择

2026-12-30，基于 atto-v7.1.11（8d910565）合入 exp/atto-v7111-cls 的面积优先组合 PZ（438c1dba）。仅默认配置。保留零预装、两周期、寄存器堆和 7 对多周期约束。交付目录 dist/V7.1.12/release/，未上板、未推送。

## 结论

选择 PZ。首要指标为 CPU 占用位置，兼顾整机面积和 27 MHz 时序。默认布局 2、布线 2。去掉扫描开关后重建的 MuraxJtag.v 与 try_PZ 逐字节一致。

| 指标 | V7.1.11 | PZ | 变化 |
|---|---:|---:|---:|
| CPU LUT / MUX / ALU | 318 / 80 / 11 | 308 / 80 / 11 | -10 / 0 / 0 |
| CPU LUT+MUX+ALU | 409 | 399 | -10 |
| CPU LUT4 子集 | 211 | 215 | +4 |
| CPU FF | 13 | 13 | 0 |
| CPU CLS 估算（独占 + 共享） | 212 (131 + 81) | 207 (124 + 83) | -5 |
| 整机 LUT / MUX / ALU | 508 / 138 / 45 | 496 / 138 / 45 | -12 / 0 / 0 |
| 整机 LUT+MUX+ALU | 691 | 679 | -12 |
| 整机 FF | 143 | 143 | 0 |
| 整机 CLS | 330 | 328 | -2 |
| Fmax (MHz) | 33.088 | 30.507 | -2.581 |
| 27 MHz Setup / Hold (ns) | +6.815 / +0.709 | +4.258 / +0.708 | -2.557 / -0.001 |

CPU LUT、ALU、FF 来自 system_cpu 综合 XML，MUX 统计布线网表的 MUX2_LUT5/6。CPU CLS 通过布局数据库及网表、时序报告交叉估算，共享位置同时包含其他逻辑。整机 CLS 取 Gowin 布线报告，包含 CPU。两版均为 8 BSRAM、2 MULTALU36X18。PZ 最差建立路径是 RF DO[2] 到 heldPc[10]，上升沿至上升沿。SPZ 额外直连移位立即数，CPU 209 CLS、整机 328 CLS、33.336 MHz，作为频率对照仅完成布线。

## 实现与验证

- P 将 PC 偏移 bit 3、4 的跳转门控与 B/J 字段选择合并。非跳转时两路关闭，跳转时按 opcode bit 2 在指令 bit 7+i 与 20+i 之间取值。JALR 低两位仍按原式生成进位。
- Z 在 EX 到 RF 下降沿写回之间复用 SLT、乘法高字、右移非零判断，移除 MEM 的重复译码。指令 RAM 和寄存器堆读数在此期间保持。跨取指边沿的 loadPending 保留。对支持的主操作码、相关 funct 位和两种移位量取值做了 201728 组组合判定对照。
- 初测 ex_writeback_tb 在停顿时强制 EX 换成 MULH 并让 MEM 保持 ADD，同一物理指令输出被拆成两个输入。零预装测试只驱动 Decode，保留原写回预期，额外检查 EX/MEM 同源和 DSP 停写。pmb_cpu_tb 在真实 SoC 取指下核对 EX 指令与高低字选择保持到 RF 写回沿。
- 最终版 23 项定向仿真、JTAG 仿真、7 对时序检查及短测通过。CoreMark 501762 周期，250881 条，1.992977/MHz，27 MHz 折算 53.81，Fmax 折算 60.80。Dhrystone 100 次 72426 周期，36213 条，0.785839 DMIPS/MHz，27 MHz 折算 21.22 DMIPS，Fmax 折算 23.97 DMIPS。两项 CPI 均为 2。

```powershell
./script/release_fazy/build.ps1 -Version 7.1.12 -Gowin (Get-Command gw_sh.exe).Source
$d = 'build/v7112_socdsp0_soc'
python -B script/release_fazy/check_serial_timing.py $d
python -B script/release_fazy/test_dsp.py --version 7.1.12
python -B tests/jtag/test_sync_ack.py $d
python -B script/release_fazy/benchmark.py $d
python -B script/release_fazy/package_atto.py --version 7.1.12
python -B ../fazy_worktree/script/release_fazy/cls_audit.py build/v7111_socdsp0_soc $d
```

## 44 组布线对照

实验工作树输出 build/try_*。L 为低字节分组，M/H 为中间字节和高半字推断选择，X/Y 为低字节重排，S 为移位立即数直连，A 为算术低位复用移位输入，G 为移位组独立译码，R 为跳转 bit 2 至 4 直接选择并直取 JALR 低两位，W 使用因子生成的零移位信号，Z 使用移位量归约，P 只合并 bit 3 和 4。N、NN 是原逻辑，数字后缀为布局和布线选项。仅 PZ 清理后作为最终方案复测，其他行用于筛选。LHM 未满足 27 MHz。

| 组合 | CPU CLS | 独占 | 共享 | 整机 CLS | CPU LUT | CPU MUX | 整机 LUT | MHz | Setup ns | Hold ns |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| G | 224 | 135 | 89 | 342 | 323 | 80 | 515 | 31.820 | 5.610 | 0.587 |
| H | 222 | 159 | 63 | 340 | 348 | 64 | 522 | 27.323 | 0.219 | 0.558 |
| L | 212 | 147 | 65 | 344 | 329 | 56 | 519 | 33.069 | 3.399 | 0.708 |
| LH | 212 | 166 | 46 | 346 | 345 | 40 | 535 | 27.000 | 0.001 | 0.561 |
| LHM | 215 | 172 | 43 | 354 | 355 | 32 | 545 | 26.444 | -0.389 | 0.558 |
| LM | 220 | 150 | 70 | 344 | 340 | 48 | 531 | 30.770 | 2.269 | 0.708 |
| M | 215 | 136 | 79 | 336 | 326 | 72 | 518 | 28.030 | 0.681 | 0.711 |
| N02 | 217 | 139 | 78 | 337 | 318 | 80 | 508 | 33.006 | 6.740 | 0.709 |
| N20 | 212 | 131 | 81 | 330 | 318 | 80 | 508 | 27.580 | 0.390 | 0.709 |
| N21 | 212 | 131 | 81 | 330 | 318 | 80 | 508 | 34.179 | 7.780 | 0.710 |
| NN12 | 212 | 131 | 81 | 330 | 318 | 80 | 508 | 33.088 | 6.815 | 0.709 |
| P | 213 | 133 | 80 | 336 | 320 | 80 | 510 | 30.680 | 4.444 | 0.709 |
| PZ | 207 | 124 | 83 | 328 | 308 | 80 | 496 | 30.507 | 4.258 | 0.708 |
| PZ02 | 210 | 134 | 76 | 337 | 308 | 80 | 496 | 29.755 | 3.430 | 0.709 |
| PZ21 | 207 | 124 | 83 | 328 | 308 | 80 | 496 | 31.660 | 2.726 | 0.709 |
| R | 216 | 130 | 86 | 337 | 315 | 80 | 507 | 31.906 | 5.695 | 0.565 |
| RZ | 212 | 129 | 83 | 331 | 311 | 80 | 503 | 35.905 | 9.627 | 0.558 |
| S | 214 | 137 | 77 | 336 | 318 | 80 | 508 | 31.071 | 4.853 | 0.563 |
| SA | 211 | 132 | 79 | 329 | 320 | 80 | 509 | 30.289 | 4.022 | 0.558 |
| SAP | 214 | 137 | 77 | 338 | 320 | 80 | 511 | 31.718 | 5.510 | 0.558 |
| SAR | 214 | 129 | 85 | 332 | 315 | 80 | 504 | 33.966 | 7.597 | 0.558 |
| SARG | 214 | 136 | 78 | 333 | 316 | 80 | 505 | 31.010 | 4.790 | 0.709 |
| SARW | 226 | 141 | 85 | 344 | 339 | 80 | 530 | 30.163 | 4.865 | 0.558 |
| SARZ | 211 | 127 | 84 | 331 | 312 | 80 | 499 | 31.601 | 5.393 | 0.708 |
| SAW | 211 | 125 | 86 | 328 | 315 | 80 | 502 | 32.476 | 6.245 | 0.709 |
| SAZ | 214 | 135 | 79 | 331 | 313 | 80 | 502 | 31.775 | 5.566 | 0.710 |
| SP | 215 | 134 | 81 | 337 | 320 | 80 | 510 | 31.256 | 5.043 | 0.709 |
| SPZ | 209 | 121 | 88 | 328 | 308 | 80 | 496 | 33.336 | 7.040 | 0.709 |
| SPZY | 209 | 121 | 88 | 328 | 308 | 80 | 496 | 32.783 | 7.040 | 0.709 |
| SR | 213 | 128 | 85 | 331 | 315 | 80 | 507 | 30.758 | 4.525 | 0.709 |
| SW | 212 | 127 | 85 | 332 | 315 | 80 | 506 | 32.957 | 6.695 | 0.558 |
| SZ | 207 | 130 | 77 | 329 | 310 | 80 | 498 | 30.956 | 4.734 | 0.709 |
| SZ02 | 210 | 134 | 76 | 331 | 310 | 80 | 498 | 31.492 | 5.283 | 0.593 |
| SZ21 | 207 | 130 | 77 | 329 | 310 | 80 | 498 | 32.633 | 3.197 | 0.709 |
| SZY | 207 | 130 | 77 | 329 | 310 | 80 | 498 | 30.732 | 4.498 | 0.709 |
| W | 213 | 128 | 85 | 335 | 315 | 80 | 506 | 31.154 | 7.131 | 0.558 |
| X | 219 | 152 | 67 | 342 | 329 | 80 | 507 | 30.655 | 4.417 | 0.558 |
| XY | 217 | 140 | 77 | 333 | 322 | 80 | 499 | 33.753 | 3.705 | 0.558 |
| Y | 212 | 131 | 81 | 330 | 318 | 80 | 508 | 33.460 | 7.151 | 0.709 |
| YW | 213 | 128 | 85 | 335 | 315 | 80 | 506 | 31.643 | 7.131 | 0.558 |
| YZ | 208 | 124 | 84 | 328 | 310 | 80 | 498 | 30.899 | 4.674 | 0.709 |
| Z | 208 | 124 | 84 | 328 | 310 | 80 | 498 | 30.899 | 4.674 | 0.709 |
| Z02 | 211 | 136 | 75 | 337 | 310 | 80 | 498 | 32.098 | 5.883 | 0.709 |
| Z21 | 208 | 124 | 84 | 328 | 310 | 80 | 498 | 31.827 | 2.809 | 0.709 |

---

# Atto V7.1.11 默认版 · 直接译码与 DSP 零预装

2026-12-30，基于 atto-v7.1.10（a958ed35）合入 exp/atto-v7110-zero（42c71b0e），仅测试默认配置。目标是取消最后四位操作码预装，保持两周期串行执行。

## 实现及边界

- 指令 RAM 下降沿读出后，Decode 原字直接送 EX 和 MEM 至写回下降沿，去掉压缩、展开、SAVED_WORD 和 DSP 预装端口。EX 的控制掩码直接取 Decode，两个阶段共用 writer。IS_SLT 保留 ALU 组合逻辑，low 继续共用指令和 RF 数据。访存响应跨过取下一条指令的下降沿，仍使用总线 loadPending。
- DSP 仅在 EX isFiring 时更新。原 6 对约束之外，仅新增指令 RAM DO 到 upper/C???* 的 setup 2、hold 1。C[0] 起至少四个字符，排除 CE 和 CLK。仿真检查 DSP 捕获距取指至少 1.5T、空闲和停顿时 CE=0 且结果保持。保持原有真实半周期检查。此约束不可套用到有 Decode 预装的版本。
- 旧回归把未支持的 0x27（STORE-FP）也按压缩别名判写回。新回归对支持的主操作码按指令语义检查，并覆盖 FENCE、SYSTEM 禁写。全部 32 种主操作码检查原字、x0 保护、EX/MEM 一致性及停顿。未实现指令的别名行为不保证兼容。

## 默认版实测

Gowin Education 1.9.11.03，Tang Nano 4K，place 2 / route 2。资源列依次为 LUT / MUX / ALU / 三者合计 / FF。CPU CLS 是占用位置估算（独占 + 共享），整机 CLS 来自布线报告。均为 8 BSRAM 和 2 MULTALU36X18。

| 设计 | CPU | CPU CLS | 整机 | 整机 CLS | MHz | Setup / Hold ns |
|---|---|---:|---|---:|---:|---:|
| 基线四位 | 323/80/11/414/13 | 218 (136+82) | 516/138/45/699/143 | 343 | 27.575 | +0.387/+0.710 |
| 零预装保留压缩，6 对 | 327/80/11/418/13 | 221 (137+84) | 521/138/45/704/143 | 342 | 25.931 | -0.763/+0.709 |
| 直接译码，6 对 | 318/80/11/409/13 | 219 (131+88) | 508/138/45/691/143 | 337 | 27.007 | +0.005/+0.709 |
| 直接译码，7 对 | 318/80/11/409/13 | 212 (131+81) | 508/138/45/691/143 | 330 | 33.088 | +6.815/+0.709 |

前两次零预装对照的最差端点均为 upper/C[17]。最后两行使用同一份 RTL，改变约束后重新布局，不能将全部收益归于逻辑精简。最终 C 路径 Setup/Hold +27.249/+24.305 ns，最差 Setup 为 RF DO[1] 到 heldPc[10]。两项短跑 CPI 均为 2，周期与基线相同。CoreMark 501762 周期，1.992977/MHz，27 MHz 折算 53.81。Dhrystone 100 次 72426 周期，0.785839 DMIPS/MHz，27 MHz 折算 21.22 DMIPS。

## 复现与验证

```powershell
./script/release_fazy/build.ps1 -Version 7.1.11 -Gowin (Get-Command gw_sh.exe).Source
$d = 'build/v7111_socdsp0_soc'
python -B script/release_fazy/check_serial_timing.py $d
python -B script/release_fazy/test_dsp.py --version 7.1.11
python -B tests/jtag/test_sync_ack.py $d
python -B script/release_fazy/benchmark.py $d
python -B script/release_fazy/package_atto.py --version 7.1.11
python -B ../fazy_worktree/script/release_fazy/cls_audit.py build/v7110_socdsp0_soc $d
```

最终版布线、7 对约束检查、23 项定向仿真、JTAG 同步应答和两项短跑均通过。正式交付件在 dist/V7.1.11/release/，ZIP 解压重建通过。对照报告留在实验工作树的 build/zero_encoded、build/direct_six。未上板、未推送。

---

# Atto V7.1.10 默认版 · DSP 四位预装

2026-12-30，从 atto-v7.1.9（8e4afc95）选取 exp/atto-v719-ff 的 full 方案，移除实验开关。默认构建命令见 [README](README.md)。正式版输出 build/v7110_socdsp0_soc，交付目录 dist/V7.1.10/release，标签 atto-v7.1.10。未上板、未推送。

## 测量

Tang Nano 4K，Gowin Education 1.9.11.03，布局与布线均为 2。CPU LUT、FF 和 ALU 取综合报告的 system_cpu，MUX 统计布线网表 MUX2_LUT5/6。整机数据取布线报告。合计为 LUT+MUX+ALU。

| 版本和层级 | LUT | MUX | ALU | 合计 | FF | 整机 CLS | MHz | 27 MHz 建立/保持 ns |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| V7.1.9 CPU |337|80|11|428|15|—|—|—|
| V7.1.10 CPU |323|80|11|414|13|—|—|—|
| V7.1.9 整机 |529|138|45|712|145|343|32.915|+6.656/+0.587|
| V7.1.10 整机 |516|138|45|699|143|343|27.575|+0.387/+0.710|

整机 8 BSRAM，两个 MULTALU36X18 共用一个物理 DSP 块。正式版 RTL、SDC 与实验版 fixed_full 逐字节一致。两版时序约束有变化，上表为各版本自身约束下的结果。新版本建立和保持违规端点均为 0。最差建立路径为指令 RAM DO 到上半 DSP C[46]，仍检查半拍。

## 设计与约束

- DSP 预装从 24 位减为 4 位。24 位接口中的其余 20 位直接取指令 RAM 保持的字段。EX 和 MEM 共用 writeLow。非零右移、高位乘法和比较选择高半。复用 SoC 的 readPending 后，CPU 省去 memLoad 和 lowReg 两个 FF。
- [默认 SDC 补充规则](script/release_fazy/atto_serial.sdc)保留译码、直接预装和 MEM 读回的半周期检查。RF DO 到 DI 需先通过 EX。IRAM DO 经过下半 DSP 输出到上升沿、到 heldPc D、到上半 DSP A/B 和到数据 RAM DI 均在 EX 才消耗。六组分别采用 setup -end 2、hold -end 1。上半 DSP 的 C 口没有整体放宽。
- [报告检查](script/release_fazy/check_serial_timing.py)要求六组规则均有路径、首条路径方向正确、无建立或保持违例。已验证缺失路径的负例会被拒绝。工具检查不能替代协议证明。变更 RAM 边沿、加载器接管、EX 互锁或 DSP 输入用途时需重新审查。

## 验证

23 组默认定向仿真及 JTAG 仿真通过。PMB 用例以 20 ns 时钟检查 57 次 PC 更新、2 次 Timer 启动、10 次 RF 写回及 1 次数据 RAM 写入，未出现小于 30 ns 的对应间隔。57 次预装均观察到上半 DSP 的 A 为零。覆盖范围限于测试序列。

Verilator 短测 CoreMark 501762 周期、250881 条，1.992977/MHz；Dhrystone 100 轮 72426 周期、36213 条，0.785839 DMIPS/MHz。周期数均与 V7.1.9 相同。发布附件及工程内 SHA256SUMS 校验通过，解压至 build/7110_zip_rebuild 执行 gw_sh.exe build_gowin.tcl，布线网表与位流均仅创建时间不同。

# Atto V7.1.9 默认版 · 整机 CLS 优化

2026-12-30，从 atto V7.1.8 的 `d8a2b237` 合入 `exp/atto-v718-cls` 的 `98ffe7fa`，正式版标签 `atto-v7.1.9`。从空构建目录复测，基线位流与 V7.1.8仅创建时间不同。目标是在保留 PMB 两拍外设访问、既有功能及 27 MHz 约束的情况下减少整机 CLS。

## 实现

- 对 RAM 读回的 [31:1]，用寄存后的地址选择位 mmioTag 直接屏蔽 RAM 数据，省去对 readPending 的依赖。bit 0 保留原有 GPIO、Timer 与 RAM 选择逻辑。mmioTag 来自原有寄存器，没有新增 FF。
- Timer 的计数器地址命中和 GPIO 采样均用 cmd.valid 选择，不再在数据路径上判断写方向。两个从设备固定就绪。读写区分仍在响应有效信号和实际写使能上完成。写入、空闲期间的无效数据允许变化。有读响应时，数据仍对应此前接受的读地址。互连测试增加写后切换地址及空闲拍覆盖。
- CPU、DSP、总线协议、地址映射和 JTAG 不变。没有增加时序例外。顶层、Tcl、CST 和 SDC 与基线逐字节一致。

## 测量

Tang Nano 4K，Gowin Education 1.9.11.03，布局 2、布线 2。CPU 的 LUT、FF、ALU 取综合 XML 的 system_cpu，MUX 按布线网表 MUX2_LUT5 和 MUX2_LUT6 统计，整机取布线报告。合计为 LUT+MUX+ALU。

| 层级 | LUT | MUX | ALU | 合计 | FF | 整机 CLS | Fmax MHz | 27 MHz 建立 / 保持余量 ns |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| CPU 基线 | 339 | 80 | 11 | 430 | 15 | — | — | — |
| CPU 优化 | 337 | 80 | 11 | 428 | 15 | — | — | — |
| 整机基线 | 533 | 138 | 45 | 716 | 145 | 347 | 31.294 | +5.082 / +0.709 |
| 整机优化 | 529 | 138 | 45 | 712 | 145 | 343 | 32.915 | +6.656 / +0.587 |

整机减少 4 CLS（1.15%），Fmax 提高 1.621 MHz。建立及保持违例均为零，8 BSRAM、1 个 DSP 块不变。新最差建立路径为 upper/DOUT[44] 至 heldPc[10]。CPU 源码未改，综合映射后 CPU 子树少 2 LUT。基于 asic 的 cls_audit.py 排除类型 44 的 DSP 后，按布局数据库估算 CPU 独占 / 混用 / 仅外设 / 未定位为 143 / 81 / 118 / 5 → 139 / 88 / 112 / 4。该估算仅用于解释装箱变化。

[39 个试验及基线的布线数据](docs/atto_reports/atto_v7.1.8_cls_scan.csv)。在临时生成 RTL 上筛选，整机 343 至 367 CLS，所有组合满足 27 MHz。仅对优选方案做源码重建及功能回归。raw 为高 31 位直接使用地址标签，tick 和 gpio 分别简化 Timer 和 GPIO 的数据门控。三者单项分别为 347、346、351 CLS，rawtick 为 345 CLS，rawtickgpio 为 343 CLS。另一个 343 CLS 的候选把两个取指地址选择器改为推断逻辑，Fmax 为 32.194 MHz，未采用。筛选版 rawtickgpio 和最终 Scala 重建的位流只差创建时间。

其余标记包括 clear（MMIO 读清 RAM 输出）、early（提前寄存 MMIO 读条件）、bare（所有位改用原地址标签）、sel（标签包含请求有效条件）、shared（共享外设高位译码）、mux（高位显式二选一）、bit（bit 0 改为按位或）、addr 和 data（相应范围的地址或写数据选择器改为推断逻辑，区间左闭右开）。筛选脚本和各候选工程仅在本地 build/scan*.py、build/scan/ 留存。

## 复现和验证

在 atto-v7.1.9 的干净工作树运行。正式版 RTL 与优选实验版逐字节一致。交付目录为 dist/V7.1.9。工程和附件 SHA-256 校验通过，ZIP 解压重建后网表和位流仅创建时间不同。

```powershell
$env:JAVA_TOOL_OPTIONS='-Xmx850m -XX:+UseSerialGC -XX:TieredStopAtLevel=1 -XX:ActiveProcessorCount=3'
$env:OSS_CAD_SUITE="$env:LOCALAPPDATA/oss-cad-suite"
$env:GOWIN_IDE='C:/Gowin/Gowin_V1.9.11.03_Education_x64/IDE'
./script/release_fazy/build.ps1 -Version 7.1.9 -Gowin (Get-Command gw_sh.exe).Source
python -B script/release_fazy/test_dsp.py --version 7.1.9
python -B tests/jtag/test_sync_ack.py build/v719_socdsp0_soc
python -B script/release_fazy/benchmark.py build/v719_socdsp0_soc
python -B script/release_fazy/package_atto.py --version 7.1.9
```

Verilator 短测结果与 V7.1.8逐字节一致。CoreMark 501762 拍、250881 条、1.992977/MHz，Dhrystone 100 次 72426 拍、36213 条、0.785839 DMIPS/MHz。27 MHz 折算 53.81 CoreMark、21.22 DMIPS，32.915 MHz 折算 65.60、25.87。未上板。

定向仿真 23/23 通过，包含 410 组互连检查、478 个响应标签及连续 9 条 MMIO 指令两拍间隔。JTAG USER2 状态及 USER1 地址边界回归通过。

---

# Atto V7.1.8 默认版 · 外设直连 PipelinedMemoryBus

2026-12-30，从 atto V7.1.7 的 fe8d786d 合入 exp/atto-v717-pmb 的 ca6d69c0，正式版标签 atto-v7.1.8。保留 24 位 DSP 暂存、CPU 两周期互锁和软件地址映射。独立实验工作树为 experiments/atto-v717-pmb。

## 接口与行为

- Timer 与单比特 GPIO 直接使用 PipelinedMemoryBus。CPU 访问由 loaderHold 互斥。当前 RAM 和两个外设都可立即接受请求，写在 EX 完成，读由共享 readPending 在 MEM 返回。若增加慢设备，需将相应 ready 和延迟响应接入仲裁。
- Timer 在 0xe0000000 写入时清零并开始计数，0xe0000018 读取响应拍的实时值。GPIO 输入保留同步器，输出与方向沿用 0xf0000004、0xf0000008。保留原有字对齐、地址别名和写入语义。未选中的外设读数据为零。JTAG、顶层、约束和 CPU 无修改。
- 连续九条 MMIO 指令覆盖计数器重启、计数读取、GPIO 输出、读回、依赖前一条读取的方向写入。基线使用同一程序，以 APB 命令完成为检查点，间隔 3 拍，重启后读数为 3。新接口间隔 2 拍，读数为 2。软件访问所耗时间随之改变。

## 实测

Gowin Education 1.9.11.03，Tang Nano 4K，布局 2、布线 2，27 MHz。两次构建的顶层、Tcl、CST、SDC 逐字节一致，未增加时序例外。CPU LUT、FF、ALU 取综合 XML 的 system_cpu，MUX 取布线网表 MUX2_LUT5 和 MUX2_LUT6。整机取布线报告，合计为 LUT+MUX+ALU。

| 层级 | LUT | MUX | ALU | 合计 | FF | 整机 CLS | Fmax MHz | Setup / Hold ns |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| CPU 两版 | 339 | 80 | 11 | 430 | 15 | — | — | — |
| 整机 APB | 537 | 138 | 45 | 720 | 146 | 342 | 33.452 | +7.144 / +0.558 |
| 整机 PMB | 533 | 138 | 45 | 716 | 145 | 347 | 31.294 | +5.082 / +0.709 |

均使用 8 BSRAM 和同一 DSP 块的两个 MULTALU36X18，无建立或保持违例。新最差路径从 upper/DOUT[1] 到 heldPc[10]。原语数下降，整机 CLS 增加 5。未上板。

| Verilator 短测 | 周期 | 退休指令 | 每 MHz | 27 MHz 折算 | 31.294 MHz 折算 |
|---|---:|---:|---:|---:|---:|
| CoreMark | 501762 | 250881 | 1.992977 | 53.81 | 62.37 |
| Dhrystone 100 次，DMIPS | 72426 | 36213 | 0.785839 | 21.22 | 24.59 |

两项均比 V7.1.7 记录少 1 周期。计分窗口各含一次少等待一拍的计时器访问，不能将连续 MMIO 的加速比例直接用于整段程序。

Icarus 定向仿真 23/23 通过，含 CPU PMB 专项、402 组互连和 470 个响应标签，JTAG 同步 ACK、USER1 地址边界及 USER2 状态通过。

## 复现

在 atto-v7.1.8 的干净工作树运行。正式 RTL 和实验版逐字节相同。交付目录为 dist/V7.1.8，工程与附件 SHA-256 校验通过。解压 ZIP 重建后，布线网表和位流与正式构建仅创建时间不同。

```powershell
$env:JAVA_TOOL_OPTIONS='-Xmx850m -XX:+UseSerialGC -XX:TieredStopAtLevel=1 -XX:ActiveProcessorCount=3'
$env:OSS_CAD_SUITE="$env:LOCALAPPDATA/oss-cad-suite"
$env:GOWIN_IDE='C:/Gowin/Gowin_V1.9.11.03_Education_x64/IDE'
./script/release_fazy/build.ps1 -Version 7.1.8 -Gowin (Get-Command gw_sh.exe).Source
python -B script/release_fazy/test_dsp.py --version 7.1.8
python -B tests/jtag/test_sync_ack.py build/v718_socdsp0_soc
python -B script/release_fazy/benchmark.py build/v718_socdsp0_soc
python -B script/release_fazy/package_atto.py --version 7.1.8
```

---

# Atto V7.1.7 默认版 · PC 基址与 DSP 预装复用

2026-12-29，在 `experiments/atto-v716-reuse` 从 `atto` 的 `6b889eba3ff3b21577572026e5258295009ed62f` 建立独立分支 `exp/atto-v716-reuse`。目标是在保持两拍执行、默认 DSP 配置和 27 MHz 约束的前提下降低整机 CLS。未改 JTAG，未使用寄存器堆剩余地址。组合版提交 `1116c009` 合入正式分支 `atto`，本地标签 `atto-v7.1.7`。

## 实现与取舍

- 方案 1 在 `FazyFetch` 把 PC 加法器基址 LUT 的输出同时送入指令 RAM 的加载器地址选择器，仅复用 [11:2]。JALR 在 EX 选寄存器基址，此时暂停取指。在接受取指的下降沿，基址等于当前 PC。`FazySoC` 独立选择数据 RAM 地址，避免 DSP 数据地址进入指令 RAM 的半周期路径。架构 PC 和 bit 12 不变。
- 方案 3 在 `FazyDatapath` 重排现有 DSP 的 24 位预装线。Decode 将指令 [31:25] 和第二读地址低 3 位接入 C[48:39]，其余 2 位地址和 5 位立即数接入 C[23:17]。原 C[6:0] 保持不变。读出时用同一个固定排列逆接。EX 仍按原条件选择反馈，停顿期间保持原来的使能控制。没有增加寄存器或 DSP 运算。

## 默认版对照

Tang Nano 4K，Gowin Education 1.9.11.03，27 MHz。CPU 的 LUT、ALU、FF 取综合报告 system_cpu，MUX 为布线网表中的 MUX2_LUT5 和 MUX2_LUT6。整机 CLS、Fmax 取布线报告。合计为 LUT+MUX+ALU，不含 FF。

| 试验 | CPU LUT / MUX / ALU | 合计 | 整机 LUT / MUX / ALU | 合计 | 整机 CLS | Fmax MHz |
|---|---:|---:|---:|---:|---:|---:|
| V7.1.6 重建 base | 340 / 82 / 11 | 433 | 536 / 140 / 45 | 721 | 348 | 30.568 |
| 方案 1，pc_orig_iso | 336 / 82 / 11 | 429 | 534 / 140 / 45 | 719 | 348 | 31.415 |
| 方案 3，orig_alt | 338 / 80 / 11 | 429 | 536 / 138 / 45 | 719 | 347 | 30.314 |
| 方案 1 扩至 bit 12，pc_all_orig | 333 / 82 / 11 | 426 | 530 / 141 / 45 | 716 | 342 | 32.900 |
| 方案 1+3，pc_orig_alt 及标准复建 | 339 / 80 / 11 | 430 | 537 / 138 / 45 | 720 | **342** | **33.452** |

同为 342 整机 CLS，保留 Fmax 较高且未增加整机 MUX 的组合。扩至 bit 12 单项仅做综合布线。两项一起改动时，映射、打包与布线随之改变，单项收益不能直接相加。失败变体见[失败记录](docs/known_failures.md)。

CPU / 整机 FF 保持 15 / 146。CPU 的 MUX5 / MUX6 从 74 / 8 变为 72 / 8，整机从 116 / 24 变为 114 / 24。整机仍使用 8 个 BSRAM，两个 MULTALU36X18 在同一 DSP 块 DSP_R19[3]。27 MHz 建立和保持余量由 +4.324 / +0.708 ns 变为 +7.144 / +0.558 ns，违例均为零。

另按 asic 工作树的 `script/asic/cls_audit.py` 解析 PNR 数据库，在本地把类型 44（MULTALU36X18）作为硬核排除。估算 CPU 独占、与外设共用、仅外设、未归属依次从 151 / 71 / 123 / 3 变为 138 / 89 / 111 / 4。含共用的 CPU 覆盖范围为 222 → 227。整机减少 6 个 CLS，不能由此推断 CPU 单独实现会减少 6 个 CLS。

## 复核与归档

以下命令在 V7.1.7 正式工作树中执行。标准构建与 pc_orig_alt 的生成 RTL 仅有一个自动信号的行号命名差异，布线网表及位流忽略创建时间后一致。实验基线 base 与正式树 V7.1.6 的 RTL、布线网表和位流也已按同一口径核对。基线和组合的 CST、SDC、构建 Tcl 一致，未添加时序例外。

```powershell
$env:JAVA_TOOL_OPTIONS='-Xmx850m -XX:+UseSerialGC -XX:TieredStopAtLevel=1 -XX:ActiveProcessorCount=3'
$env:OSS_CAD_SUITE="$env:LOCALAPPDATA/oss-cad-suite"
$env:GOWIN_IDE='C:/Gowin/Gowin_V1.9.11.03_Education_x64/IDE'
./script/release_fazy/build.ps1 -Version 7.1.7 -Gowin (Get-Command gw_sh.exe).Source
$d='build/v717_socdsp0_soc'
python -B script/release_fazy/test_dsp.py --version 7.1.7
python -B tests/jtag/test_sync_ack.py $d
python -B script/release_fazy/benchmark.py $d
python -B script/release_fazy/package_atto.py --version 7.1.7
```

逐位核对布线网表，10 个基址 LUT4 的 INIT 均为 0xCAAA，输出同时接 PC 加法器和指令 RAM 地址 MUX2_LUT5。生成 RTL 中预装与恢复的位序逐位互逆，24/24 通过。定向回归 21/21 通过，含 224 组暂停时的 DSP 预装字段检查。JTAG 同步应答与地址边界仿真通过。基准仿真在每次有效取指时检查 RAM 字地址与 PC 一致。周期和退休指令数与 V7.1.6 相同。频率折算仅供比较，未上板。

| Verilator 短测 | 周期 | 退休指令 | 每 MHz | 27 MHz 折算 | 33.452 MHz 折算 |
|---|---:|---:|---:|---:|---:|
| CoreMark | 501763 | 250881 | 1.992973 | 53.81 | 66.67 |
| Dhrystone 100 次，DMIPS | 72427 | 36213 | 0.785828 | 21.22 | 26.29 |

正式构建 `build/v717_socdsp0_soc` 与实验树 `build/v716_socdsp0_soc` 的生成 RTL、顶层、CST、SDC 和构建 Tcl 一致，布线网表与位流仅创建时间不同。默认交付目录 `dist/V7.1.7/` 的 22 个文件及 release 目录的两个附件均通过 SHA-256 校验。将 `release/AttoV7.1.7.zip` 解压至 `build/717_zip_rebuild`，在该目录运行 `gw_sh.exe build_gowin.tcl`。重建网表和位流与正式构建各仅一行创建时间不同。正式树日志为 `build/717_{final,dsp,jtag,bench,rebuild}.log`。实验分支保留对照组和原始日志。构建产物不入库。

---

# Atto V7.1.6 默认版 · 加载低字节首级选择

2026-12-29。在 `experiments/atto-v715-cls/` 从 `atto-v7.1.5`（`452a32a2037aa0ccdedcb41d392021d6a503a314`）建立独立分支 `exp/atto-v715-cls`。目标是保持默认配置、两拍执行和 27 MHz 时序，同时降低整机 CLS。正式分支 `atto` 合入实验提交 `b217b578`，标签 `atto-v7.1.6`。只构建默认版。

## 结果

只改 `FazyDatapath.scala` 的 `FazyDBus`。写回 [7:0] 时，原来用专用 MUX2_LUT5 从 RAM 字节 2 和 3 中选一个，再接 MUX2_LUT5 和 MUX2_LUT6。现在让综合器推断第一级，布线网表显示这 8 位均映射到 LUT3。末级 LUT6 的两路输入仍由专用 LUT5 选择器驱动。非加载仍取 DSP，加载按原地址低两位选字节，不改变符号扩展、暂停或存储结构。

| 实测项 | V7.1.5 | V7.1.6 | 变化 |
|---|---:|---:|---:|
| CPU LUT | 331 | 340 | +9 |
| CPU MUX（5 / 6） | 90（82 / 8） | 82（74 / 8） | −8 |
| CPU ALU | 11 | 11 | 0 |
| CPU LUT+MUX+ALU | 432 | 433 | +1 |
| CPU FF | 15 | 15 | 0 |
| 整机 LUT | 528 | 536 | +8 |
| 整机 MUX（5 / 6） | 148（124 / 24） | 140（116 / 24） | −8 |
| 整机 ALU | 45 | 45 | 0 |
| 整机 LUT+MUX+ALU | 721 | 721 | 0 |
| 整机 FF | 146 | 146 | 0 |
| CPU / 整机 BSRAM | 2 / 8 | 2 / 8 | 0 / 0 |
| MULTALU36X18 宏 / 物理 DSP | 2 / 1 | 2 / 1 | 0 / 0 |
| 整机 CLS | 354 | 348 | −6（−1.69%） |
| Fmax（MHz） | 33.294 | 30.568 | −2.726（−8.19%） |
| 27 MHz 建立 / 保持余量（ns） | 7.002 / 0.709 | 4.324 / 0.708 | −2.678 / −0.001 |

Tang Nano 4K，Gowin Education 1.9.11.03，布局 2、布线 2。CPU LUT、FF、ALU 取综合 XML 的 system_cpu 子树，MUX 按布线网表计数，整机取布线报告。CPU 主层 246 → 255 LUT，ExMulShift 保持 85 LUT。整机综合 527 → 535 LUT，布线后各增加 1 LUT。减少专用 MUX 的连接限制后，整机原语合计不变而布局少用 6 CLS。报告未单列 CPU 的 CLS。

建立和保持违例均为零。最紧建立路径的起点和终点与基线一致，均从上半 DSP 的 DOUT[1] 到 FazyFetch 的 heldPc[10]。频率代价来自本次布局布线，不能把它直接归到新增的字节选择 LUT。

## 筛选记录

以下目录位于实验树 build 下。只对推荐方案执行完整回归，未保留临时开关。

| 目录和试验 | CPU LUT | CPU MUX | 整机 CLS | MHz |
|---|---:|---:|---:|---:|
| base，基线重建 | 331 | 90 | 354 | 33.294 |
| tight，调整 DSP 预装字段排序 | 332 | 81 | 362 | 30.217 |
| byte，改变部分窄存储的复制位置 | 339 | 90 | 358 | 34.034 |
| exact，显式实现半字高字节选择 | 327 | 90 | 359 | 32.251 |
| sign，两位预装字段改用 FF | 329 | 90 | 354 | 33.793 |
| opcode_funct_high，14 位改用 FF | 323 | 90 | 354 | 33.166 |
| ce，JTAG 地址统一使能 | 335 | 90 | 356 | 31.739 |
| grp5，JTAG 每五位共用使能 | 332 | 90 | 360 | 34.926 |
| infer，推断字节 2/3 选择 | 340 | 82 | **348** | 30.568 |
| infer_one，再改写因子 bit 0 | 341 | 82 | 349 | 33.020 |
| infer_upper，半字另改用专用 MUX | 326 | 90 | 353 | 31.009 |

JTAG 分组试验各自已生成报告，批处理有一个子进程在报告输出后退出卡住，停止了该批处理。未采纳 JTAG 改动。直接推断 LUT6 前一级的 other 和 infer_other 两项触发 CK2068，详见 [失败记录](docs/known_failures.md)。布局选项 0 和 1 分别得到 360 和 354 CLS，最终使用原布局约束。

## 复核

在标签 `atto-v7.1.6` 的干净工作树中运行。正式构建 `build/v716_socdsp0_soc` 和实验树的 `build/v715_socdsp0_soc` 对比，RTL、顶层、CST、SDC、构建 Tcl、布线网表和位流一致（忽略创建时间）。

```powershell
$env:JAVA_TOOL_OPTIONS='-Xmx850m -XX:TieredStopAtLevel=1 -XX:ActiveProcessorCount=3'
$env:OSS_CAD_SUITE="$env:LOCALAPPDATA/oss-cad-suite"
$env:GOWIN_IDE='C:/Gowin/Gowin_V1.9.11.03_Education_x64/IDE'
./script/release_fazy/build.ps1 -Version 7.1.6 -Gowin (Get-Command gw_sh.exe).Source
$d='build/v716_socdsp0_soc'
python -B script/release_fazy/test_dsp.py --version 7.1.6
python -B tests/jtag/test_sync_ack.py $d
python -B script/release_fazy/benchmark.py $d
python -B script/release_fazy/package_atto.py --version 7.1.6
```

逐位穷举低字节选择式 256 组，并从布线网表读取 8 个 LUT3 的输入顺序及 INIT，64 组真值表均通过。Icarus 定向回归 21/21 通过，JTAG 同步应答、状态与地址边界通过。正式树日志保存在 build 下的 v716_final.log、716_dsp.log、716_jtag.log、716_bench.log 和 716_rebuild.log。

| Verilator 短测 | 周期 | 退休指令 | 每 MHz | 27 MHz 折算 | 30.568 MHz 折算 |
|---|---:|---:|---:|---:|---:|
| CoreMark | 501763 | 250881 | 1.992973 | 53.81 | 60.92 |
| Dhrystone 100 次（DMIPS） | 72427 | 36213 | 0.785828 | 21.22 | 24.02 |

两项周期和退休指令均与 V7.1.5 一致。CoreMark 为短测，未达到正式计分的 10 秒要求。未做 SDF 回标。

[GitHub Release](https://github.com/stonechs/TinyVexRiscv/releases/tag/atto-v7.1.6) 的默认版附件来自 `dist/V7.1.6/release/`。工程内 22 个文件和发布清单中的 ZIP、FS 均通过 SHA-256 核对。在 `build/v716_rebuild/` 解压工程运行 `gw_sh.exe build_gowin.tcl`，输出的 AttoV7.vo 和 AttoV7.fs 与正式构建只差创建时间。未上板验证。

# Atto V7.1.5 默认版加载写回选择器优化

2026-12-29。从正式标签 `atto-v7.1.4`（`b40ed41135e3090d8ff6e121cecee69d19757ad9`）建立 `exp/atto-v714-cls` 分支，在 `experiments/atto-v714-cls/` 独立构建。只修改 CPU 的 `FazyDBus`，沿用原寄存器堆、指令和数据 RAM、DSP、SoC 和约束。正式分支 `atto` 合入实验提交 `31601dfb`，本地标签 `atto-v7.1.5`，交付目录 `dist/V7.1.5/`。

## 结果

目标是在保持两拍执行和 27 MHz 时序的前提下降低 CLS。布局布线只给出整机 CLS，本轮 CPU 改动使整机从 357 降至 354 CLS（−0.84%）。同时 Fmax 提高 4.521 MHz（+15.7%）。原语总数有所增加。

| 资源 | V7.1.4 | V7.1.5 | 变化 |
|---|---:|---:|---:|
| CPU LUT | 319 | 331 | +12 |
| CPU MUX（5 / 6） | 98（90 / 8） | 90（82 / 8） | −8 |
| CPU ALU | 11 | 11 | 0 |
| CPU LUT+MUX+ALU | 428 | 432 | +4 |
| CPU FF | 15 | 15 | 0 |
| 整机 LUT | 512 | 528 | +16 |
| 整机 MUX（5 / 6） | 156（132 / 24） | 148（124 / 24） | −8 |
| 整机 ALU | 45 | 45 | 0 |
| 整机 LUT+MUX+ALU | 713 | 721 | +8 |
| 整机 FF | 146 | 146 | 0 |
| CPU / 整机 BSRAM | 2 / 8 | 2 / 8 | 0 / 0 |
| MULTALU36X18 宏 / 物理 DSP | 2 / 1 | 2 / 1 | 0 / 0 |
| 整机 CLS | 357 | 354 | −3 |
| Fmax（MHz） | 28.773 | 33.294 | +4.521 |
| 27 MHz 建立 / 保持余量（ns） | 2.283 / 0.708 | 7.002 / 0.709 | +4.719 / +0.001 |

目标为 Tang Nano 4K，Gowin Education 1.9.11.03，布局 2、布线 2。CPU 的 LUT、FF 和 ALU 来自综合 XML 的 system_cpu 子树，整机资源来自布线报告，MUX 按布线网表实例统计。CPU 主层增加 8 LUT，ExMulShift 层增加 4 LUT，CPU 外增加 4 LUT。CPU 外的 MUX 保持 58。最终版建立和保持违例均为零，最紧建立路径从上半 DSP 的 DOUT[1] 经 EX 译码、ALU 逻辑和跳转判断到 PC 进位链及 heldPc[10]。布局改变会影响写回以外的路径，频率差为本次布线实测。

## 设计与筛选

- 写回 [15:8] 原来连续使用两个 MUX2_LUT5。现在由普通逻辑选择读数的字节 1 或 3，仅在最后一级用专用 MUX 选择 RAM 或 DSP 写回。保持地址低两位等于 2 时选字节 3 的原有条件。
- 写回 [7:0] 原来将 DSP 与字节 0 配对，现在与字节 1 配对。非加载仍取 DSP，加载时按字节地址 0 至 3 选择原数据。无新增寄存器或控制状态。
- 下表列出实验树 `build/` 内的代表性筛选目录。选取最小 CLS，在同面积时优先较高的 Fmax。仅最终推荐方案做完整回归。临时筛选开关未保留在正式源码内。

| 目录和试验 | CPU LUT | CPU MUX | 整机 CLS | MHz |
|---|---:|---:|---:|---:|
| base，V7.1.4 | 319 | 98 | 357 | 28.773 |
| priority，DSP 反馈优先取低积 | 323 | 101 | 366 | 30.681 |
| mask，DSP 反馈分路选通 | 337 | 96 | 370 | 32.370 |
| cin，顺序 PC 增量移到 CIN | 320 | 98 | 365 | 31.284 |
| mid，去掉写回低字节的 MUX6 | 328 | 90 | 362 | 33.030 |
| upper，写回高字节的末级改为普通逻辑 | 328 | 90 | 371 | 27.758 |
| odd，仅将 DSP 与字节 1 配对 | 319 | 98 | 357 | 29.134 |
| half，仅改变半字路径的首级选择 | 331 | 90 | 354 | 32.834 |
| half_cin，半字选择加 PC 进位 | 327 | 90 | 355 | 32.533 |
| half_odd，半字首级选择并重排低字节 | 331 | 90 | 354 | 33.294 |

## 构建和复核

在 V7.1.5 的干净工作树中执行，输出在 `build/v715_socdsp0_soc/`。

```powershell
$env:JAVA_TOOL_OPTIONS='-Xmx850m -XX:TieredStopAtLevel=1 -XX:ActiveProcessorCount=3'
$env:OSS_CAD_SUITE="$env:LOCALAPPDATA/oss-cad-suite"
$env:GOWIN_IDE='C:/Gowin/Gowin_V1.9.11.03_Education_x64/IDE'
./script/release_fazy/build.ps1 -Version 7.1.5 -Gowin (Get-Command gw_sh.exe).Source
$d='build/v715_socdsp0_soc'
python -B script/release_fazy/test_dsp.py --version 7.1.5
python -B tests/jtag/test_sync_ack.py $d
python -B script/release_fazy/benchmark.py $d
python -B script/release_fazy/package_atto.py --version 7.1.5
```

实验树的 base 与 V7.1.4 正式版网表和位流仅创建时间不同。V7.1.5 与 V7.1.4 的顶层、CST、SDC、构建 Tcl、RF 初始化映像和固件均逐字节一致。最终版把低字节控制条件提到循环外共享，和筛选版 half_odd 的网表有内部网络名称差异，两者位流仅创建时间不同。

写回低两字节的选择式做了 1024 组逐位布尔组合核对，涵盖四个字节输入、两路普通写回位、加载、字节宽度标志及地址低两位。Icarus 定向回归 21/21 通过，包含 3328 项地址与暂停检查、208 项延迟加载与符号扩展检查。JTAG 同步应答、状态和地址边界通过。

| Verilator 短测 | 周期 | 退休指令 | 每 MHz | 27 MHz 折算 | 33.294 MHz 折算 |
|---|---:|---:|---:|---:|---:|
| CoreMark | 501763 | 250881 | 1.992973 | 53.81 | 66.35 |
| Dhrystone 100 次（DMIPS） | 72427 | 36213 | 0.785828 | 21.22 | 26.16 |

周期、退休指令数和 EX 有效周期与 V7.1.4 一致。CoreMark 为短测，未达到正式计分的 10 秒要求。未做实板验证或 SDF 回标。

正式构建的 MuraxJtag.v 与实验树 `build/v714_socdsp0_soc/` 的最终版本逐字节一致。工程 22 项、附件 2 项 SHA-256 校验通过，ZIP 内 23 个文件与交付目录一致。解压到 `build/v715_rebuild/` 执行 `gw_sh.exe build_gowin.tcl`，正式构建、实验版和解压重建的布线网表及位流仅创建时间不同。

# Atto V7.1.4 默认版 CPU 选择器优化

2026-12-29，实验分支 `exp/atto-v713-cls`，从 `atto` 的 `873337114331e8220ffff40ad6d3674d0f56f407` 建立。实验树在 `experiments/atto-v713-cls/`，独立构建。仅修改 CPU 数据通路，未改变寄存器堆、存储器、SoC、板级约束和跑分固件。保留两拍执行、暂停协议和现有物理 DSP 配置。正式分支 `atto` 合入实验提交 `8ebbb6e8`，本地标签 `atto-v7.1.4`，交付目录 `dist/V7.1.4/`。

## 默认版实测

Tang Nano 4K，Gowin Education 1.9.11.03，布局和布线均为 2。基线由本树重新生成，位流和布线网表与正式版仅创建时间不同。整机 CLS 从 377 降至 357，减少 5.31%。工具的布局报告只列整机 CLS，不能将 20 CLS 直接归为 CPU 独占资源。

| 资源 | 基线 | 实验 | 变化 |
|---|---:|---:|---:|
| CPU LUT | 298 | 319 | +21 |
| CPU MUX（5 / 6） | 144（117 / 27） | 98（90 / 8） | −46 |
| CPU ALU | 11 | 11 | 0 |
| CPU LUT+MUX+ALU | 453 | 428 | −25 |
| CPU FF | 15 | 15 | 0 |
| 整机 LUT | 495 | 512 | +17 |
| 整机 MUX（5 / 6） | 202（159 / 43） | 156（132 / 24） | −46 |
| 整机 ALU | 45 | 45 | 0 |
| 整机 LUT+MUX+ALU | 742 | 713 | −29 |
| 整机 FF | 146 | 146 | 0 |
| CPU / 整机 BSRAM | 2 / 8 | 2 / 8 | 0 / 0 |
| MULTALU36X18 宏 / 物理 DSP | 2 / 1 | 2 / 1 | 0 / 0 |
| 整机 CLS | 377 | 357 | −20 |
| Fmax（MHz） | 31.051 | 28.773 | −2.278 |
| 27 MHz 建立 / 保持余量（ns） | 4.833 / 0.708 | 2.283 / 0.708 | −2.550 / 0 |

CPU LUT、FF、ALU 来自综合 `MuraxV4_syn_rsc.xml` 的 `system_cpu` 子树，整机取布线报告，MUX 按 `MuraxV4.vo` 中的实例统计。三项相加只用于比较原语数。CPU 主层从 236 增至 238 LUT，ExMulShift 从 62 增至 81 LUT。CPU 主层 MUX 从 114 降至 96，ExMulShift 从 30 降至 2，CPU 外始终为 58。综合与布局会跨层优化，单项差值不作简单相加。最终版建立和保持违例均为零，最紧建立路径由上半 DSP 的 DOUT[3] 经 EX 译码、移位因子、下半 DSP、转移判断和 PC 进位链到 heldPc[10]。单次布局的频率变化不代表多种子平均结果。

## 设计与对照

- 加数 [10:2] 原来分别在普通操作数和逻辑结果上选择 PC，再二选一。现在每位先用一个 MUX5 选运算结果，最后统一选择 PC。JAL、JALR、AUIPC 的 PC 来源和其他运算的选择条件保持不变。
- 上半 DSP 的 C[48:39] 原先强制使用两级专用 MUX。原式中只有 EX 且取低积时，选择器才会选中低积支路，此时该支路必取下半 DSP 的 DOUT[10:1]。去掉不可达的乘移因子输入，由普通逻辑在 Decode 预装、EX 低积和 EX 高积的符号扩展之间选择。预装仍为 24 位，CE 和暂停保持不变。
- 相同参数下比较 CPU 的不同写法。下表目录位于实验树的 `build/`。仅最终版完成全部回归，其他候选为综合与布线筛选。

| 目录与试验 | CPU LUT | CPU MUX | CPU FF | 整机 CLS | MHz |
|---|---:|---:|---:|---:|---:|
| baseline，V7.1.3 | 298 | 144 | 15 | 377 | 31.051 |
| pcA，PC[10:3] 移到 A 侧 | 309 | 128 | 15 | 380 | 33.125 |
| ctrl，控制字段独立寄存 | 304 | 144 | 22 | 378 | 32.416 |
| high，指令高 7 位独立寄存 | 290 | 144 | 22 | 381 | 32.451 |
| ff14，两组共 14 位独立寄存 | 291 | 144 | 29 | 379 | 29.615 |
| post，只后选 PC | 307 | 126 | 15 | 371 | 33.591 |
| fbi，只简化 DSP 反馈 | 311 | 116 | 15 | 374 | 32.304 |
| loi，普通操作数先选 PC，再选逻辑结果，配合简化反馈 | 319 | 98 | 15 | 363 | 31.867 |
| pfbi，后选 PC 并简化反馈 | 319 | 98 | 15 | 357 | 28.773 |

按 27 MHz 下最小 CLS 选择 pfbi。若希望保留 31 MHz，loi 是值得单独验证的候选。对应 PC 表达式为 `Cells.wide(Mux(pc, input(PC)(i), b(i)), alt, invertOrLogic && !pc)`。两者 CPU 原语数相同，整机 CLS 和频率均有差异。

## 构建与验证

从 V7.1.4 源码在干净工作树中运行下列命令。实验树内的 V7.1.3 基线为 `build/baseline`。正式版 `build/v714_socdsp0_soc` 与实验树的 `build/v713_socdsp0_soc` 生成 RTL 逐字节一致，布线网表和位流与实验版及筛选目录 `build/pfbi` 仅创建时间不同。

```powershell
$env:JAVA_TOOL_OPTIONS='-XX:TieredStopAtLevel=1 -XX:ActiveProcessorCount=3'
$env:OSS_CAD_SUITE="$env:LOCALAPPDATA/oss-cad-suite"
$env:GOWIN_IDE='C:/Gowin/Gowin_V1.9.11.03_Education_x64/IDE'
./script/release_fazy/build.ps1 -Version 7.1.4 -Gowin (Get-Command gw_sh.exe).Source
$d='build/v714_socdsp0_soc'
python -B script/release_fazy/test_dsp.py --version 7.1.4
python -B tests/jtag/test_sync_ack.py $d
python -B script/release_fazy/benchmark.py $d
python -B script/release_fazy/package_atto.py --version 7.1.4
```

Icarus 定向回归 21/21 通过，包含 224 项预装保持和 107520 项 DSP 时钟与 CE 检查，覆盖两拍发射、EX/MEM 暂停、地址和写回、乘移及共享运算。JTAG 丢弃帧期间的同步 ACK、USER2 状态与 USER1 地址边界通过。脚本默认安装路径在本机已失效，上述进程环境变量指向已安装工具，未改系统配置。

| Verilator 短测 | 周期 | 退休指令 | 每 MHz | 27 MHz 折算 | 28.773 MHz 折算 |
|---|---:|---:|---:|---:|---:|
| CoreMark | 501763 | 250881 | 1.992973 | 53.81 | 57.34 |
| Dhrystone 100 次（DMIPS） | 72427 | 36213 | 0.785828 | 21.22 | 22.61 |

两项的周期和退休数均与 V7.1.3 相同。CoreMark 为短测，未达到正式计分的 10 秒要求。未做实板验证或 SDF 回标。工程 22 项和附件 2 项 SHA-256 校验通过，ZIP 的 23 个文件与工程目录一致。解压到 `build/v714_rebuild/` 后执行 `gw_sh.exe build_gowin.tcl`，重建的 AttoV7.vo 和 AttoV7.fs 与正式版仅创建时间不同。

# Atto V7.1.3 默认版乘移因子与 DSP 预装优化

2026-12-28，正式分支 `atto` 在 V7.1.2（`2b26a057`）上合入 `exp/atto-v712-factor`（`deba47d7`）。本地标签 `atto-v7.1.3`，交付目录 `dist/V7.1.3/`。

## 默认版测量

Tang Nano 4K，Gowin Education 1.9.11.03，布局 2 和布线 2。两版的板级顶层、CST、SDC、构建 Tcl 及跑分固件逐字节一致。两版报告分别位于 `build/v712_socdsp0_soc/impl/` 和 `build/v713_socdsp0_soc/impl/`。CPU 的 LUT、ALU、FF 取综合 XML 的 system_cpu 子树，整机取布线报告，MUX 按布线网表实例计数。三项合计仅用于原语计数，实际装箱看 CLS。

| 项目 | V7.1.2 | V7.1.3 | 变化 |
|---|---:|---:|---:|
| CPU LUT | 306 | 298 | −8（−2.61%） |
| CPU MUX（5 / 6） | 149（122 / 27） | 144（117 / 27） | −5 |
| CPU ALU | 11 | 11 | 0 |
| CPU LUT+MUX+ALU | 466 | 453 | −13 |
| CPU FF | 15 | 15 | 0 |
| 整机 LUT | 502 | 495 | −7 |
| 整机 MUX（5 / 6） | 207（164 / 43） | 202（159 / 43） | −5 |
| 整机 ALU | 45 | 45 | 0 |
| 整机 LUT+MUX+ALU | 754 | 742 | −12 |
| 整机 FF | 146 | 146 | 0 |
| CPU / 整机 BSRAM | 2 / 8 | 2 / 8 | 0 / 0 |
| MULTALU36X18 宏 / 物理 DSP 块 | 2 / 1 | 2 / 1 | 0 / 0 |
| 整机 CLS | 378 | 377 | −1 |
| Fmax MHz | 31.251 | 31.051 | −0.200 |
| 27 MHz 建立 / 保持余量 ns | 5.038 / 0.708 | 4.833 / 0.708 | −0.205 / 0 |

CPU 主层从 238 降至 236 LUT，乘移子模块从 68 降至 62 LUT。CPU 外增加 1 LUT。CPU 的 LUT4 / LUT3 / LUT2 / LUT1 从 201 / 91 / 13 / 1 变为 233 / 46 / 18 / 1。两版均无建立和保持违例。最差建立路径从 RF 经移位因子、下半 DSP 和计时器控制到计数器。

## 方案与生命周期

- 移位量按四位一组译码。右移对移位量取负时，先计算低两位向组号传播的借位，再供三个高位共用。左移保持原组号，零移位仍选低结果。移位列继续兼顾存数，DSP 预装期间上半乘数保持为零。
- S/B 从指令 [11:7] 取低字段，I/J/U 从 [24:20] 取低字段，寄存器运算由 RF 提供操作数。在 Decode 二选一后，实际预装宽度从 29 位减至 24 位。保留 29 位逻辑接口供译码使用，共用字段用连线还原。完整 EX 指令跟踪仍从保持中的指令 RAM 获取原始字段。
- 预装的 24 位包括 7 位指令高位、5 位低字段、5 位 RF 第二口地址、3 位 funct3 和 4 位压缩操作码。两组 5 位经已有的高位选择器送入上半 DSP 的 C[48:39]，其余 14 位从 C[23:17] 和 C[6:0] 进入。原 C[16:7] 直接接反馈。EX 选择运算反馈，暂停时保持 CE，MEM 写回与下一条预装的边沿不变。未占用额外 RF 地址，未增加 DSP 或流水级。
- 本次优化没有改变乘积高低位选择的架构语义。七个直接强制 EX 指令的测试台同时给 Decode 打包器提供同一指令，直接注入其输出以模拟已发生的捕获边沿。原断言保留。另在 encoded_rf_tb 用真实 DSP 预装、暂停、放行，覆盖 S、B、I、JALR、JAL、AUIPC、LUI 共 7 × 32 种互补低字段。

## 单项对照

下列子目录均在实验树 `experiments/atto-v712-factor/build/` 下。未入选候选只用于资源和时序比较。表中数字均为默认配置，所有候选 CPU / 整机 ALU 为 11 / 45，FF 为 15 / 146。

| 目录与方案 | CPU LUT | CPU MUX | 整机 LUT | 整机 MUX | CLS | MHz |
|---|---:|---:|---:|---:|---:|---:|
| rows，显式独热分组及独立判零 | 317 | 149 | 518 | 207 | 385 | 31.536 |
| pair，分开控制高低乘数并借用因子位 0 | 319 | 149 | 515 | 207 | 387 | 32.198 |
| imm，仅压缩到 24 位并新增预装 MUX | 304 | 154 | 504 | 212 | 384 | 31.382 |
| bundle，压缩与显式独热分组 | 305 | 154 | 505 | 212 | 389 | 33.650 |
| compact，高低组选通及额外两个预装 MUX | 302 | 156 | 502 | 214 | 381 | 31.187 |
| mid10，复用高位选择器，反向选择信号 | 299 | 144 | 496 | 202 | 378 | 30.679 |
| packed，复用高位选择器及额外两个预装 MUX | 311 | 146 | 511 | 209 | 385 | 31.134 |
| midrows，复用高位选择器及强制独热译码 | 305 | 144 | 505 | 202 | 382 | 32.257 |
| anchor，改用低位因子并拆分组选通 | 310 | 144 | 510 | 207 | 382 | 30.463 |
| prefixOnly，仅共享借位 | 306 | 149 | 502 | 207 | 378 | 31.251 |
| isolate，复用高位选择器，正向选择信号，原移位译码 | 308 | 144 | 507 | 202 | 382 | 32.114 |
| prefix，正向选择信号和共享借位 | 298 | 144 | 495 | 202 | 377 | 31.051 |

单独改借位的位流与原版仅创建时间不同。与正向高位选择器组合后综合映射发生变化，不能将差值全部归因于移位译码。推荐组合已通过默认入口再次构建，实验目录 prefix 与 v712_socdsp0_soc 的网表及位流仅创建时间不同。

## 验证

Icarus 默认回归 21/21，包括新增的 224 项预装保持、3840 项移位及访存、14592 项高位源操作数、107520 项 DSP 时钟和 CE 检查。JTAG 同步 ACK、地址边界、32768 次增址和 HOLD 后读回结果 RAM 均通过。尚未上板。

V7.1.2 和 V7.1.3 的工程与发布目录分别通过 22 项和 2 项 SHA256 校验，各 ZIP 内 23 个文件与对应目录逐字节一致。将 V7.1.3 工程包解压至 `build/v713_rebuild/`，运行 `gw_sh.exe build_gowin.tcl` 并复测 JTAG 同步 ACK 与地址边界，均通过。正式构建、实验默认版和 ZIP 重建的布线网表及位流仅创建时间不同。

| Verilator 短测 | 周期 | 退休指令 | 每 MHz | 27 MHz 折算 | 31.051 MHz 折算 |
|---|---:|---:|---:|---:|---:|
| CoreMark | 501763 | 250881 | 1.992973 | 53.81 | 61.88 |
| Dhrystone 100 次（DMIPS） | 72427 | 36213 | 0.785828 | 21.22 | 24.40 |

周期和退休数与 V7.1.2 一致。CoreMark 短测未达到正式计分所需的 10 秒。按 [环境记录](docs/environment.md) 设置路径，在正式工作树根目录执行。附加 JTAG 测试命令同下方 V7.1.1 报告，将 v711 替换成 v713。

```powershell
$env:JAVA_TOOL_OPTIONS='-XX:TieredStopAtLevel=1 -XX:ActiveProcessorCount=2'
./script/release_fazy/build.ps1 -Version 7.1.3 -Gowin (Get-Command gw_sh.exe).Source
$d='build/v713_socdsp0_soc'
python -B script/release_fazy/test_dsp.py --version 7.1.3
python -B tests/jtag/test_sync_ack.py $d
python -B script/release_fazy/benchmark.py $d
python -B script/release_fazy/package_atto.py --version 7.1.3
```

---

# Atto V7.1.2 默认版 CPU LUT 优化

2026-12-28，正式分支 `atto` 从 V7.1.1（`c5dbd161`）合入 `28699e8d`，本地标签 `atto-v7.1.2`。默认版交付目录为 [dist/V7.1.2](dist/V7.1.2/)，历史报告保留当时的版本号和路径。

## 结果与取舍

两次构建均使用 Tang Nano 4K、Gowin Education 1.9.11.03、27 MHz、布局 2 和布线 2。两版分别取正式工作树的 `build/v711_socdsp0_soc/` 和 `build/v712_socdsp0_soc/`。CPU 统计综合 XML 中的 `system_cpu` 子树，整机取布线报告，MUX 取布线网表实例。三项合计只计原语数量，实际占用看 CLS。

| 指标 | V7.1.1 | V7.1.2 | 变化 |
|---|---:|---:|---:|
| CPU LUT | 311 | 306 | −5（−1.61%） |
| CPU MUX（5 / 6） | 144（117 / 27） | 149（122 / 27） | +5 |
| CPU ALU | 11 | 11 | 0 |
| CPU LUT+MUX+ALU | 466 | 466 | 0 |
| CPU FF | 15 | 15 | 0 |
| 整机 LUT | 503 | 502 | −1 |
| 整机 MUX（5 / 6） | 202（159 / 43） | 207（164 / 43） | +5 |
| 整机 ALU | 45 | 45 | 0 |
| 整机 LUT+MUX+ALU | 750 | 754 | +4 |
| 整机 FF | 146 | 146 | 0 |
| CPU / 整机 BSRAM | 2 / 8 | 2 / 8 | 0 / 0 |
| MULTALU36X18 宏 / 物理 DSP 块 | 2 / 1 | 2 / 1 | 0 / 0 |
| 整机 CLS | 382 | 378 | −4（−1.05%） |
| Fmax MHz | 31.139 | 31.251 | +0.112 |
| 建立 / 保持余量 ns | 4.923 / 0.558 | 5.038 / 0.708 | +0.115 / +0.150 |

`execute_FazyMul_unit` 从 73 降到 68 LUT，CPU 其余部分保持 238 LUT。布线网表中 `FazyRegFile_second[4:0]` 同时驱动 SDPB 读地址和 5 个 MUX2_LUT5。CPU 外的映射增加了 4 LUT。两次构建的建立与保持违例端点均为 0。

## 数据生命周期

- Decode 按指令位 2 选择 RF 第二口地址。LUI、AUIPC 的该位均为 1，恰好选出指令 [19:15]。这 5 个已有的地址 LUT 通过专用 MUX2_LUT5 同时驱动上半 DSP 的 C[16:12]，省去原先 5 个独立的预装选择 LUT。寄存器堆仍只访问原有架构地址。
- EX 从 DSP 暂存值取 U 型立即数。其他指令的这 5 位可能是 rs2 的地址，因而用保持中的指令 RAM 输出还原 EX 跟踪字段。正常数据运算仍由 DSP 的寄存输出驱动。EX 暂停时 CE 保持，放行时选择运算反馈，MEM 沿用原写回路径。乘法、移位与加法继续使用原有 DSP 配置和两拍调度。

### 其他候选

以下仅用于筛选，未对淘汰方案逐一运行完整回归。

| 方案 | CPU LUT | CPU MUX | 整机 CLS | Fmax MHz | 取舍 |
|---|---:|---:|---:|---:|---|
| 直接读取指令 RAM 的 [11:7] | 305 | 149 | 388 | 23.263 | 建立时间违例 47 个端点 |
| 第一读口单独改用同步清零 | 309 | 144 | 388 | 31.044 | 整机增至 508 LUT |
| 合并低 5 位立即数、读口清零与写回译码优化 | 303 | 154 | 386 | 30.343 | CPU 三项合计 468，整机面积增加 |
| 读口清零与第 6 个专用预装 MUX | 308 | 150 | 390 | 33.669 | 频率较高，整机面积增加 |

## 验证与复现

按[环境记录](docs/environment.md)配置工具，在 `atto-v7.1.2` 的工作树执行以下命令。完整 JTAG 验证沿用下方 V7.1.1 的命令，将其中的 `v711` 替换为 `v712`。

```powershell
./script/release_fazy/build.ps1 -Version 7.1.2 -Gowin (Get-Command gw_sh.exe).Source
python -B script/release_fazy/test_dsp.py --version 7.1.2
python -B script/release_fazy/benchmark.py build/v712_socdsp0_soc
python -B tests/jtag/test_sync_ack.py build/v712_socdsp0_soc
python -B script/release_fazy/package_atto.py --version 7.1.2
```

| Verilator 短测 | 周期 | 退休指令 | 每 MHz | 27 MHz 折算 | 31.251 MHz 折算 |
|---|---:|---:|---:|---:|---:|
| CoreMark | 501763 | 250881 | 1.992973 | 53.81 | 62.28 |
| Dhrystone 100 次（DMIPS） | 72427 | 36213 | 0.785828 | 21.22 | 24.56 |

两项周期数及退休指令数都与 V7.1.1 一致。CoreMark 短测未满足正式计分的 10 秒要求。JTAG 同步 ACK、地址边界、32768 次增址和 HOLD 后结果 RAM 读回仿真通过。未上板。

Icarus 定向回归 21/21 通过。其中 `upper_src_tb` 通过 14592 组检查，新增的 32 组让 [24:20] 与 [19:15] 逐位互补，覆盖全部 5 位取值。每组将 LUI 在 EX 多保持一拍，检查暂停时指令和放行后的结果。

V7.1.1 和 V7.1.2 的 SHA256 清单各覆盖 22 个工程文件和 2 个发布文件，均通过。两版 ZIP 的 23 个条目均与各自工程一致。在 `build/v712_rebuild/` 解压新包后运行 `gw_sh.exe build_gowin.tcl`，复现了表中所有资源和时序数据，JTAG 同步 ACK 和地址边界检查通过。对比实验、正式构建和 ZIP 重建三份结果，RTL、约束和固件一致，布线网表及位流仅创建时间不同。

---

# Atto V7.1.1 · 两拍执行和下降沿取指

2026-12-28，正式分支 `atto` 从 V7.1.0（`0cbd81f6`）合入 `9905d216`，包含串行执行、DSP 暂存与指令 RAM 下降沿读取。三次实验提交合入一次，版本号递增一次，本地标签 `atto-v7.1.1`。以下仅统计默认配置。历史实验沿用当时的构建目录，正式版输出为 `build/v711_socdsp0_soc/`。

## 正式版本资源对比

Tang Nano 4K，Gowin Education 1.9.11.03，27 MHz，布局 2、布线 2。CPU 的 LUT、FF 和 ALU 取综合 XML 中的 system_cpu 子树。整机取布线报告，MUX 按布线网表的 MUX2_LUT5 和 MUX2_LUT6 实例计数。逻辑数量合计与物理 CLS 分开统计。

| 指标 | V7.1.0 | V7.1.1 | 变化 |
|---|---:|---:|---:|
| CPU LUT | 310 | 311 | +1 |
| CPU MUX（5 / 6） | 184（147 / 37） | 144（117 / 27） | −40 |
| CPU ALU | 11 | 11 | 0 |
| CPU LUT+MUX+ALU | 505 | 466 | −39 |
| CPU FF | 55 | 15 | −40 |
| 整机 LUT | 503 | 503 | 0 |
| 整机 MUX（5 / 6） | 242（189 / 53） | 202（159 / 43） | −40 |
| 整机 ALU | 45 | 45 | 0 |
| 整机 LUT+MUX+ALU | 790 | 750 | −40 |
| 整机 FF | 185 | 146 | −39 |
| CPU / 整机 BSRAM | 2 / 8 | 2 / 8 | 0 / 0 |
| MULTALU36X18 宏 / 物理 DSP 块 | 2 / 1 | 2 / 1 | 0 / 0 |
| 整机 CLS | 418 | 382 | −36 |
| Fmax MHz | 29.431 | 31.139 | +1.708 |
| 建立 / 保持余量 ns | 3.060 / 0.411 | 4.923 / 0.558 | +1.863 / +0.147 |

CPU 的 15 个 FF 包括 PC 字地址 11 位、EX 和 MEM 有效位各 1 位、加载标志和结果选择位各 1 位。SoC 在指令 RAM 接口保留 1 位下降沿响应有效标志。两个乘加宏的配置以及 CST、SDC 与基线一致。建立和保持违例端点均为零。

## 性能与验证

| Verilator 短测 | V7.1.0 周期 | V7.1.1 周期 | 退休指令 | 每 MHz | 27 MHz | Fmax | 同频变化 |
|---|---:|---:|---:|---:|---:|---:|---:|
| CoreMark | 345058 | 501763 | 250881 | 1.992973 | 53.81 | 62.06 | −31.23% |
| Dhrystone 100 次（DMIPS） | 47816 | 72427 | 36213 | 0.785828 | 21.22 | 24.47 | −33.98% |

相对 V7.1.0，EX 与 MEM 不再重叠，两个计数窗口均为每条指令两拍加一拍。得分按频率折算，CoreMark 短测不满足正式计分的 10 秒要求。尚未上板，未推送。

- Icarus 定向回归 21/21 通过，覆盖 EX/MEM 互斥、两拍间隔、访存停顿、写回、PC 回绕、DSP 时钟与使能。两项跑分都逐拍核对指令 RAM 输出和读使能。
- JTAG 同步 ACK、地址边界、32768 次增址和 HOLD 后结果 RAM 读回均通过。正式生成的 RTL、工程、固件和基准结果与实验版一致，网表和位流仅创建时间有差异。
- 按 [README](README.md#构建与测试) 构建和打包。两版交付目录各 22 个工程文件和 2 个发布文件的 SHA256 均通过。解压 `dist/V7.1.1/release/AttoV7.1.1.zip` 至 `build/v711_rebuild/`，执行 `gw_sh.exe build_gowin.tcl` 后资源、时序复现，网表和位流仅创建时间不同。重建工程通过 JTAG 同步 ACK 和地址边界测试。

附加 JTAG 验证在工作树根目录运行。

```powershell
$env:PATH="$env:OSS_CAD_SUITE/bin;$env:OSS_CAD_SUITE/lib;$env:PATH"
iverilog -g2012 -s loader_increment_tb -o build/v711-inc.vvp src/board/tangnano4k/rtl/jtag_user1_word_loader_ram.v tests/jtag/v5030_loader_increment_tb.v
vvp build/v711-inc.vvp
$tb=(Resolve-Path tests/jtag/murax_jtag_status8_tb.v).Path
$top='jtag_user1_word_loader_sync_tb'
Push-Location build/v711_socdsp0_soc
iverilog -g2012 -DSYNTHESIS -DAREA_DSP_REG -DFAZY_NO_BOUNDS -DJTAG_ACK_DURING_DROP -s $top -P "$top.USER2_SCAN_WIDTH=8" -P "$top.USER2_SYS_SYNC=1" -P "$top.RAM_RESULTS=1" -o jtag1.vvp MuraxJtag.v "$env:GOWIN_IDE/simlib/gw1n/prim_sim.v" rtl/jtag_user1_word_loader_ram.v rtl/jtag_user1_word_loader_sync_ip.v $tb
vvp jtag1.vvp
Pop-Location
```

---

# Atto 指令 BSRAM 下降沿取指 · 2026-12-28

实验分支 `exp/atto-v710-iram`，基线 `exp/atto-v710-serial` 的 `655c4191`。仅验证默认配置，未合入、打标签、上板或推送。实验树独立生成所有构建产物。复建时使用 V7.1.0 的构建参数。

## 指令生命周期

目标是让指令 RAM 的 DO 在 EX 至 MEM 写回期间保持不变，删去独立的指令和 PC 反推 FF。每条普通指令仍占 EX 和 MEM 各一拍。

| 边沿 | 硬件动作 |
|---|---|
| 进入 EX 的上升沿 | 寄存器堆读取操作数。上半 DSP 的 A 为 0，C 低 29 位接收指令 31 至 7 位及 4 位主操作码 |
| EX 下降沿 | 关闭取指 CE，BSRAM DO 保持。EX 由 DSP 提供指令 |
| EX 完成的上升沿 | PC 寄存器更新为顺序或跳转目标，DSP 用运算结果替换指令。记录是否等待加载响应 |
| MEM 完成的下降沿 | 寄存器堆使用旧 DO 的目的地址、写使能和加载格式写回，同时指令 RAM 读取下一个 PC。沿后 DO 才切换 |
| 下一上升沿 | 用保留的加载标志决定当前 MEM 退休，下一条指令进入 EX |

EX 命令被拒时保持 PC、操作数和 DSP。等待加载响应时保持 RAM 输出和运算结果，收到响应再写回与取指。加载器在 CPU 保持复位时复用同一下降沿端口。指令 RAM 的四个 SP 和寄存器堆两个 SDPB 的写时钟共用布线网表中的 sys_clk 反相网络。

**FF 变化**。CPU 取消指令 12 位、PC 奇偶 1 位、取指控制 2 位，增加 MEM 加载 1 位。剩余 15 位为字地址 PC 11 位、EX 与 MEM 有效位各 1 位、加载标志 1 位和结果高低选择 1 位。SoC 另有 1 位下降沿取指响应有效标志，故整机共省 13 FF。没有使用寄存器堆空闲地址。两个 MULTALU36X18 仍位于同一个物理 DSP 的 A、B 两半，参数与基线逐项一致。

## 默认配置测量

Tang Nano 4K，Gowin Education 1.9.11.03，27 MHz，布局 2、布线 2。CPU 的 LUT、FF 和 ALU 取综合 XML 的 system_cpu 子树，整机取布线报告，MUX 取布线网表的 MUX2_LUT5 与 MUX2_LUT6，括号内分列。三项合计用于逻辑数量比较，物理占用看 CLS。

| 资源 | 串行基线 | DO 直连 EX | DO 保持至写回，DSP 供 EX | 最终变化 |
|---|---:|---:|---:|---:|
| CPU LUT | 312 | 297 | 311 | −1 |
| CPU MUX | 174（137/37） | 144（117/27） | 144（117/27） | −30 |
| CPU ALU | 11 | 11 | 11 | 0 |
| CPU LUT+MUX+ALU | 497 | 452 | 466 | −31 |
| CPU FF | 29 | 15 | 15 | −14 |
| 整机 LUT | 504 | 498 | 503 | −1 |
| 整机 MUX | 232（179/53） | 202（159/43） | 202（159/43） | −30 |
| 整机 ALU | 45 | 45 | 45 | 0 |
| 整机 LUT+MUX+ALU | 781 | 745 | 750 | −31 |
| 整机 FF | 159 | 146 | 146 | −13 |
| CPU / 整机 BSRAM | 2 / 8 | 2 / 8 | 2 / 8 | 0 / 0 |
| CLS | 407 | 384 | 382 | −25 |
| Fmax MHz | 28.922 | 16.869 | 31.139 | +2.217 |
| 建立 / 保持余量 ns | 2.462 / 0.709 | −11.122 / 0.709 | 4.923 / 0.558 | +2.461 / −0.151 |

在 `build/do1` 中将 DO 直连 EX 后，指令 RAM 到 PC 的组合路径穿过下半 DSP，只剩半个周期，出现 184 个建立违例端点。该方案淘汰。最终设计把原有 DSP 预装载从 17 位扩至 29 位，供 EX 整拍使用，MEM 仍直接取 DO。CST 和 SDC 与基线逐字节一致，未增加多周期或假路径。最终建立、保持违例端点均为零。独立重建 `build/do2` 与 `build/v710_socdsp0_soc` 的生成 RTL 哈希一致，资源与时序报告相同。

## 验证与跑分

| Verilator 短测 | 基线周期 | 当前周期 | 退休指令 | 每 MHz | 27 MHz | Fmax | 同频增幅 |
|---|---:|---:|---:|---:|---:|---:|---:|
| CoreMark | 533376 | 501763 | 250881 | 1.992973 | 53.81 | 62.06 | 6.30% |
| Dhrystone 100 次（DMIPS） | 77528 | 72427 | 36213 | 0.785828 | 21.22 | 24.47 | 7.04% |

两项计数窗口均为退休指令数的两倍加一拍。跳转在 EX 完成时直接选择下一 PC，无需先读出再冲刷顺序指令。仿真分数按频率折算，CoreMark 短测未满 10 秒。未做带延迟仿真或实板测试。

两项跑分均逐拍检查实际指令 RAM 输出、读使能和 EX/MEM 互斥。另用 Icarus 四态仿真检查 Dhrystone 启动后的前 512 条退休指令，含 126 次跳转，EX 和写回沿的 DO 各匹配 512 次。JTAG 同步 ACK、读写边界、32768 次增址和 HOLD 后结果 RAM 读回通过。加载器激励改为在上升沿后驱动，避开与指令 RAM 下降沿采样竞争。单元测试在 EX 即检查写使能和 JALR 基址，运算结果替换 DSP 中的指令后再核对结果。

Icarus 21/21 项定向回归通过。PC 检查 2996 次，含 51 次保持、96 次跳转、1 次回绕和 48 次加载。访存命令累计等待 8 拍、MEM 等待 5 拍，互斥和两拍间隔断言通过。另通过 208 项延迟加载、8192 项写回控制、107520 项 DSP 时钟及使能、18496 项共享加法及地址检查。

## 复现与归档

在本实验工作树配置[工具链](docs/environment.md) 后执行下列命令。JTAG 增址和 RAM 结果读回沿用下方 V7.1.0 记录的命令。实验未执行发布打包。

```powershell
./script/release_fazy/build.ps1 -Version 7.1.0 -Gowin (Get-Command gw_sh.exe).Source
$d = 'build/v710_socdsp0_soc'
python -B script/release_fazy/test_dsp.py --version 7.1.0
python -B tests/jtag/test_sync_ack.py $d
python -B script/release_fazy/benchmark.py $d
```

保留最终网表、时序、位流和跑分于 `build/v710_socdsp0_soc/`，定向回归日志为 `build/final-regression.log`，四态探针记录为 `build/v710_socdsp0_soc/bench/probe_do.log`。使用 `git log -1 -- EXPERIMENT.md` 查询归档提交。以下为历史记录。

---

# Atto 串行 EX/MEM 与指令 FF 裁剪 · 2026-12-28

本地实验分支 `exp/atto-v710-serial`，基线 `atto-v7.1.0`（`0cbd81f6`），只构建默认配置。实验工作树独立生成 RTL 和位流，未复制已有 build，未合入或发布。

## 时序与寄存器

| 时钟周期 | EX | MEM | Decode 的动作 |
|---|---|---|---|
| 1 | n | 空 | 保持 n+1 |
| 2 | 空 | n | 若 MEM 完成，下降沿写回，上升沿读下一对源寄存器并接收 n+1 |
| 3 | n+1 | 空 | 保持 n+2 |
| 4 | 空 | n+1 | 若 MEM 完成，接收 n+2 |

- EX 有效即阻塞 Decode，删除 EX 的两个源标签与 MEM 目的标签的比较。访存命令未获接收时留在 EX，加载等响应时留在 MEM。跳转冲刷和取指断流仍可能增加周期。
- 两级共用低位指令和写回控制，省目的标签 5 FF、访存格式 3 FF、待响应标志 1 FF。沿用 V7.1.0 的 PC 奇偶位反推。同步寄存器堆保持 32 个地址，停顿时关闭读使能。
- 沿用 V7.0.13 的分时复用思路。在 EX 空闲且可接收新指令时，令上半乘加器 A 为零，将指令位 31 至 15 送入 C 的低 17 位。EX 使用上半输出中的这 17 位，离开 EX 时替换为计算结果。停顿时关闭 CE。MEM 只需低位字段。供退休跟踪的高位副本在默认网表中被裁掉。
- 两个 MULTALU36X18 与 Fazy V5.0.36 基线的参数逐项一致。下半 PIPE_REG 为 0，上半 PIPE_REG 和 CREG 为 1，两者 OUT_REG 均为 0。约束仍为 DSP_R19[3] 的 A、B 两半，共一个物理 DSP。
- 布线网表的 29 个 CPU FF 包括取指 PC 11、取指控制 2、PC 奇偶 1、指令 12、EX/MEM 有效位 2 和 DSP 结果选择 1。相比 V7.1.0 共省 26 FF（47.3%），相比 V7.0.13 的 34 FF 少 5 个。

## 同配置实测

Gowin Education 1.9.11.03，Tang Nano 4K，27 MHz，布局 2、布线 2。CPU 取综合 XML 中 system_cpu 子树，整机取 PNR。各行均为单次构建，中间方案仅用于比较资源与时序。

| 方案 | CPU LUT/FF/ALU | 整机 LUT/FF/ALU | CLS | Fmax MHz | setup/hold ns |
|---|---:|---:|---:|---:|---:|
| V7.1.0 | 310/55/11 | 503/185/45 | 418 | 29.431 | 3.060/0.411 |
| 仅串行与共享控制 | 294/46/11 | 487/176/45 | 401 | 29.427 | 3.056/0.561 |
| 再暂存 15 位 | 319/31/11 | 511/161/45 | 402 | 28.873 | 2.404/0.565 |
| 暂存 17 位，直接门控 A | 321/29/11 | 513/159/45 | 406 | 30.214 | 3.940/0.558 |
| 暂存 17 位，复用因子选择（保留） | 312/29/11 | 504/159/45 | 407 | 28.922 | 2.462/0.709 |

MUX 取布线网表 MuraxV4.vo 中的 MUX2_LUT5 和 MUX2_LUT6 实例数，括号内按 MUX5/MUX6 分列。CPU 按 murax/system_cpu 子树统计。LUT 和 ALU 沿用上表口径，三项合计用于比较逻辑单元数量，物理占用看 CLS。

| 方案 | CPU MUX | CPU LUT+MUX+ALU | 整机 MUX | 整机 LUT+MUX+ALU |
|---|---:|---:|---:|---:|
| V7.1.0 | 184（147/37） | 505 | 242（189/53） | 790 |
| 仅串行与共享控制 | 174（137/37） | 479 | 232（179/53） | 764 |
| 再暂存 15 位 | 174（137/37） | 504 | 232（179/53） | 788 |
| 暂存 17 位，直接门控 A | 174（137/37） | 506 | 232（179/53） | 790 |
| 暂存 17 位，复用因子选择（保留） | 174（137/37） | 497 | 232（179/53） | 781 |

优先压低 CPU FF，同为 29 FF 时选择少 9 个 CPU LUT 的方案。相对基线 CPU LUT +2、整机 LUT +1、整机 CLS −11、Fmax −0.509 MHz。整机 MUX5/MUX6 从 189/53 降至 179/53。CPU 和整机 BSRAM 仍为 2 和 8。建立、保持违例端点均为 0。

## 仿真与性能

| Verilator 短测 | 基线周期 | 实验周期 | 退休指令 | CPI | 每 MHz | 27 MHz | Fmax |
|---|---:|---:|---:|---:|---:|---:|---:|
| CoreMark | 345058 | 533376 | 250881 | 2.126 | 1.874850 | 50.62 | 54.22 |
| Dhrystone 100 次（DMIPS） | 47816 | 77528 | 36213 | 2.141 | 0.734124 | 19.82 | 21.23 |

同频吞吐量分别降低 35.3% 和 38.3%。周期为 RTL 仿真值，得分按频率折算。CoreMark 短测未满足正式计分的 10 秒要求。未做带延迟仿真或上板验证。

Icarus 定向测试 21/21 通过。连续相关与独立普通指令的接收间隔均为两拍，七条指令各退休一次，访存命令共等待 8 拍，MEM 响应等待 5 拍，EX 和 MEM 无重叠。两项跑分计数窗口也启用了互斥断言。PC 检查 2955 次，含 48 次保持、94 次跳转、1 次回绕。DSP 时钟与使能检查 107520 次，编码操作数 3584 次，共享加法与地址 18496 次。JTAG 同步 ACK、地址边界、32768 次增址及 HOLD 后结果 RAM 读回均通过。

直接注入指令的单元测试最初跳过了复位空闲拍，写回测试还缺少有效 PC，导致 DSP 仿真出现未初始化数据。补上空闲拍并在旁路取指的测试中指定 PC 后，8192 项写回检查通过。串行时序测试使用真实级间控制。

## 复现

在实验工作树中按 [环境记录](docs/environment.md) 配置工具，使用基线的版本参数选择构建目录。下方 V7.1.0 记录中另有 JTAG 增址和结果 RAM 读回命令。实验不运行发布打包。

```powershell
./script/release_fazy/build.ps1 -Version 7.1.0 -Gowin (Get-Command gw_sh.exe).Source
$d = 'build/v710_socdsp0_soc'
python -B script/release_fazy/test_dsp.py --version 7.1.0
python -B tests/jtag/test_sync_ack.py $d
python -B script/release_fazy/benchmark.py $d
```

最终产物保存在本实验树的 `build/v710_socdsp0_soc/`。通过 `git log -1 -- EXPERIMENT.md` 查看实验归档提交。以下为原基线记录。

---

# Atto V7.1.0 · Fazy V5.0.36 新基线

2026-12-28，以 `fazy` 提交 `f7bc1bba676b842472d4b2e4900ce75c3f347475` 为设计来源，取代 `atto` 的 V7.0.13 设计。合入时本地 `fazy` 比远端 `github/fazy` 的 `e92c2c2f` 多两个提交。保留旧历史、标签和本地交付件。本次只验证默认配置。

## 来源与配置

- `src/`、`tests/` 和 Scala 生成入口与来源提交相同。V7.0 系列专用测试随原设计保存在 `atto-v7.0.13`。Atto 保留独立的版本、打包和发布记录。
- 构建入口为 V7.1.0 选择 V5.0.36 的约束和布线配置。回归入口选择同一版的流水线、双 DSP 宏、共享加法及 JTAG 测试配置。版本输出为 `build/v710_socdsp0_soc/`。
- 目标为 Tang Nano 4K，GW1NSR-LV4CQN48PC6/I5，Gowin Education 1.9.11.03，27 MHz，布局 2、布线 2。默认 `DspOutputReg=1`、`SocDsp=0`、`ExplicitMux2=1`、`TimerBits=32`、`BoundsCheck=0`、`InterruptEnable=0`。保留 8 KiB 指令 RAM 和 4 KiB 数据 RAM。

## 正式构建

CPU 取综合报告 `system_cpu` 子树，整机取布线报告。差值为新基线减旧默认版。

| 资源 | V7.0.13 | V7.1.0 | 变化 |
|---|---:|---:|---:|
| CPU LUT | 246 | 310 | +64 |
| CPU FF | 34 | 55 | +21 |
| CPU ALU | 13 | 11 | −2 |
| 整机 LUT | 454 | 503 | +49 |
| 整机 FF | 163 | 185 | +22 |
| 整机 ALU | 48 | 45 | −3 |
| 整机 MUX5 / MUX6 | 301 / 77 | 189 / 53 | −112 / −24 |
| CPU / 整机 BSRAM | 2 / 8 | 2 / 8 | 0 / 0 |
| MULTALU36X18 宏 | 1 | 2 | +1 |
| 整机 CLS | 532 | 418 | −114 |
| Fmax MHz | 28.242 | 29.431 | +1.189 |

V7.1.0 的两个乘加宏分别约束在 `DSP_R19[3][A]` 和 `DSP_R19[3][B]`，共占一个物理 DSP 块。建立、保持余量为 3.060 ns、0.411 ns，违例端点均为 0。整机 CLS 比旧版减少 21.43%。以上为单次布线结果。

## 仿真与短测

21/21 项 Icarus 定向测试通过。EX PC 检查 5119 次、共享加法和地址检查 18496 次、编码操作数检查 3584 次、DSP 时钟和使能检查 107520 次、乘法边界和停顿检查 2048 次。JTAG 的丢帧期间 ACK、USER2 状态、USER1 地址边界、HOLD 后结果 RAM 读回和 32768 次地址增量测试均通过。

| Verilator 短测 | 旧版周期 | 新版周期 | 退休指令 | RAW 停顿 | 每 MHz | 27 MHz | Fmax |
|---|---:|---:|---:|---:|---:|---:|---:|
| CoreMark | 523099 | 345058 | 250881 | 62563 | 2.898064 | 78.25 | 85.29 |
| Dhrystone 100 次（DMIPS） | 74228 | 47816 | 36213 | 6501 | 1.190296 | 32.14 | 35.03 |

EX 与 MEM 恢复重叠。取指就绪且没有相关或停顿时，独立普通指令可以逐拍进入 EX。表中分数按仿真周期折算，CoreMark 短测不满足正式计分的 10 秒运行要求。未上板，未推送。

## 复现与校验

按 [README](README.md#构建与测试) 运行默认构建、回归、JTAG、跑分及打包。完整增址测试和结果 RAM 测试命令如下。

```powershell
$env:PATH="$env:OSS_CAD_SUITE/bin;$env:OSS_CAD_SUITE/lib;$env:PATH"
iverilog -g2012 -s loader_increment_tb -o build/v710-inc.vvp src/board/tangnano4k/rtl/jtag_user1_word_loader_ram.v tests/jtag/v5030_loader_increment_tb.v
vvp build/v710-inc.vvp
$tb=(Resolve-Path tests/jtag/murax_jtag_status8_tb.v).Path
$top='jtag_user1_word_loader_sync_tb'
Push-Location build/v710_socdsp0_soc
iverilog -g2012 -DSYNTHESIS -DAREA_DSP_REG -DFAZY_NO_BOUNDS -DJTAG_ACK_DURING_DROP -s $top -P "$top.USER2_SCAN_WIDTH=8" -P "$top.USER2_SYS_SYNC=1" -P "$top.RAM_RESULTS=1" -o jtag1.vvp MuraxJtag.v "$env:GOWIN_IDE/simlib/gw1n/prim_sim.v" rtl/jtag_user1_word_loader_ram.v rtl/jtag_user1_word_loader_sync_ip.v $tb
vvp jtag1.vvp
Pop-Location
```

- 与 Fazy 默认构建对照，板级 RTL、约束、工程、固件、寄存器堆初始化、生成的 `MuraxJtag.v` 和 `bench/results.json` 逐字节一致。布线网表和位流只差创建时间。RTL SHA256 为 `5cbe51df4e39df3aec6a1c47d0045586aa59a2eed079a49e65f83fac0f9cee2f`。
- V7.1.0 与 V7.0.13 各 22 个工程文件、2 个发布文件均通过 SHA256 校验。将 `dist/V7.1.0/release/AttoV7.1.0.zip` 解压到 `build/v710_rebuild/`，执行 `gw_sh.exe build_gowin.tcl`，资源、时序均复现，网表和位流仅创建时间不同。重建工程通过 JTAG 同步 ACK 和地址边界仿真。

---

# Atto V7.0.13 · 宽多路选择器映射

2026-12-28，`atto` 以 `7feb0be1` 为基线合入 `4933c733`，本地标签 `atto-v7.0.13`。本版一次合入三个实验提交，提供 `WideMuxMode` 生成参数。默认值 2 保留 V7.0.12 的映射和交付路径。模式 1 采用下方 66 组实验中选出的 `acdesbqlt`，在操作数、DSP 低窗口和写回低 16 位保留专用 MUX5/6。模式 0 由综合器映射普通 RTL。三种模式不增加运行时选择逻辑。

## 布线与资源

Tang Nano 4K，GW1NSR-4C，Gowin Education 1.9.11.03，27 MHz，布局 2、布线 2。CPU 取综合报告 `system_cpu`，含 DSP 外围。整机取布线报告，MUX 取布线网表。模式 1 相比默认模式少占 70 CLS，CPU 增加 91 LUT，整机增加 88 LUT。

| 项目 | 模式 2（默认） | 模式 1 |
|---|---:|---:|
| CPU LUT / FF / ALU | 246 / 34 / 13 | 337 / 34 / 13 |
| 整机 LUT / FF / ALU | 454 / 163 / 48 | 542 / 163 / 48 |
| 整机 MUX5 / MUX6 | 301 / 77 | 209 / 51 |
| CPU / 整机 BSRAM | 2 / 8 | 2 / 8 |
| MULTALU36X18 | 1 | 1 |
| CLS | 532 | 462 |
| Fmax MHz | 28.242 | 27.324 |
| 最小建立 / 保持余量 ns | 0.814 / 0.408 | 0.220 / 0.411 |

两组的建立和保持违例端点均为 0。默认版 RTL 与 V7.0.12 相同，模式 1 RTL 与实验版相同，相应网表和位流均仅创建时间不同。模式 0 在正式工作树重新生成 RTL 和 RF 初始化文件，与实验版逐字节一致，沿用前次布线数据。构建、生成和回归入口均拒绝模式 3。

## 验证与交付

- 模式 2 和 1 的正式构建各通过 20/20 项定向回归，dual18 各完成 113664 次 RF 写回检查、额外 EX 周期 36736。日志为 `build/v7013-2-regression.log` 和 `build/v7013-1-regression.log`。
- 地址与跳转、DSP 窗口、写回与 RHS 选择 SAT 全部通过。两版均检查 DSP C[15:2] 的 MUX5 驱动、符号路径及两种 JTAG 读回。SP 原语测试通过。两版和 ZIP 重建版的布线网表各通过 768 次独热读回，未加载 SDF。
- 两组 Verilator 短测的 `bench/results.json` 均与 V7.0.12 逐字节一致。CoreMark 为 523099 拍、250881 条、1.911684/MHz，Dhrystone 100 次为 74228 拍、36213 条、0.766762 DMIPS/MHz。27 MHz 折算为 51.62 CoreMark、20.70 DMIPS。按各自 Fmax 折算，模式 2 为 53.99 CoreMark、21.65 DMIPS，模式 1 为 52.23 CoreMark、20.95 DMIPS。
- 仅打包默认版。新旧两版各 22 个工程文件、2 个发布文件通过 SHA256 校验。将 `dist/V7.0.13/release/AttoV7.0.13.zip` 解压到 `build/v7013_rebuild/` 后运行 `gw_sh.exe build_gowin.tcl`，复现默认资源和时序，网表和位流仅创建时间不同。未上板，未推送。
- 构建与测试命令见 [README](README.md#构建与测试)。SP、JTAG 和布线网表测试沿用 V7.0.12 的命令，将版本路径更新到 V7.0.13，模式 1 使用 `build/v7013_socdsp0_mux1_soc`。默认版与模式 1 均使用完整的 `system_readWord` 观察点。

---

# Atto V7.0.12 在 461 CLS 附近压缩 LUT

2026-12-28，实验分支 `exp/atto-v7012-mux`，基于 `4039029d` 的模式 1。沿用默认 SoC、GW1NSR-4C、Gowin Education 1.9.11.03、27 MHz、place 2 和 route 2。模式 2 仍为默认。仅更新实验分支，未合入、上板或推送。

## 结果与取舍

本轮尝试 66 组，62 组完成布线，55 组满足时序。**选用 462 CLS 的 acdesbqlt**，比基线多 1 个 CLS，CPU 和整机 LUT 均为本轮最低。Fmax 降低 1.186 MHz。若 461 是硬上限，实测最少为 579 LUT，但仅余 0.060 ns 建立余量。另一组 458 CLS、596 LUT 的时序余量更大。

| 方案 | 整机 CLS | CPU LUT | 整机 LUT | Fmax MHz | 建立 ns | 保持 ns |
|---|---:|---:|---:|---:|---:|---:|
| 原模式 1 | 461 | 482 | 664 | 28.510 | 0.981 | 0.408 |
| acdesxqlt | 458 | 393 | 596 | 28.043 | 0.689 | 0.411 |
| acdesbq | 459 | 373 | 579 | 27.087 | 0.060 | 0.408 |
| acdesxqv | 461 | 408 | 610 | 29.491 | 1.565 | 0.411 |
| **新模式 1** | **462** | **337** | **542** | **27.324** | **0.220** | **0.411** |
| acdesbqv | 465 | 356 | 563 | 29.277 | 1.441 | 0.408 |

CPU 采用综合层级 `system_cpu`（包括 DSP 外围），整机采用布线报告。两个口径分列如下。

| 项目 | 原模式 1 | 新模式 1 | 变化 |
|---|---:|---:|---:|
| CPU 直属 LUT | 375 | 245 | −130 |
| DSP 外围 LUT | 107 | 92 | −15 |
| CPU 合计 LUT | 482 | 337 | −145（−30.08%） |
| 其余层级综合 LUT | 181 | 204 | +23 |
| 整机综合 LUT | 663 | 541 | −122 |
| 整机布线 LUT | 664 | 542 | −122（−18.37%） |
| CPU MUX5 / MUX6 | 85 / 3 | 165 / 35 | +80 / +32 |
| 整机 MUX5 / MUX6 | 129 / 19 | 209 / 51 | +80 / +32 |
| CPU FF / ALU | 34 / 13 | 34 / 13 | 0 / 0 |
| 整机 FF / ALU | 163 / 48 | 163 / 48 | 0 / 0 |

仍使用 CPU 2 BSRAM、整机 8 BSRAM 和 1 个 MULTALU36X18。新增专用选择器占用了布线和成组放置资源，因此 LUT 的降幅不能直接折算为 CLS 节省。最紧建立路径从数据 RAM `gowinSp16_1` 经读数据符号、DSP 窗口、写回位 24 到 RF，数据到达 18.518 ns，要求 18.738 ns。建立、保持违例端点均为 0。未做多种子统计。

## 修改与复现

- 把模式 1 共享的立即数、RF 和逻辑操作数选择扩展至高位，保留 RHS[31:13] 的完整 MUX5/6 级联。
- 将加载写回的低 16 位与 DSP 输出低 16 位一同映射到专用选择器。写回高 16 位和 DSP 高窗口仍使用普通 RTL。存储、流水控制和指令时序不变。
- 更新 `atto_dsp_window.py`，展开 Gowin 在 RF DI 中混合使用的单线和总线片段，继续检查两份 RF 的全部 32 位。新增 `atto_mux.py`，用独立的字级表达式验证加载写回和 DSP 右操作数选择。

在新的实验工作树中按 README 配好工具环境，运行以下命令。本次为保留旧构建，仅将构建脚本的输出目录重定向至 `build/verify_462`。候选独立生成于 `build/low/<组合名>`，未复制 build 目录。

```powershell
./script/release_fazy/build.ps1 -Version 7.0.12 -WideMuxMode 1 -Gowin (Get-Command gw_sh.exe).Source
$d = 'build/v7012_socdsp0_mux1_soc'
python -B script/release_fazy/test_dsp.py --version 7.0.12 --wide-mux-mode 1
python -B tests/fazy/atto_mux.py $d
python -B tests/fazy/atto_ex_redirect.py $d
python -B tests/fazy/atto_dsp_window.py $d --routed --feedback-mux
python -B script/release_fazy/benchmark.py $d
```

## 验证

- 复建 RTL 与入选方案逐字节相同，布线网表和位流仅创建时间不同。板级 RTL、固件、约束、工程和 RF 初始化等 15 个输入与基线一致。模式 0、2 重生成的 RTL 和 RF 初始化与上轮一致。
- 462、458 CLS 两组均通过地址、窗口、写回及 RHS 选择 SAT、两种 JTAG 仿真以及 768 次布线网表读回（无 SDF）。使用完整的 `system_readWord` 观察点。两份 RF 的符号路径均仅到达位 8 至 31。原有三组网表也通过更新后的检查。临时改错字节偏移和反转 RHS 高位，SAT 均检出反例。
- 462 和 458 CLS 两组 Icarus 回归均通过 20/20，dual18 各完成 113664 次 RF 写回检查、额外 EX 周期 36736。两组的 `regression.log` 分别位于 `build/low/acdesbqlt/` 和 `build/low/acdesxqlt/`。并行回归给 462 组指定了独立的仿真输出目录，测试内容不变。表中其他新组合仅用于资源和时序比较。
- 要复现 458 CLS 的备选方案，可保留本次写回和 DSP 低窗口修改，用 `4039029d` 的 `rhsMuxMode` 和对应四处调用把共享操作数显式选择限制到位号小于 16 的部分。
- 462 CLS 的 Verilator 短测与原版 `results.json` 逐字节一致。CoreMark 523099 拍、250881 条、1.911684/MHz，27 MHz 折算 51.62，Fmax 折算 52.23。Dhrystone 100 次 74228 拍、36213 条、0.766762 DMIPS/MHz，27 MHz 折算 20.70 DMIPS，Fmax 折算 20.95 DMIPS。未测实板。

<details>
<summary>本轮 66 组映射和布线结果</summary>

沿用上一轮的分组。a 为 PC 与低位源操作数，c 为 DSP C 反馈，d 为 DSP B 低位，e 为分支比较，f 为乘移和存储因子，s 为 SoC 写数据，w 为 DSP 高窗口。b 为共享操作数全部位，x、y、z 分别对应位号小于 16、16 至 23、24 至 31。带 n 的 x 将分界改为 18，带 n2 或 nm2 时改为 14，末尾两位数字 20 至 31 指定其他分界。q、t、v 分别为写回位 7:0、15:8、31:16。l 为 DSP 低 16 位，m 仅选择其中的 15:8。组合名只标记显式使用 MUX 的组。

`acdesxt`、`acdesxqt`、`acdesxtv`、`acdesxqtv` 触发 CK2068，未完成布线。单独启用 t 时，写回 MUX6 的 I1 缺少来自 DSP 低窗口的 MUX5 驱动。加入 l 或 m 后该级联合法。下表保留其余 62 组，包括时序未通过的结果。

| CLS | 组合 | CPU LUT | 整机 LUT | Fmax MHz | 建立 ns | 保持 ns | MUX5 | MUX6 |
|---:|---|---:|---:|---:|---:|---:|---:|---:|
| 458 | acdesxq | 423 | 628 | 28.674 | 1.081 | 0.408 | 153 | 27 |
| 458 | acdesxqlt | 393 | 596 | 28.043 | 0.689 | 0.411 | 177 | 35 |
| 459 | acdesbq | 373 | 579 | 27.087 | 0.06 | 0.408 | 185 | 43 |
| 460 | acdesxqvn | 400 | 609 | 30.610 | 2.184 | 0.565 | 173 | 29 |
| 461 | acdesxql | 407 | 615 | 27.483 | 0.326 | 0.676 | 169 | 27 |
| 461 | acdesxqv | 408 | 610 | 29.491 | 1.565 | 0.411 | 169 | 27 |
| 461 | acdesxv | 449 | 642 | 29.762 | 3.074 | 0.675 | 145 | 19 |
| 461 | acdesxz | 452 | 629 | 25.804 | -0.858 | 0.558 | 145 | 27 |
| 462 | acdesbqlt | 337 | 542 | 27.324 | 0.22 | 0.411 | 209 | 51 |
| 462 | acdesxqvm | 396 | 603 | 31.608 | 2.888 | 0.558 | 177 | 27 |
| 463 | acdesxqv22 | 392 | 598 | 31.033 | 2.478 | 0.408 | 181 | 33 |
| 463 | acdesxqv29 | 368 | 570 | 28.473 | 0.958 | 0.587 | 195 | 40 |
| 463 | acdesxyqv | 385 | 593 | 30.098 | 3.048 | 0.558 | 185 | 35 |
| 463 | acesbqv | 369 | 576 | 28.151 | 1.308 | 0.411 | 188 | 43 |
| 464 | acdesqv | 425 | 631 | 30.493 | 2.122 | 0.408 | 161 | 24 |
| 464 | acdesxqltn | 389 | 600 | 27.255 | 0.174 | 0.411 | 181 | 37 |
| 465 | acdesbqv | 356 | 563 | 29.277 | 1.441 | 0.408 | 201 | 43 |
| 465 | acdesyqv | 400 | 607 | 29.040 | 1.868 | 0.558 | 177 | 32 |
| 466 | acdesqvlt | 396 | 589 | 31.549 | 5.341 | 0.439 | 185 | 32 |
| 466 | acdesxl | 462 | 638 | 26.888 | -0.077 | 0.415 | 145 | 19 |
| 466 | acdesxqltn2 | 408 | 616 | 27.016 | 0.012 | 0.408 | 173 | 33 |
| 467 | acesxqvlt | 386 | 592 | 30.705 | 2.235 | 0.411 | 180 | 35 |
| 468 | acdesxqv26 | 380 | 586 | 28.770 | 1.14 | 0.411 | 189 | 37 |
| 468 | acdesxqv30 | 360 | 565 | 30.819 | 2.295 | 0.558 | 197 | 41 |
| 468 | acdesyz | 439 | 621 | 28.768 | 1.138 | 0.703 | 153 | 32 |
| 469 | acdesxqvlt | 375 | 579 | 30.172 | 1.947 | 0.558 | 193 | 35 |
| 469 | acdesxqvltn2 | 386 | 588 | 29.566 | 2.494 | 0.408 | 189 | 33 |
| 469 | acdesxqvtm | 385 | 592 | 29.986 | 1.844 | 0.563 | 185 | 35 |
| 469 | acdesxyqlt | 368 | 575 | 25.717 | -0.923 | 0.408 | 193 | 43 |
| 469 | acdesxyqvlt | 356 | 564 | 30.095 | 2.914 | 0.558 | 209 | 43 |
| 470 | acdesyqvlt | 366 | 571 | 30.172 | 3.132 | 0.709 | 201 | 40 |
| 470 | acdeszqv | 418 | 608 | 31.221 | 2.504 | 0.439 | 177 | 32 |
| 470 | acdsxqvtm | 389 | 599 | 29.655 | 1.658 | 0.558 | 181 | 35 |
| 471 | acdesqvtm | 396 | 604 | 28.598 | 2.07 | 0.411 | 177 | 32 |
| 471 | acdesxqtm | 418 | 628 | 27.011 | 0.008 | 0.708 | 169 | 35 |
| 471 | acdesxqv27 | 378 | 586 | 30.119 | 3.345 | 0.709 | 191 | 38 |
| 471 | acdesxqvtnm2 | 389 | 598 | 28.595 | 1.033 | 0.411 | 181 | 33 |
| 471 | acesxqvtm | 405 | 614 | 29.796 | 1.738 | 0.408 | 172 | 35 |
| 472 | acdesbqvm | 347 | 552 | 30.685 | 2.442 | 0.709 | 209 | 43 |
| 472 | acdesxqv20 | 404 | 610 | 30.372 | 2.812 | 0.558 | 177 | 31 |
| 472 | acdesxqv28 | 376 | 582 | 29.148 | 2.538 | 0.408 | 193 | 39 |
| 472 | acdesxqvltn | 373 | 583 | 29.805 | 1.743 | 0.558 | 197 | 37 |
| 472 | acdsbqv | 358 | 567 | 31.220 | 3.303 | 0.411 | 197 | 43 |
| 473 | acdesxqvl | 393 | 601 | 31.332 | 3.231 | 0.558 | 185 | 27 |
| 473 | acdesxqvtmn | 385 | 594 | 28.599 | 1.329 | 0.408 | 189 | 37 |
| 473 | acdeszqvlt | 371 | 578 | 28.680 | 1.288 | 0.675 | 201 | 40 |
| 474 | acdesxy | 472 | 652 | 26.607 | -0.273 | 0.703 | 145 | 27 |
| 474 | acdsxqlt | 406 | 616 | 26.475 | -0.367 | 0.558 | 173 | 35 |
| 475 | acdesb | 444 | 625 | 27.019 | 0.013 | 0.408 | 161 | 35 |
| 475 | acdesxqv31 | 361 | 570 | 29.060 | 1.313 | 0.439 | 199 | 42 |
| 476 | acdesxfq | 397 | 605 | 28.000 | 1.278 | 0.411 | 177 | 27 |
| 476 | acdesxzqv | 388 | 596 | 29.108 | 2.683 | 0.411 | 185 | 35 |
| 476 | acdsxqvlt | 380 | 590 | 32.157 | 3.034 | 0.558 | 189 | 35 |
| 481 | acdesbqvl | 340 | 551 | 30.551 | 2.808 | 0.709 | 217 | 43 |
| 481 | acdesxw | 461 | 641 | 29.133 | 2.712 | 0.563 | 161 | 35 |
| 485 | acdesxqvfl | 364 | 570 | 30.064 | 3.775 | 0.411 | 209 | 27 |
| 488 | acdesxqltf | 386 | 579 | 26.134 | -0.613 | 0.411 | 201 | 35 |
| 488 | acdesxqvf | 394 | 606 | 29.114 | 2.275 | 0.411 | 193 | 27 |
| 489 | acdesxfv | 440 | 630 | 30.161 | 1.941 | 0.558 | 169 | 19 |
| 493 | acdesxqvwtl | 346 | 549 | 25.238 | -1.293 | 0.408 | 225 | 51 |
| 495 | acdesxqvfmlt | 364 | 557 | 31.437 | 2.614 | 0.709 | 217 | 35 |
| 496 | acdesxwl | 437 | 621 | 29.100 | 1.871 | 0.675 | 177 | 35 |

</details>

# 前一轮记录 · Atto V7.0.12 按整机 CLS 筛选 WideMuxMode 1（4039029d）

2026-12-28，实验分支 `exp/atto-v7012-mux`，基于 `c0ee517e`。新增模式 1，保留模式 0 和默认模式 2。仅使用默认 SoC 配置，未合入正式分支、上板或推送。

## 选择与实测结果

在 GW1NSR-4C、Gowin Education 1.9.11.03、27 MHz、place 2、route 2 下，53 组候选有 38 组满足时序。先要求建立和保持均无违例且两类 MUX 均有使用，再选布线后整机 CLS 最少的一组。每组独立生成和布线，未复制 build 目录。

**模式 1 选用 `acdejkx`，占用 461 CLS**。相对模式 0 减少 65 CLS（12.36%），Fmax 降低 2.461 MHz。相对模式 2 减少 71 CLS（13.35%），Fmax 提高 0.268 MHz，但 CPU 和整机分别多用 236 和 210 个 LUT。这里的最小值仅限本轮实际测过的组合。

| 项目 | 0 普通 RTL | 1 混合 | 2 全显式（默认） |
|---|---:|---:|---:|
| CPU 直属 LUT | 519 | 375 | 206 |
| DSP 外围 LUT | 104 | 107 | 40 |
| CPU 合计 LUT | 623 | 482 | 246 |
| CPU FF / ALU | 34 / 13 | 34 / 13 | 34 / 13 |
| CPU MUX5 / MUX6 | 0 / 0 | 85 / 3 | 257 / 61 |
| 整机综合 LUT | 842 | 663 | 453 |
| 整机布线 LUT | 843 | 664 | 454 |
| 整机 FF / ALU | 163 / 48 | 163 / 48 | 163 / 48 |
| 整机 MUX5 / MUX6 | 12 / 0 | 129 / 19 | 301 / 77 |
| 整机 CLS | 526 | **461** | 532 |
| Fmax MHz | 30.971 | 28.510 | 28.242 |
| 最小建立余量 ns | 2.374 | 0.981 | 0.814 |
| 最小保持余量 ns | 0.441 | 0.408 | 0.408 |

CPU 取综合层级 `system_cpu`，整机 FF、ALU、CLS 取布线报告，MUX 取布线网表。三组均为 CPU 2 BSRAM、整机 8 BSRAM，共用 1 个 MULTALU36X18。模式 1 的 CPU 之外还有 SoC 写数据选择 32 个 MUX5 和 16 个 MUX6，独立的 JTAG Loader 始终占 12 个 MUX5。模式 1 最紧建立路径从数据 RAM 的 `gowinSp16_1` 经符号选择、DSP 输出窗口和写回到 RF，余量 0.981 ns。

模式 1 在 PC 与低位操作数选择、BEQ/BNE 比较、DSP 低位输入和 C 反馈、SoC 写入数据选择上保留专用 MUX。共享的立即数、寄存器和逻辑结果选择只在位号小于 16 时保留专用 MUX，CPU 的 3 个 MUX6 用于 RHS[15:13]。加载写回、乘移因子、DSP 输出窗口和重试数据选择交给综合器。阈值 `minMode` 在 Scala 生成期间判断，不增加运行时控制。

## 复现与验证

```powershell
./script/release_fazy/build.ps1 -Version 7.0.12 -WideMuxMode 1 -Gowin (Get-Command gw_sh.exe).Source
$d = 'build/v7012_socdsp0_mux1_soc'
python -B script/release_fazy/test_dsp.py --version 7.0.12 --wide-mux-mode 1
python -B tests/fazy/atto_ex_redirect.py $d
python -B tests/fazy/atto_dsp_window.py $d
python -B tests/fazy/atto_dsp_window.py $d --routed --feedback-mux
python -B script/release_fazy/benchmark.py $d
```

- 模式 1 的标准构建复现了候选结果。生成 RTL 逐字节一致，布线网表及位流仅创建时间有差异。三种模式的板级 RTL、工程、约束、固件和 RF 初始化等 15 个输入一致。模式 0 和 2 重新生成的 RTL、RF 初始化与上次构建逐字节一致，复用上轮的布线和回归结果。构建、生成、回归入口均拒绝模式 3。
- 模式 1 通过地址、移位和 DSP 窗口 SAT、两组 JTAG 仿真和 768 次布线网表读回。网表测试与模式 0 一样使用 `ATTO_RTL_MUX` 观察写回端，未加载 SDF。DSP C[15:2] 由 MUX5 直接驱动，符号路径仅到达 RF[31:8]。
- 模式 1 的 Icarus 定向测试通过 20/20，含 dual18 的 113664 次 RF 写回检查和 36736 个额外 EX 周期。日志见 `build/mode1-regression.log`。
- 三个构建的 Verilator 短测 `bench/results.json` 逐字节相同。CoreMark 523099 拍、1.911684/MHz，Dhrystone 100 次 74228 拍、0.766762 DMIPS/MHz。27 MHz 折算为 51.62 CoreMark、20.70 DMIPS。按模式 1 的 Fmax 折算为 54.50 CoreMark、21.86 DMIPS，未做实板跑分。

<details>
<summary>53 组布线记录，按 CLS 排序</summary>

组合名标记显式实例化的位置，未列出的组使用普通 RTL。分组按 `c0ee517e` 的 `Cells.wide` 调用点划分。

- `a` 为 PC 和低位源操作数，`e` 为分支比较，`r` 为加载写回，`f` 为乘移和存储因子。
- `p` 为立即数和 RF，`u` 为 U 型和逻辑结果，`b` 包含 p、u 和 RHS 末级。按位拆分 b 时用 `x` 表示位号小于 16，`y` 表示 16 至 23，`z` 表示 24 至 31。
- `d` 为 DSP B 低位，`c` 为 C 反馈，`l` 为输出低字节，`w` 为高窗口，`h` 为重试暂存。
- `s` 为 SoC 写入复用。拆分时 `j` 选择 i = 0 至 7，`k` 选择 i = 8 至 15，同时处理 i 和 i + 16。jk 等同于 s。
- 表中包含未满足时序的对照组及一组无 MUX6 的对照。每组使用相同的布局布线选项，未做多种子统计。

| CLS | 组合 | CPU LUT | 整机 LUT | Fmax MHz | 建立 ns | 保持 ns | MUX5 | MUX6 |
|---:|---|---:|---:|---:|---:|---:|---:|---:|
| 461 | acdejkx | 482 | 664 | 28.510 | 0.981 | 0.408 | 129 | 19 |
| 462 | acdek | 482 | 691 | 26.894 | -0.073 | 0.408 | 105 | 8 |
| 472 | acdes | 490 | 671 | 26.122 | -0.622 | 0.709 | 121 | 16 |
| 475 | acdfs | 462 | 642 | 27.027 | 0.019 | 0.709 | 141 | 16 |
| 476 | acdefjkz | 441 | 625 | 27.401 | 0.271 | 0.558 | 161 | 24 |
| 476 | acdefk | 465 | 670 | 27.068 | 0.047 | 0.558 | 129 | 8 |
| 477 | acdef | 466 | 691 | 27.046 | 0.032 | 0.703 | 113 | 0 |
| 481 | acdefj | 463 | 666 | 27.001 | 0.001 | 0.558 | 129 | 8 |
| 481 | acdefjkx | 448 | 631 | 25.540 | -1.058 | 0.408 | 153 | 19 |
| 481 | acdefs | 469 | 650 | 27.120 | 0.082 | 0.411 | 145 | 16 |
| 481 | acdefz | 435 | 666 | 27.069 | 0.048 | 0.439 | 129 | 8 |
| 482 | acdfjkx | 451 | 635 | 26.446 | -0.388 | 0.411 | 149 | 19 |
| 483 | acdej | 504 | 722 | 27.582 | 0.391 | 0.441 | 105 | 8 |
| 484 | abcdef | 401 | 632 | 27.161 | 0.11 | 0.439 | 153 | 19 |
| 484 | acdefps | 438 | 619 | 26.689 | -0.215 | 0.408 | 166 | 16 |
| 484 | bcdefs | 448 | 614 | 29.247 | 2.153 | 0.408 | 157 | 35 |
| 485 | acdefjky | 446 | 626 | 27.044 | 0.03 | 0.709 | 161 | 24 |
| 485 | acdfk | 466 | 673 | 24.671 | -1.748 | 0.408 | 125 | 8 |
| 486 | abdefls | 418 | 598 | 27.065 | 0.045 | 0.558 | 169 | 35 |
| 486 | acdefx | 466 | 693 | 27.024 | 0.017 | 0.675 | 121 | 3 |
| 486 | acdfx | 453 | 682 | 26.256 | -0.524 | 0.411 | 117 | 3 |
| 487 | abcdefs | 398 | 578 | 27.896 | 0.595 | 0.419 | 185 | 35 |
| 488 | abefs | 446 | 623 | 26.885 | -0.079 | 0.408 | 140 | 35 |
| 489 | abcef | 417 | 651 | 26.370 | -0.442 | 0.441 | 140 | 19 |
| 489 | acdefyz | 416 | 649 | 28.118 | 0.736 | 0.439 | 145 | 16 |
| 489 | acefs | 492 | 673 | 27.275 | 0.187 | 0.439 | 132 | 16 |
| 490 | abcefs | 415 | 599 | 28.305 | 1.138 | 0.709 | 172 | 35 |
| 490 | acdefjyz | 420 | 628 | 27.495 | 0.333 | 0.558 | 161 | 24 |
| 490 | acdefkyz | 425 | 629 | 26.575 | -0.296 | 0.703 | 161 | 24 |
| 491 | acdefls | 450 | 628 | 27.088 | 0.06 | 0.558 | 161 | 16 |
| 492 | abcefls | 398 | 580 | 27.016 | 0.011 | 0.587 | 188 | 35 |
| 492 | acdefhs | 458 | 636 | 26.596 | -0.281 | 0.709 | 165 | 26 |
| 492 | acdfjkz | 451 | 641 | 30.020 | 1.963 | 0.718 | 157 | 24 |
| 493 | acdfps | 439 | 625 | 27.402 | 0.272 | 0.411 | 162 | 16 |
| 494 | abdefs | 434 | 616 | 28.576 | 1.022 | 0.408 | 153 | 35 |
| 494 | acdefy | 446 | 676 | 27.001 | 0.001 | 0.704 | 129 | 8 |
| 495 | abcf | 436 | 661 | 26.125 | -0.62 | 0.441 | 136 | 19 |
| 495 | abef | 446 | 673 | 26.973 | -0.018 | 0.411 | 108 | 19 |
| 495 | acdefjkxy | 443 | 621 | 26.930 | -0.048 | 0.558 | 169 | 27 |
| 495 | acdefsw | 426 | 609 | 29.471 | 3.105 | 0.408 | 177 | 32 |
| 496 | abcefsw | 383 | 563 | 29.800 | 2.497 | 0.558 | 204 | 51 |
| 496 | acdfj | 490 | 697 | 27.134 | 0.092 | 0.411 | 125 | 8 |
| 498 | acdefh | 458 | 687 | 27.117 | 0.08 | 0.415 | 133 | 10 |
| 503 | acdeflps | 424 | 603 | 28.094 | 0.87 | 0.408 | 182 | 16 |
| 505 | acdefpsu | 440 | 619 | 26.933 | -0.046 | 0.709 | 185 | 16 |
| 506 | acdefsu | 479 | 665 | 27.809 | 0.539 | 0.587 | 164 | 16 |
| 511 | acdeflsw | 429 | 608 | 28.278 | 1.164 | 0.415 | 193 | 32 |
| 512 | acdeflpsu | 409 | 588 | 28.164 | 0.766 | 0.408 | 201 | 16 |
| 513 | abceflsw | 365 | 540 | 31.573 | 2.683 | 0.411 | 220 | 51 |
| 517 | abcdeflsw | 353 | 529 | 28.763 | 1.135 | 0.71 | 233 | 51 |
| 517 | abceflrsw | 286 | 491 | 28.327 | 0.868 | 0.439 | 268 | 67 |
| 519 | abcdeflrsw | 268 | 474 | 27.241 | 0.164 | 0.587 | 281 | 67 |
| 523 | abcefhlsw | 347 | 527 | 27.065 | 0.044 | 0.558 | 240 | 61 |

</details>

# 前一轮记录 · Atto V7.0.12 默认版 WideMuxMode 对照（c0ee517e）

2026-12-28 15:41，基于 `atto` 的 `7feb0be1c7d94c745e74f042ef9e8c7b1fab4905`，独立工作树和实验分支 `exp/atto-v7012-mux`。检查显式实例化 MUX2_LUT5/6 对 LUT、CLS 和时序的影响。实验保留 V7.0.12 的默认硬件与交付路径，未合入、上板或推送。

## 参数与对照条件

- `-WideMuxMode 2` 为默认值。CPU 和 SoC 的 `Cells.wide` 继续使用原有 MUX2_LUT5/6。输出为 `build/v7012_socdsp0_soc/`。
- `-WideMuxMode 0` 在同一处生成 `Mux(sel, b, a)`，由综合器决定映射。输出为 `build/v7012_socdsp0_mux0_soc/`。参数只影响生成过程，不增加运行时控制电路。构建、生成和回归入口均拒绝 1。
- 两组均从源码独立生成，未复制 build 目录。GW1NSR-4C、Gowin Education 1.9.11.03、27 MHz、place 2、route 2。板级 RTL、约束、工程、固件及 RF 初始化共 15 个输入与正式版逐字节相同。JTAG Loader 保持原有独立的 SCAN_ADDRESS_MUX。省略参数生成的 RTL 与正式版完全一致，布线网表和位流仅创建时间不同。

## 资源与时序

CPU 取综合层级 system_cpu，DSP 外围已计入 CPU。整机取布线报告，MUX 按布线网表层级统计。差值为模式 2 减模式 0。

| 项目 | 0 普通 RTL | 2 显式 MUX5/6 | 差值 |
|---|---:|---:|---:|
| CPU 直属 LUT | 519 | 206 | −313 |
| DSP 外围 LUT | 104 | 40 | −64 |
| CPU 合计 LUT | 623 | 246 | −377 |
| CPU FF / ALU | 34 / 13 | 34 / 13 | 0 / 0 |
| CPU MUX5 / MUX6 | 0 / 0 | 257 / 61 | +257 / +61 |
| 整机综合 LUT | 842 | 453 | −389 |
| 整机布线 LUT | 843 | 454 | −389 |
| 整机 FF / ALU | 163 / 48 | 163 / 48 | 0 / 0 |
| 整机 MUX5 / MUX6 | 12 / 0 | 301 / 77 | +289 / +77 |
| CLS | 526 | 532 | +6 |
| Fmax MHz | 30.971 | 28.242 | −2.729 |
| 最小建立余量 ns | 2.374 | 0.814 | −1.560 |
| 最小保持余量 ns | 0.441 | 0.408 | −0.033 |

两版 CPU 均为 2 BSRAM、1 DSP，整机为 8 BSRAM、1 DSP。普通模式的生成 RTL 中没有 MUX2_LUT 实例，布线后剩余 12 个 MUX5 全部来自 JTAG Loader。显式模式另有 32 个 MUX5 和 16 个 MUX6 在 SoC 直属层。按 CPU LUT 优先保留模式 2，节省 60.51% CPU LUT 和 46.14% 整机 LUT。普通模式占用的 CLS 少 6 个，且时序余量更大。LUT 数不能直接换算为占用的 CLS 数。

两版的建立与保持违例端点均为 0。最小建立余量对应数据 RAM 上升沿输出到寄存器堆下降沿写入，要求半个周期。按 MuraxV4_tr_content.html 中各版最紧路径分解延迟如下。

| 模式 | 起点 → 终点 | 时钟到输出 ns | 单元 ns | 走线 ns | 数据总延迟 ns |
|---|---|---:|---:|---:|---:|
| 0 | gowinSp16_1 DO[7] → RF DI[25] | 3.460 | 3.951 | 8.708 | 16.119 |
| 2 | gowinSp16_1 DO[15] → RF DI[30] | 3.460 | 3.438 | 10.781 | 17.679 |

两条路径都经过加载符号选择、DSP 输出窗口和写回。显式模式单元延迟减少 0.513 ns，走线延迟增加 2.073 ns。这是同选项下各一次布线的结果，端点不同，不能推断单个 MUX 的固定延迟。

## 验证

普通模式和显式模式各通过 20/20 项定向回归。两组乘移测试均完成 113664 次 RF 写回检查，额外 EX 周期均为 36736。日志分别为 `build/v7012_socdsp0_mux0_soc_regression.log` 和 `build/v7012_socdsp0_soc_regression.log`。

地址、移位和 DSP 窗口 SAT 检查、两组 JTAG 仿真及每版 768 次布线网表读回均通过。普通模式把多数 readWord 位并入写回逻辑，旧测试观察到悬空位。ATTO_RTL_MUX 在网表测试中选择对齐 LW 并观察完整写回数据，保留 RAM、清零译码和数据选择网络。两组网表均检查了符号路径仅能到达 RF 的位 8 至 31。模式 2 另查 C[15:2] 均由 MUX5 直接驱动。网表仿真未加载 SDF。

两版 Verilator 的 results.json 与正式版逐字节一致。按仿真周期折算的分数如下。

| 基准 | 周期 | 退休指令 | 每 MHz | 27 MHz | 模式 0 Fmax | 模式 2 Fmax |
|---|---:|---:|---:|---:|---:|---:|
| CoreMark | 523099 | 250881 | 1.911684 | 51.62 | 59.21 | 53.99 |
| Dhrystone 100 次，DMIPS | 74228 | 36213 | 0.766762 | 20.70 | 23.75 | 21.65 |

## 复现

按[工具链记录](docs/environment.md)设置环境。各组补充的两组 JTAG 命令与下方 V7.0.12 正式版一致，分别令 $d 指向对应目录。日志和报告保留在本实验工作树的 build/ 下。

```powershell
$env:PATH="$env:OSS_CAD_SUITE/bin;$env:OSS_CAD_SUITE/lib;$env:PATH"
$env:JAVA_TOOL_OPTIONS='-XX:TieredStopAtLevel=1'
$gw = (Get-Command gw_sh.exe).Source
./script/release_fazy/build.ps1 -Version 7.0.12 -WideMuxMode 0 -Gowin $gw
./script/release_fazy/build.ps1 -Version 7.0.12 -Gowin $gw
foreach ($mode in 0,2) {
    $d = if ($mode -eq 0) {'build/v7012_socdsp0_mux0_soc'} else {'build/v7012_socdsp0_soc'}
    $defs = @()
    $flags = @('--routed')
    if ($mode -eq 0) { $defs += '-DATTO_RTL_MUX' } else { $flags += '--feedback-mux' }
    python -B script/release_fazy/test_dsp.py --version 7.0.12 --wide-mux-mode $mode
    python -B tests/fazy/atto_ex_redirect.py $d
    python -B tests/fazy/atto_dsp_window.py $d @flags
    python -B script/release_fazy/benchmark.py $d
    iverilog -g2012 -DSYNTHESIS @defs -s routed_onehot -o "$d/gate.vvp" "$d/impl/pnr/MuraxV4.vo" "$d/gw_jtag.v" "$env:GOWIN_IDE/simlib/gw1n/prim_sim.v" tests/interconnect/atto_onehot_routed_tb.v
    vvp "$d/gate.vvp"
}
```

---

# Atto V7.0.12 默认版合入记录

2026-12-28，基于 `atto` 的 `311516d0` 合入 `exp/atto-v7011-lut` 的 `043e89b1`，本地标签 `atto-v7.0.12`。选择下方实验的三项组合，优先减少 CPU LUT。保留 13 位 PC、32 位计时器、JTAG 和同一个 MULTALU36X18。未上板、未推送。

## 正式版实测

GW1NSR-4C，Gowin Education 1.9.11.03，27 MHz，place 2、route 2。CPU 取综合报告 system_cpu 子树，整机取布局布线报告。两版 CPU 均为 34 FF、13 ALU、2 BSRAM、1 DSP，整机均为 163 FF、48 ALU、8 BSRAM、1 DSP。

| 默认版 | CPU LUT | DSP 外围 LUT | 整机 LUT | 整机 MUX5 / MUX6 | CLS | Fmax MHz | 建立 / 保持 ns |
|---|---:|---:|---:|---:|---:|---:|---:|
| V7.0.11 | 253 | 47 | 462 | 293 / 61 | 519 | 30.131 | 2.283 / 0.411 |
| V7.0.12 | 246 | 40 | 454 | 301 / 77 | 532 | 28.242 | 0.814 / 0.408 |

CPU 减少 7 LUT（2.77%），整机减少 8 LUT（1.73%）。额外的宽选择器使 CLS 增至 532。Fmax 降低 1.889 MHz，27 MHz 建立和保持违例端点均为 0。当前最紧路径从数据 RAM 经加载符号、DSP 窗口和写回选择到下降沿寄存器堆。

| Verilator | 周期 | 退休指令 | EX 有效拍 | 每 MHz | 27 MHz | 28.242 MHz |
|---|---:|---:|---:|---:|---:|---:|
| CoreMark | 523099 | 250881 | 266701 | 1.911684 | 51.62 | 53.99 |
| Dhrystone 100 次，DMIPS | 74228 | 36213 | 36214 | 0.766762 | 20.70 | 21.65 |

分数按仿真周期折算。两项基准的 results.json 与 V7.0.11 逐字节一致。

## 验证和交付

正式版 20/20 项定向仿真通过，乘移测试完成 113664 次寄存器堆写回检查，额外 EX 周期为 36736。与前版对比，板级 RTL、约束、固件、寄存器堆初始化和工程配置共 15 个输入逐字节相同。与实验候选对比，生成的 MuraxJtag.v 完全一致，.vo 和 .fs 仅创建时间不同。地址和 DSP 窗口 SAT、C[15:2] 的 14 个 MUX5 驱动检查、SP 原语和两组 JTAG 仿真均通过。

`dist/V7.0.12/` 的 22 个工程文件和 2 个发布文件通过 SHA256 校验。旧版 V7.0.11 的两份清单也通过校验。ZIP 解压到 `build/v7012_rebuild/` 并运行 `gw_sh.exe build_gowin.tcl` 后，AttoV7.vo 和 AttoV7.fs 与正式版仅创建时间不同。正式工程和重建工程的布线网表均通过 768 次独热读回检查，无 SDF。

按[环境记录](docs/environment.md)设置工具路径，在当前版本工作树运行。下方旧版命令中的 ATTO_FEEDBACK_MUX5 宏仅适用于旧版网表。V7.0.12 使用 valid_6 和 valid_5 作为 SP 清零逻辑的激励点。

```powershell
$env:PATH="$env:OSS_CAD_SUITE/bin;$env:OSS_CAD_SUITE/lib;$env:PATH"
./script/release_fazy/build.ps1 -Version 7.0.12 -Gowin (Get-Command gw_sh.exe).Source
$d = 'build/v7012_socdsp0_soc'
$p = "$env:GOWIN_IDE/simlib/gw1n/prim_sim.v"
python -B tests/fazy/atto_ex_redirect.py $d
python -B tests/fazy/atto_dsp_window.py $d --routed --feedback-mux
python -B script/release_fazy/test_dsp.py --version 7.0.12 --rtl "$d/MuraxJtag.v"
python -B script/release_fazy/benchmark.py $d
iverilog -g2012 -s sp_hold_tb -o build/v7012-sp.vvp tests/interconnect/sp_hold_tb.v $p
vvp build/v7012-sp.vvp
iverilog -g2012 -DSYNTHESIS -s routed_onehot -o build/v7012-gate.vvp "$d/impl/pnr/MuraxV4.vo" "$d/gw_jtag.v" $p tests/interconnect/atto_onehot_routed_tb.v
vvp build/v7012-gate.vvp
$tb = (Resolve-Path tests/jtag/murax_jtag_status8_tb.v).Path
$top = 'jtag_user1_word_loader_sync_tb'
Push-Location $d
foreach ($r in 0,1) {
    iverilog -g2012 -DSYNTHESIS -DAREA_DSP_REG -DFAZY_NO_BOUNDS -DJTAG_ACK_DURING_DROP -s $top -P "$top.USER2_SCAN_WIDTH=8" -P "$top.USER2_SYS_SYNC=1" -P "$top.RAM_RESULTS=$r" -o "jtag$r.vvp" MuraxJtag.v $p rtl/jtag_user1_word_loader_ram.v rtl/jtag_user1_word_loader_sync_ip.v $tb
    vvp "jtag$r.vvp"
}
Pop-Location
python -B script/release_fazy/package_atto.py --version 7.0.12
```

---

# Atto V7.0.11 默认版 LUT 实验

2026-12-28，14:53 本地开始。以 `atto` 的 `311516d0d2063804a4ecdc734e2d6d2b54938f46` 为基线，在独立分支 `exp/atto-v7011-lut` 测试 DSP 第二字节共享、立即数门控和移位行译码。实验目录没有复制原构建目录。沿用 V7.0.11 构建入口，未合入、发版或上板。

## 面积与时序

GW1NSR-4C、Gowin Education 1.9.11.03、27 MHz，place 2、route 2。CPU 取综合报告 system_cpu 子树，DSP 外围包含在 CPU 内。整机取布线报告。所有布线成功的方案均为 CPU 34 FF、13 ALU、2 BSRAM，整机 163 FF、48 ALU、8 BSRAM，均用 1 个 MULTALU36X18。保留 13 位 PC、32 位计时器和 JTAG。

| 构建 | DSP 外围 LUT | CPU LUT | 整机 LUT | 整机 MUX5 / MUX6 | CLS | Fmax MHz | 建立 / 保持 ns |
|---|---:|---:|---:|---:|---:|---:|---:|
| base | 47 | 253 | 462 | 293 / 61 | 519 | 30.131 | 2.283 / 0.411 |
| byte（放置失败） | 40 | 248 | — | — | — | — | — |
| imm | 47 | 251 | 458 | 293 / 61 | 517 | 28.617 | 2.094 / 0.418 |
| row | 47 | 253 | 458 | 293 / 61 | 518 | 28.558 | 1.665 / 0.408 |
| imm-row | 47 | 253 | 459 | 293 / 61 | 517 | 28.487 | 0.967 / 0.415 |
| byte-tap | 40 | 248 | 456 | 301 / 77 | 530 | 28.463 | 0.952 / 0.709 |
| byte-tap-imm | 40 | 248 | 452 | 301 / 77 | 525 | 27.986 | 0.653 / 0.709 |
| **byte-tap-imm-row** | **40** | **246** | **454** | **301 / 77** | **532** | **28.242** | **0.814 / 0.408** |

按 CPU LUT 优先保留三项组合。CPU 直属逻辑仍为 206 LUT，DSP 外围净省 7 LUT。整机少 8 LUT，多 13 CLS，Fmax 降低 1.889 MHz。最紧建立路径从数据 RAM 经 readWord[31]、符号选择、pick、第二字节公共 LUT 和写回选择到下降沿寄存器堆。若优先控制 CLS，imm 单项同时减少 CPU 2 LUT 和整机 2 CLS。各项映射相互影响，不能叠加单项收益。

## 改动和失败记录

- byte 让 P[31:24] 同时驱动写回位 15:8 与 31:24，保持低字节不受加载符号影响。第二字节写回在两个 MUX5 之后用 MUX6。直接让第 12 位 C 端反馈也用 MUX6 时，地址和窗口 SAT 通过，但 Gowin PR0003 报一对 MUX5/MUX6 无法放置。
- tap 在 C[15:13]、C[11:3] 使用逻辑 LUT 的 RS1 透传，C[12] 直接选 RS1 或 U 立即数贡献。14 个 C[15:2] 反馈选择器均为 MUX5。保留原 DSP 生命周期、访存拍数和寄存器堆地址。
- imm 将 I/J 与 S/B 的位 3、4 来源和使能合并进每位一个 LUT4。row 用移位量低两位非零标志作为右移借位，按方向直接译码四行，保留减法全选和 Store 数据复用。
- 加强 Yosys 操作数检查与布线引脚检查至 C[15:2]。仅在实验生成 RTL 副本去掉 C[12] 上的 U 立即数项后，SAT 找到指令 0x00001617 的反例。运行 Yosys 时需要将 OSS CAD Suite 的 bin 和 lib 同时放在进程 PATH 前端。

## 验证与复现

默认版 20/20 项定向仿真通过，乘移回归检查 113664 次 RF 写回、36736 个额外 EX 周期。SP 原语、两组 JTAG、布线网表 768 次独热读回（无 SDF）通过。基线与最终版的工程、板级 RTL、约束、固件及寄存器堆初始化共 15 个输入逐字节相同。所有完成布线的方案在 27 MHz 下均为 0 个建立和保持违例端点。

基线重新生成的 RTL 与正式默认版 SHA256 一致。三项组合整理后使用标准入口重建，生成 RTL 和候选完全相同，布线网表和位流去掉时间字段后一致。其余方案仅用于比较。各方案补丁、构建日志及报告留在实验工作树的 `build/` 下。基准和回归使用 `build/byte-tap-imm-row`，标准入口重建的 `build/v7011_socdsp0_soc` 另行通过了扩展 SAT 和布线引脚检查。

Verilator 的 results.json 与正式 V7.0.11 逐字节一致。CoreMark 为 523099 拍、250881 条退休指令、1.911684/MHz，Dhrystone 100 次为 74228 拍、36213 条退休指令、0.766762 DMIPS/MHz。按 27 MHz 折算为 51.62 CoreMark 和 20.70 DMIPS。

在新实验工作树按环境记录设置 JAVA_HOME、SBT_HOME、GOWIN_IDE 和 OSS_CAD_SUITE。下列命令使用标准输出目录。该候选的 SP 清零网表激励使用 valid_6、valid_5，因此无需旧版的 ATTO_FEEDBACK_MUX5 宏。

```powershell
$env:PATH="$env:OSS_CAD_SUITE/bin;$env:OSS_CAD_SUITE/lib;$env:PATH"
./script/release_fazy/build.ps1 -Version 7.0.11 -Gowin (Get-Command gw_sh.exe).Source
$d = 'build/v7011_socdsp0_soc'
$p = "$env:GOWIN_IDE/simlib/gw1n/prim_sim.v"
python -B tests/fazy/atto_ex_redirect.py $d
python -B tests/fazy/atto_dsp_window.py $d --routed --feedback-mux
python -B script/release_fazy/test_dsp.py --version 7.0.11 --rtl "$d/MuraxJtag.v"
python -B script/release_fazy/benchmark.py $d
iverilog -g2012 -s sp_hold_tb -o build/sp.vvp tests/interconnect/sp_hold_tb.v $p
vvp build/sp.vvp
iverilog -g2012 -DSYNTHESIS -s routed_onehot -o build/gate.vvp "$d/impl/pnr/MuraxV4.vo" "$d/gw_jtag.v" $p tests/interconnect/atto_onehot_routed_tb.v
vvp build/gate.vvp
```

两组 JTAG 采用下方 V7.0.11 正式记录中的命令，RAM_RESULTS 取 0 和 1。

---

# Atto V7.0.11 默认版合入记录

2026-12-28 · 由 V7.0.10（`f0214434`）合入 `68cd1e55`，包含前置的 `7afff969`。本地标签 `atto-v7.0.11`。以下两节保留两轮实验的对照和失败记录。

## 2026-12-28 实板验证

对本地标签 `atto-v7.0.11`（`978c5380`）的默认交付件进行一次实板短测。Tang Nano 4K，GW1NSR-4C，ID `0x0100981B`，USB Debugger A 通道 0，位置 305。Gowin Programmer Education 1.9.11.03 执行一次 SRAM Program and Verify，返回 Verify success，状态 `0x0003B020`。未写 Flash。

`dist/V7.0.11/AttoV7.0.11.fs`、release 中的位流与正式布线输出 SHA256 均为 `e562e96ab8776f5f8a9c4b9a6d3e4ebec2e189c9a78576f427a23e779b984eaf`。22 个工程文件和 2 个发布文件均通过校验。保留了生成时的原始 ZIP 和校验清单。

| 固件 | USER1 逐字回读 | 数据 RAM 0x2000 起的状态 / 周期 / 详情（十六进制） | 实板周期 | 与仿真相差 | 按 27 MHz 折算 |
|---|---:|---|---:|---:|---:|
| Dhrystone 100 次 | 2088 / 2088 | 80000000 / 000121F4 / 00000000 | 74228 | 0 | 20.70 DMIPS |
| CoreMark | 2246 / 2246 | 80000000 / 0007FB5B / 00000000 | 523099 | 0 | 51.62 CoreMark |

两项均先暂停 CPU，写入固件并完整回读，再释放 CPU。等待 300 ms 后暂停 CPU，从 0x2000 读取 8 个字。最后保留 CoreMark 结果，CPU 处于 HOLD。计分使用板载标称 27 MHz 和板上周期计数，未测量振荡器频率，也未在布线 Fmax 下运行。退休指令数与 EX 有效拍仅来自仿真。

实测使用交付目录的 `program_fpga_sram.ps1`，先带 `-CheckOnly` 读取设备，再以 `-Channel 0 -Location 305` 配置 SRAM。依次使用 `tools/jtag_port/host/murax_jtag_load.py` 加载 `firmware/dhrystone_100.bin`、`firmware/coremark.bin`，参数为 `--memory-bytes 12288 --channel 0`。每项使用 `murax_read_results.py --channel 0` 读回。D2XX 使用同版 Programmer 的 ftd2xx.dll。编程、下载和读回日志在本机 `build/v7011-board/`。

## 正式版本对照

Tang Nano 4K，Gowin Education 1.9.11.03，27 MHz，place 2、route 2。CPU 读取综合报告 system_cpu，整机读取布局布线报告。两版 CPU 均为 34 FF、13 ALU、2 BSRAM、1 DSP，整机均为 163 FF、48 ALU、8 BSRAM、1 DSP。

| 版本 | DSP 外围 LUT | CPU LUT | 整机 LUT | 整机 MUX5 / MUX6 | CLS | Fmax MHz | 最小建立 / 保持 ns |
|---|---:|---:|---:|---:|---:|---:|---:|
| V7.0.10 | 53 | 258 | 464 | 277 / 53 | 501 | 29.972 | 3.006 / 0.408 |
| V7.0.11 | 47 | 253 | 462 | 293 / 61 | 519 | 30.131 | 2.283 / 0.411 |

[写回和反馈](src/fazy/scala/ExMulShift.scala)共享 P[23:16]，Load 符号只影响写回位 31 至 8。[DSP 算术输入](src/fazy/scala/FazyDatapath.scala)复用已有逻辑 LUT 和链接地址增量。C[7:2] 的六个选择器从第一轮实验的 MUX6 改成 MUX5。相对正式 V7.0.10 仍增加 8 个高半字窗口 MUX6。CPU 节省 1.94% LUT，整机节省 0.43% LUT，CLS 增加 3.59%。27 MHz 建立与保持违例端点均为 0。

## 验证与交付

默认版 20/20 项定向仿真通过，按 dual18 和其余 19 项分组，逐项确认 FAZY_ONEHOT_READ。dual18 检查 113664 次寄存器堆写回，额外 EX 周期 36736。Verilator 的 results.json 与 V7.0.10 逐字节相同。

正式版的板级 RTL、工程配置、固件和初始化文件等 15 个输入与 V7.0.10 相同。与 linkcross 实验相比，生成的 RTL 和寄存器堆初始化文件逐字节相同，布线网表与位流只有创建时间不同。窗口 SAT、DSP 引脚和符号路径检查、PC 与地址 SAT、SP 原语、两组 JTAG 通过。正式版布线网表通过 768 次无 SDF 读回检查。

交付目录 `dist/V7.0.11/` 的 22 个工程文件和 2 个发布文件均通过 SHA256 校验。解压发布 ZIP 并执行 `gw_sh.exe build_gowin.tcl`，重建的 AttoV7.vo 和 AttoV7.fs 仅创建时间不同，网表也通过 768 次读回。V7.0.10 原有交付件的校验通过。

| Verilator | 周期 | 退休指令 | EX 有效拍 | 每 MHz | 27 MHz | 30.131 MHz |
|---|---:|---:|---:|---:|---:|---:|
| CoreMark | 523099 | 250881 | 266701 | 1.911684 | 51.62 | 57.60 |
| Dhrystone 100 次，DMIPS | 74228 | 36213 | 36214 | 0.766762 | 20.70 | 23.10 |

按[环境记录](docs/environment.md)配置工具链，在对应版本的工作树运行。上表分数由仿真周期折算。交付件在本机生成，未推送。

```powershell
./script/release_fazy/build.ps1 -Version 7.0.11 -Gowin "$env:GOWIN_IDE/bin/gw_sh.exe" -Java "$env:JAVA_HOME/bin/java.exe" -Launcher "$env:SBT_HOME/bin/sbt-launch.jar"
$d = 'build/v7011_socdsp0_soc'
$p = "$env:GOWIN_IDE/simlib/gw1n/prim_sim.v"
python -B script/release_fazy/test_dsp.py --version 7.0.11 --rtl "$d/MuraxJtag.v"
python -B tests/fazy/atto_ex_redirect.py $d
python -B tests/fazy/atto_dsp_window.py $d --routed --feedback-mux
python -B script/release_fazy/benchmark.py $d
iverilog -g2012 -s sp_hold_tb -o build/v7011-sp.vvp tests/interconnect/sp_hold_tb.v $p
vvp build/v7011-sp.vvp
iverilog -g2012 -DSYNTHESIS -DATTO_FEEDBACK_MUX5 -s routed_onehot -o build/v7011-gate.vvp "$d/impl/pnr/MuraxV4.vo" "$d/gw_jtag.v" $p tests/interconnect/atto_onehot_routed_tb.v
vvp build/v7011-gate.vvp
$tb = (Resolve-Path tests/jtag/murax_jtag_status8_tb.v).Path
$top = 'jtag_user1_word_loader_sync_tb'
Push-Location $d
foreach ($r in 0,1) {
    iverilog -g2012 -DSYNTHESIS -DAREA_DSP_REG -DFAZY_NO_BOUNDS -DJTAG_ACK_DURING_DROP -s $top -P "$top.USER2_SCAN_WIDTH=8" -P "$top.USER2_SYS_SYNC=1" -P "$top.RAM_RESULTS=$r" -o "jtag$r.vvp" MuraxJtag.v $p rtl/jtag_user1_word_loader_ram.v rtl/jtag_user1_word_loader_sync_ip.v $tb
    vvp "jtag$r.vvp"
}
Pop-Location
python -B script/release_fazy/package_atto.py --version 7.0.11
```

---

# Atto 低字节反馈 C[7:2] 的六个选择器

2026-12-28 · `exp/atto-v7010-mux` · 上轮分离版 `7afff969`（split）· 正式默认版 `atto-v7.0.10`（`f0214434`）。仅在本实验工作树从源码构建，没有复制 build 目录，未改正式版、版本号或交付件。

**结果**　DSP C[7:2] 的六个 MUX2_LUT6 全部改为 MUX2_LUT5。保留 linkcross。与 split 相比，CPU 少 1 LUT，整机少 4 LUT，Fmax 增加 0.887 MHz，CLS 增加 2 个。对比正式版，CPU 少 5 LUT，整机少 2 LUT，CLS 多 18 个。结论限于本次布线，尚未实现整机 CLS 降低。

## 连接方式

1. **改算术输入，保留反馈**。[FazyDatapath.scala](src/fazy/scala/FazyDatapath.scala) 在默认 13 位 PC、DSP 输出寄存配置下，将 DSP 的算术输入第 3 至 7 位接到已有逻辑 LUT。算术、加载和有序分支使用逻辑编码 00，输出直接传递 RS1。U 型及带链接的跳转在端口一读零，U 型高位由另一路供给。相等分支使用 XOR，早跳目标由原地址链产生，DSP 低字节不作为该目标。移位、乘法和逻辑操作在 C 端选择反馈。PC 取指和重定向地址仍走原 SRC1 通路。
2. **保留链接地址的加 4**。第 2 位用 RS1[2] 或 PC_INCREMENT。带链接的 JAL/JALR 需要在 DSP 求 PC+4。布线网表中此项和已有的 execute_FazySrc_ordinaryA[2] 共用 LUT 输出。位 3 至 7 各有一个逻辑 LUT 直接驱动选择器。六组均满足 MUX5 的 LUT 连接要求，避开上轮 flat 的 CK3001。没有新加法链、周期、FF、DSP 或寄存器堆占用。
3. **重排高半字**。[ExMulShift.scala](src/fazy/scala/ExMulShift.scala) 保持低字节 center 与清零条件。对 i=0…7，第一路在 center 与 P[i] 间按 left 选择，第二路在 P[i+32] 与 pick 间按 fill 选择。仅 !left && (right || fill) 时选第二路。低字节仍与 Load 符号隔离，SLT 覆盖位 0 前取反馈。高半字的八个窗口 MUX6 保留。

## 同口径实测

Tang Nano 4K、Gowin Education 1.9.11.03、27 MHz，place 2、route 2。DSP 外围和 CPU 取综合 XML 的 execute_FazyMul_unit 与 system_cpu，CPU 已含 DSP 外围。整机 LUT 与 CLS 取布线报告，MUX5/6 取网表实例。各行 CPU 34 FF、13 ALU、2 BSRAM、1 DSP，整机 163 FF、48 ALU、8 BSRAM、1 DSP。全部建立和保持违例端点为 0。

| 方案 | DSP 外围 LUT | CPU LUT | 整机 LUT | MUX5 / MUX6 | CLS | Fmax MHz | 最小建立 / 保持 ns |
|---|---:|---:|---:|---:|---:|---:|---:|
| 正式 V7.0.10 | 53 | 258 | 464 | 277 / 53 | 501 | 29.972 | 3.006 / 0.408 |
| 上轮 split | 46 | 254 | 466 | 287 / 67 | 517 | 29.244 | 2.287 / 0.565 |
| tap | 46 | 254 | 466 | 293 / 61 | 523 | 27.239 | 0.163 / 0.692 |
| link | 46 | 254 | 466 | 293 / 61 | 516 | 27.664 | 0.445 / 0.565 |
| mix | 46 | 255 | 463 | 293 / 61 | 521 | 29.622 | 1.639 / 0.558 |
| tapcross | 47 | 253 | 462 | 293 / 61 | 518 | 29.233 | 1.415 / 0.565 |
| **linkcross** | **47** | **253** | **462** | **293 / 61** | **519** | **30.131** | **2.283 / 0.411** |

tap 从地址链第 2 位顺序取指选择前取值，link 直接取 RS1[2] 或链接增量，mix 改取逻辑单元位 2 或链接增量。带 cross 后缀的两行还重排了高半字。五个方案均通过 DSP 操作数、地址与窗口 SAT、符号路径及 C 端选择器检查。只有 linkcross 进行完整回归。各试验的源码差异与日志在本地 `build/<方案>.patch` 和 `build/<方案>.log`。

- 从 split 到 link 单改反馈，MUX6 少 6 个，MUX5 同步多 6 个，LUT 不变。linkcross 的 CPU 直属 LUT 从 split 的 208 降至 206，DSP 外围从 46 增至 47，净省 1 个。MUX 总数不变，选择器级别变化不能直接按数量折算成 CLS。
- link 的 CLS 最少，但 27 MHz 的建立余量只有 0.445 ns。两种 cross 方案的 CPU 和整机 LUT 相同。linkcross 比 tapcross 多 1 CLS，频率高 0.898 MHz，优先保留时序余量。相对正式版，新增的 8 个 MUX6 仍来自高半字共享窗口。
- linkcross 的全周期限制路径是指令寄存器 FazyPipeline_saved_9 到 DSP A[16]，余量 3.849 ns。最紧的半周期路径为数据 RAM 高半字 DO[15] 到 RF DI[18]，余量 2.283 ns。两份寄存器堆均仅在位 8 至 31 能沿 LUT/MUX 连线反映 pick 的影响。

按布线网表实例前缀计数，下面各层包含其子层，不能相加。DSP 外围去掉的六个 MUX6 是 wideMux_55 至 wideMux_60。剩下 18 个中，8 个用于高半字选择，10 个用于立即数保持与反馈符号选择。

| MUX5 / MUX6 | 正式版 | split | linkcross |
|---|---:|---:|---:|
| execute_FazyMul_unit | 81 / 10 | 91 / 24 | 97 / 18 |
| system_cpu | 233 / 37 | 243 / 51 | 249 / 45 |
| 整机 | 277 / 53 | 287 / 67 | 293 / 61 |

## 验证与复现

[操作数检查](tests/fazy/atto_ex_redirect.py)直接核对生成 RTL 中的 DSP C[7:2]，覆盖加减、大小比较、有序分支、加载、U 型、带链接跳转，并保留原 PC、跳转重试和 DSP 保护位证明。在内存中分别移除链接加 4 项、将 C 端算术输入位 7 至 3 清零，SAT 均找到反例。[窗口检查](tests/fazy/atto_dsp_window.py) 的 --feedback-mux 从布线后唯一 MULTALU36X18 的 C 总线反查每个驱动，旧 split 检出六个 MUX6，各新方案均为六个 MUX5。

[网表测试](tests/interconnect/atto_onehot_routed_tb.v)原先按 valid_6、valid_5 驱动，直接运行在第 2 次检查失败。linkcross 的 SP 输出复位译码仍为 LUT3 8'h90，地址及请求输入分别变成 valid_7 和 valid_4。宏只切换这两个激励点，保留实际译码、SP 复位和读回网络。正式版不带宏和实验版带宏都通过 768 次读回，无 SDF。

使用[项目工具链](docs/environment.md)在实验树运行。保留的独立测试输出是 build/linkcross，标准入口复建输出是 build/v7010_socdsp0_soc。

```powershell
./script/release_fazy/build.ps1 -Version 7.0.10 -Gowin "$env:GOWIN_IDE/bin/gw_sh.exe" -Java "$env:JAVA_HOME/bin/java.exe" -Launcher "$env:SBT_HOME/bin/sbt-launch.jar"
$d = 'build/v7010_socdsp0_soc'
$p = "$env:GOWIN_IDE/simlib/gw1n/prim_sim.v"
python -B script/release_fazy/test_dsp.py --version 7.0.10 --rtl "$d/MuraxJtag.v"
python -B tests/fazy/atto_ex_redirect.py $d
python -B tests/fazy/atto_dsp_window.py $d --routed --feedback-mux
python -B script/release_fazy/benchmark.py $d
iverilog -g2012 -s sp_hold_tb -o build/v7010-sp.vvp tests/interconnect/sp_hold_tb.v $p
vvp build/v7010-sp.vvp
iverilog -g2012 -DSYNTHESIS -DATTO_FEEDBACK_MUX5 -s routed_onehot -o build/v7010-gate.vvp "$d/impl/pnr/MuraxV4.vo" "$d/gw_jtag.v" $p tests/interconnect/atto_onehot_routed_tb.v
vvp build/v7010-gate.vvp
$tb = (Resolve-Path tests/jtag/murax_jtag_status8_tb.v).Path
$top = 'jtag_user1_word_loader_sync_tb'
Push-Location $d
foreach ($r in 0,1) {
    iverilog -g2012 -DSYNTHESIS -DAREA_DSP_REG -DFAZY_NO_BOUNDS -DJTAG_ACK_DURING_DROP -s $top -P "$top.USER2_SCAN_WIDTH=8" -P "$top.USER2_SYS_SYNC=1" -P "$top.RAM_RESULTS=$r" -o "jtag$r.vvp" MuraxJtag.v $p rtl/jtag_user1_word_loader_ram.v rtl/jtag_user1_word_loader_sync_ip.v $tb
    vvp "jtag$r.vvp"
}
Pop-Location
```

默认版定向回归 20/20 项通过，按 19 项及 dual18 分组，两路均逐项检查 FAZY_ONEHOT_READ。dual18 检查 113664 次寄存器堆写回，额外 EX 周期 36736。本轮 linkcross 通过了 SP 原语、两组 JTAG 和窗口与地址 SAT。标准入口复建的 RTL 和 RF 初始化逐字节相同，网表及位流仅创建时间不同。复建也通过窗口 SAT、C 引脚和符号路径追踪、768 次网表读回。未上板，未推送。

Verilator results.json 与 V7.0.10 逐字节相同。CoreMark 523099 周期、250881 条退休、266701 个 EX 有效拍，1.911684/MHz，27 MHz 折算 51.62，30.131 MHz 折算 57.60。Dhrystone 100 次为 74228 周期、36213 条退休、36214 个 EX 有效拍，0.766762 DMIPS/MHz，27 MHz 折算 20.70 DMIPS，30.131 MHz 折算 23.10 DMIPS。

---

# Atto V7.0.10 低字节复用与 Load 符号扩展

2026-12-28 · 实验分支 `exp/atto-v7010-byte` · 正式基线 `atto-v7.0.10` / `f0214434`。只测默认版，Tang Nano 4K，Gowin Education 1.9.11.03，27 MHz。所有实验均从源码在本工作树内生成，不复制其他工作树的 build 目录。基线使用正式版原始报告。正式分支和交付件未变。

**结论**　高半字单独处理符号扩展，可以让低字节避开 RAM 符号选择。保留 split 作为已验证的实验实现。它把 DSP 外围从 53 降至 46 LUT，整个 CPU 从 258 降至 254 LUT（−1.55%），建立余量从旧低字节对照的 0.040 提升至 2.287 ns。但与正式版相比，整机增加 2 LUT 和 16 CLS，Fmax 下降 0.728 MHz。七版分离方案都没能同时缩小 CPU 和整机 CLS，建议正式版维持原设计。

## 数据路径

前一轮 eqbyte 在同时改动地址译码时测得 252 CPU LUT、458 整机 LUT、514 CLS、25.358 MHz，建立违例 13 个。本轮撤去地址变更，所有方案都沿用正式地址链和总线。下表中的 plain 是用原低字节逻辑重新生成的独立对照。两次布线结果不能将频率差单独归因于地址逻辑。

在 [ExMulShift.scala](src/fazy/scala/ExMulShift.scala) 中，令 P 是 DSP 寄存输出，i 取 0 至 7。P[i+16] 在普通窗口用于写回位 i+16，在右移窗口用于写回位 i。原实验把符号填充也放入公共 LUT。split 对每一对输出采用以下选择顺序。

```text
clearByte = left || P[53]
fill      = Load 填充请求 || P[53]
pick      = right || (Load 填充请求 && Load 符号)
center    = clearByte ? 0 : P[i+16]
lo[i]     = !right && !clearByte ? P[i] : center
shifted   = right ? P[i+32] : center
special   = left ? P[i] : pick
hi[i]     = left || fill ? special : shifted
```

- 低字节取值不再依赖 Load 符号。SLT 写回仍由 P[32] 单独覆盖第 0 位，DSP 的 C 端反馈仍取覆盖前的 lo。Decode 的清零标志、停顿使能、地址低位、指令预存和乘移拍数保持原样，没有新 FF、额外 DSP 或寄存器堆暂存。
- 位 2 至 7 的 C 端反馈改由 MUX2_LUT6 连接。尝试保留 MUX2_LUT5 的 flat 通过窗口 SAT，但在合成时触发 CK3001。wideMux_55 两路来自 lhs[2] 和 feedback[2]，没有满足器件要求的直接 LUT 输入。位 0 和 1 可保留 MUX2_LUT5。
- [窗口验证脚本](tests/fazy/atto_dsp_window.py) 使用生成的 ExMulShift，将 DSP 寄存结果切为任意 54 位，按正式版整字窗口独立计算期望值。SAT 检查 32 位写回、C[31:0]、地址低两位和比较结果。检查范围不包括 DSP 内部时序，也不假定窗口标志互斥。
- 负对照 plain 的 SAT 找到 fill=1、right=1、left=0、P[53]=0 的反例。此时低字节本应取 P[23:16]，原共享逻辑会把 pick 填到低字节。plain 的 center 在 clearByte 时清零，在 fill 时选 pick，否则选 P[i+16]。高半字优先取左移的 P[i]，其余情况在 pick && !fill 时取 P[i+32]，否则取 center。该反例是否可由有效指令触发没有得到证明。所有分离方案都通过了不带该假设的检查。另在内存中分别从 split 的位 0 选择去掉 right 条件、从位 16 选择去掉 fill 条件，窗口 SAT 两次都找到了反例。

## 综合和布局布线结果

DSP 外围及 CPU LUT 分别读取 `MuraxV4_syn_rsc.xml` 的 execute_FazyMul_unit 和 system_cpu。CPU 已含 DSP 外围。整机 LUT、CLS 取 `MuraxV4.rpt.txt`，MUX5/6 是布线网表中 MUX2_LUT5/6 的实例数，不与 LUT 相加。时序取 `MuraxV4_tr_content.html`。以下均为同一组选项，CPU 固定 34 FF、13 ALU、2 BSRAM、1 DSP，整机固定 163 FF、48 ALU、8 BSRAM、1 DSP。表内各行建立和保持违例端点均为 0。

| 方案 | DSP 外围 LUT | CPU LUT | 整机 LUT | MUX5/6 | CLS | Fmax MHz | 最小建立/保持 ns |
|---|---:|---:|---:|---:|---:|---:|---:|
| 正式版 | 53 | 258 | 464 | 277/53 | 501 | 29.972 | 3.006/0.408 |
| plain，旧低字节对照 | 47 | 253 | 463 | 287/67 | 512 | 27.057 | 0.040/0.709 |
| **split，高半字独立填充** | **46** | **254** | **466** | **287/67** | **517** | **29.244** | **2.287/0.565** |
| cross，重排高位选择 | 47 | 253 | 462 | 287/67 | 522 | 27.605 | 0.747/0.558 |
| swap，翻转 special 的端口及选择极性 | 47 | 255 | 467 | 287/67 | 517 | 28.307 | 1.454/0.704 |
| pair，仅位 1:0 | 52 | 260 | 472 | 281/55 | 509 | 30.786 | 2.879/0.708 |
| half，仅位 3:0 | 50 | 258 | 470 | 283/59 | 518 | 29.897 | 1.973/0.411 |
| upper，仅位 7:4 | 50 | 258 | 470 | 281/61 | 510 | 29.069 | 1.606/0.692 |
| skipretry，仅位 7:2 | 48 | 256 | 468 | 283/65 | 507 | 28.893 | 1.805/0.708 |

cross 先在 center 和 P[i] 之间按 left 选择，再在 P[i+32] 和 pick 之间按 fill 选择，最后由 !left && (right || fill) 选取第二路。它的 CPU 和整机 LUT 最少，代价是 CLS 增加 21，建立余量仅 0.747 ns。缩小共享范围时，未选中的数据位和 C 端反馈都恢复原版。skip 首次启动未完成 Scala 生成，独立重试记为 skipretry。

split 的 CPU 直属 LUT 从 205 变为 208，抵消了 DSP 外围节省的 7 个中的 3 个。CPU 以外的综合 LUT 合计增加 6 个，主要来自未改源码的 loader、SoC 直属和指令 RAM 控制。专用 MUX5 增加 10 个、MUX6 增加 14 个，布局布线后 CLS 实测增加 16。不同逻辑层级的映射随综合而变，不能从 LUT 总数直接推算 CLS。

## 网表和时序核对

- plain 最紧路径从数据 RAM 高半字 DO[7] 经 readWord[23]、符号选择、pick、共享 LUT、写回选择到 RF DI[4]。split 的最小建立余量出现在低半字 DO[7] 到 RF DI[23]，符号选择仍负责高位扩展。限制 split Fmax 的整周期路径从指令寄存器经过译码、写数据选择到数据 RAM。
- 脚本的 `--routed` 选项从 pick 沿布线网表 LUT 和专用 MUX 的组合连线追踪到两份 RF 的 DI，不跨寄存器。旧对照可以到达位 0 至 31。正式版及七个分离方案均只到达位 8 至 31。该检查依赖当前 Gowin 的节点命名和端口格式。
- 后续若继续降低 CLS，优先研究如何减少低字节反馈新增的六个 MUX6，并保留 pick 到低字节的隔离。直接把它们改回 MUX5 已被 CK3001 排除。

## 复现和范围

按[工具链记录](docs/environment.md)配置环境。在实验树执行下列命令。每轮保留本树独立生成的输出，用方案名标识目录。标准入口复建与 split 的 RTL、RF 初始化逐字节相同，网表和位流只差创建时间。筛选用的源码差异在本地 `build/<方案>.patch`，不随 Git 提交。保留的 split 源码及窗口验证脚本随本实验分支提交。

```powershell
./script/release_fazy/build.ps1 -Version 7.0.10 -Gowin "$env:GOWIN_IDE/bin/gw_sh.exe" -Java "$env:JAVA_HOME/bin/java.exe" -Launcher "$env:SBT_HOME/bin/sbt-launch.jar"
$d = 'build/v7010_socdsp0_soc'
$p = "$env:GOWIN_IDE/simlib/gw1n/prim_sim.v"
python -B script/release_fazy/test_dsp.py --version 7.0.10 --rtl "$d/MuraxJtag.v"
python -B tests/fazy/atto_ex_redirect.py $d
python -B tests/fazy/atto_dsp_window.py $d --routed
python -B script/release_fazy/benchmark.py $d
iverilog -g2012 -s sp_hold_tb -o build/v7010-sp.vvp tests/interconnect/sp_hold_tb.v $p
vvp build/v7010-sp.vvp
iverilog -g2012 -DSYNTHESIS -s routed_onehot -o build/v7010-gate.vvp "$d/impl/pnr/MuraxV4.vo" "$d/gw_jtag.v" $p tests/interconnect/atto_onehot_routed_tb.v
vvp build/v7010-gate.vvp
$tb = (Resolve-Path tests/jtag/murax_jtag_status8_tb.v).Path
$top = 'jtag_user1_word_loader_sync_tb'
Push-Location $d
foreach ($r in 0,1) {
    iverilog -g2012 -DSYNTHESIS -DAREA_DSP_REG -DFAZY_NO_BOUNDS -DJTAG_ACK_DURING_DROP -s $top -P "$top.USER2_SCAN_WIDTH=8" -P "$top.USER2_SYS_SYNC=1" -P "$top.RAM_RESULTS=$r" -o "jtag$r.vvp" MuraxJtag.v $p rtl/jtag_user1_word_loader_ram.v rtl/jtag_user1_word_loader_sync_ip.v $tb
    vvp "jtag$r.vvp"
}
Pop-Location
```

默认版 20/20 项定向回归通过，实际执行 19 项和 dual18 一项，逐项启用 FAZY_ONEHOT_READ。dual18 检查 113664 次 RF 写回，额外 EX 周期 36736。split 通过 PC、地址和重试 SAT、SP 原语测试、两组 JTAG、无 SDF 布线网表读回 768 次。标准入口重建也通过网表 768 次和带 --routed 的窗口 SAT。其余变体仅做上文列出的筛选。未上板，未推送。

Verilator results.json 与正式版逐字节一致。CoreMark 523099 周期、250881 条退休、266701 个 EX 有效拍，1.911684/MHz，27 MHz 折算 51.62，按 29.244 MHz 折算 55.91。Dhrystone 100 次为 74228 周期、36213 条退休、36214 个 EX 有效拍，0.766762 DMIPS/MHz，27 MHz 折算 20.70 DMIPS，按 29.244 MHz 折算 22.42 DMIPS。

---

# Atto V7.0.10 默认版 · 操作数、移位译码和加载地址选择

2026-12-28，正式 `atto` 基于 V7.0.9（`425cb036`）合入 `exp/atto-v709-factor` 的 `c197a7cc`，本地标签 `atto-v7.0.10`。仅交付默认版，未上板，未推送。

**CPU 减少 3 LUT，整机减少 5 LUT 和 5 CLS，Fmax 提高 1.371 MHz。** 27 MHz 的建立余量增加 1.388 ns，保持余量减少 0.267 ns。

## 同条件测量

Gowin Education 1.9.11.03，GW1NSR-LV4CQN48PC6/I5，布局 2、布线 2。CPU 取综合报告 `system_cpu` 子树，整机取布线报告。均保留 13 位 PC、32 位计时器、完整 JTAG 和 1 个 MULTALU36X18。CPU 用 2 块 BSRAM，整机 8 块，无新增存储或寄存器堆地址复用。下表中生成 RTL 对照仅用于判断面积和时序，正式版对应实验中的 beta，功能回归使用正式构建。

| 方案 | CPU LUT / ALU / FF | 整机 LUT / ALU / FF | CLS | Fmax MHz |
|---|---:|---:|---:|---:|
| V7.0.9 | 261 / 13 / 34 | 469 / 48 / 163 | 506 | 28.601 |
| pc0，简化 PC 选择，生成 RTL | 261 / 13 / 34 | 469 / 48 / 163 | 498 | 27.402 |
| latesc，推迟 SB 数据复制并调整扫描输出，生成 RTL | 261 / 13 / 34 | 469 / 48 / 163 | 505 | 29.221 |
| pclatesc，合并以上两项，生成 RTL | 261 / 13 / 34 | 469 / 48 / 163 | 502 | 28.395 |
| pctap，简化 PC 选择并直接取 DSP 地址低位，生成 RTL | 260 / 13 / 34 | 471 / 48 / 163 | 501 | 30.560 |
| alpha，另改低两位操作数门控 | 259 / 13 / 34 | 465 / 48 / 163 | 505 | 28.027 |
| **V7.0.10，PC 选择、符号扩展、移位列译码和地址低位直取** | **258 / 13 / 34** | **464 / 48 / 163** | **501** | **29.972** |
| gamma，在候选方案上共享地址位 28 的进借位 | 260 / 13 / 34 | 469 / 48 / 163 | 504 | 29.013 |

- [操作数选择](src/fazy/scala/FazyDatapath.scala) 直接用 PC 反推 LUT 的输出选择位 3 至 10，删除原先两次以同一个 usePc 条件选择立即数的路径。位 11、12 的比较操作数复用高位的寄存器和符号扩展选择。CPU 中 MUX2_LUT5 从 231 增至 233，MUX2_LUT6 从 45 降至 37。整机分别从 275、61 变为 277、53。
- [移位列译码](src/fazy/scala/FazyDatapath.scala) 用移位量低两位、方向、减法标志直接产生 4 列。右移在模 4 下对调列 1、3，减法全选。16 路移位因子与 Store 写数据继续共享。试过把 SB 复制放到因子选择之后，直接改动因 Gowin CK3001 输入连接要求失败。让 JTAG 写数据位 8 至 15 也取扫描输入 LUT 后可布线，但没有降低 CPU LUT，未纳入正式版。
- [DSP 输出](src/fazy/scala/ExMulShift.scala)在寄存结果上直接引出地址低两位，经 [FazyPipeline](src/fazy/scala/FazyPipeline.scala) 送往 MEM。Load 时 DSP 内已保存完整地址和，停顿仍由同一个寄存器使能控制。该路径跳过了移位窗口和 SLT 写回选择。
- 综合层级 CPU 直属逻辑 208 → 205 LUT，DSP 外围仍为 53。Loader 103 → 101，SoC 直属 83 → 84，指令 RAM 控制 4 → 3。外围源码没有改动，后面三项属于综合映射差异。整机综合共 463 LUT，布线后为 464 LUT。

## 时序和跑分

27 MHz 最小建立和保持余量分别为 3.006 ns、0.408 ns，违例端点均为 0。限制 Fmax 的整周期路径仍从指令寄存器经译码、移位行选择和写数据选择到 DSP，终点从 A[14] 变为 A[17]，余量从 2.074 ns 增至 3.674 ns。最紧的半周期路径由 dual18Second 至寄存器堆 DI[25] 变为数据 RAM DO[15] 至寄存器堆 DI[29]。这些是相同选项下单次布线的结果。

Verilator 的 results.json 和 V7.0.9 逐字节相同。总分按对应频率折算。

| 测试 | 周期 | 退休指令 | EX 有效拍 | 每 MHz | 27 MHz | 原版 Fmax | V7.0.10 Fmax |
|---|---:|---:|---:|---:|---:|---:|---:|
| CoreMark | 523099 | 250881 | 266701 | 1.911684 | 51.62 | 54.68 | 57.30 |
| Dhrystone 100 次，DMIPS | 74228 | 36213 | 36214 | 0.766762 | 20.70 | 21.93 | 22.98 |

## 复现与验证

在正式 `atto` 工作树按[本机工具链](docs/environment.md)配置环境。标准入口 `build/v7010_socdsp0_soc` 和实验树的 `build/beta` 生成的 RTL 逐字节相同，布线网表与位流仅创建时间不同。15 个板级 RTL、工程、约束、固件和初始化输入均与 V7.0.9 一致。

```powershell
./script/release_fazy/build.ps1 -Version 7.0.10 -Gowin "$env:GOWIN_IDE/bin/gw_sh.exe" -Java "$env:JAVA_HOME/bin/java.exe" -Launcher "$env:SBT_HOME/bin/sbt-launch.jar"
$d = 'build/v7010_socdsp0_soc'
$p = "$env:GOWIN_IDE/simlib/gw1n/prim_sim.v"
python -B script/release_fazy/test_dsp.py --version 7.0.10 --rtl "$d/MuraxJtag.v"
python -B tests/fazy/atto_ex_redirect.py $d
python -B script/release_fazy/benchmark.py $d
iverilog -g2012 -s sp_hold_tb -o build/v7010-sp.vvp tests/interconnect/sp_hold_tb.v $p
vvp build/v7010-sp.vvp
iverilog -g2012 -DSYNTHESIS -s routed_onehot -o build/v7010-gate.vvp "$d/impl/pnr/MuraxV4.vo" "$d/gw_jtag.v" $p tests/interconnect/atto_onehot_routed_tb.v
vvp build/v7010-gate.vvp
$tb = (Resolve-Path tests/jtag/murax_jtag_status8_tb.v).Path
$top = 'jtag_user1_word_loader_sync_tb'
Push-Location $d
foreach ($r in 0,1) {
    iverilog -g2012 -DSYNTHESIS -DAREA_DSP_REG -DFAZY_NO_BOUNDS -DJTAG_ACK_DURING_DROP -s $top -P "$top.USER2_SCAN_WIDTH=8" -P "$top.USER2_SYS_SYNC=1" -P "$top.RAM_RESULTS=$r" -o "jtag$r.vvp" MuraxJtag.v $p rtl/jtag_user1_word_loader_ram.v rtl/jtag_user1_word_loader_sync_ip.v $tb
    vvp "jtag$r.vvp"
}
Pop-Location
python -B script/release_fazy/package_atto.py --version 7.0.10
```

正式回归使用同目录 RF 初始化文件，按 dual18 和其余 19 项分组运行，逐项确认 FAZY_ONEHOT_READ 已启用。20 项全部通过，dual18 完成 113664 次写回检查，额外 EX 周期为 36736。

[扩展 SAT 检查](tests/fazy/atto_ex_redirect.py)覆盖 PC、跳转重试、地址和运算，并校验移位首拍因子以及加载地址低位。实验阶段分别在独立副本中把地址低位固定为 0、将列 1 的 LUT 初始化从 0xff82 改为 0xff80，两个负对照都找到反例。SP 保持、清零和字节写测试、布线网表 768 次读回（无 SDF）、JTAG 两组 RAM_RESULTS 配置均通过。

交付目录 `dist/V7.0.10/` 的 22 个工程文件及 2 个发布文件均通过 SHA256 校验。解压 ZIP 后运行 `gw_sh.exe build_gowin.tcl`，Fmax 为 29.972 MHz，建立和保持违例端点均为 0。重建位流与随包位流仅创建时间不同，重建网表通过 768 次读回检查。V7.0.9 交付件校验通过。

---

# Atto V7.0.9 默认版 CPU 操作数复用

2026-12-28，正式 `atto` 基于 V7.0.8（`616bb753`）合入 `exp/atto-v708-area10` 的 `46cf81ae`，本地标签 `atto-v7.0.9`。仅交付默认版，未上板，未推送。

**CPU LUT 减少 34 个（11.53%），整机 LUT 减少 26 个（5.25%），整机 CLS 增加 58 个（12.95%）。** CPU 达到减少 10% LUT 的目标，整机未达到。

## 默认版实测

Gowin Education 1.9.11.03，GW1NSR-LV4CQN48PC6/I5，place 2、route 2。CPU 为综合报告 `system_cpu` 子树，整机为布线报告。保持 13 位 PC、32 位计时器、原有 JTAG、无外部中断和无额外边界检查。各项均使用 CPU 2 块、整机 8 块 BSRAM 和同一个 MULTALU36X18。未占用寄存器堆空闲地址。

| 方案 | CPU LUT / ALU / FF | 整机 LUT / ALU / FF | CLS | Fmax MHz |
|---|---:|---:|---:|---:|
| V7.0.8 | 295 / 13 / 34 | 495 / 48 / 163 | 448 | 29.013 |
| 单独保存 PC 低位，生成 RTL 对照 | 286 / 13 / 43 | 492 / 48 / 172 | 462 | 30.625 |
| 共享低位立即数和高位操作数，Scala | 273 / 13 / 34 | 477 / 48 / 163 | 490 | 29.432 |
| **V7.0.9 再改 DSP 位移暂存选择** | 261 / 13 / 34 | 469 / 48 / 163 | 506 | 28.601 |

V7.0.9 的 27 MHz 建立、保持最小余量为 1.618 ns、0.675 ns，违例端点均为 0。原版分别为 2.017 ns、0.690 ns。整机 LUT 加 ALU 从 543 降到 517。布线网表中的 MUX2_LUT5 从 220 增至 275，MUX2_LUT6 从 24 增至 61，增加的选择器都位于 CPU。宽选择器对局部连接和布局有额外要求，LUT 节省没有转化为 CLS 节省。CPU 之外的 LUT 净增 8，其中 Loader 子树综合结果从 97 增至 103，Loader 源码未变。

## 实现

- [FazyDatapath.scala](src/fazy/scala/FazyDatapath.scala) 在位 3 至 10 共用立即数门控。普通 EX 从 B 读取立即数，重定向从 A 读取位移。BEQ/BNE 的 XOR 比较仍能读取 rs2。位 13 至 31 的 U 型立即数在 DSP 入口与逻辑运算结果共用选择路径，地址链保持原有 13 位。
- [ExMulShift.scala](src/fazy/scala/ExMulShift.scala) 将 10 位重试位移的四选逻辑改用专用选择器。Decode 预装，EX 保留至 MEM 重试，乘移反馈时各位复制乘积符号。原有 DSP 共暂存 15 位指令字段，未新增存储。
- [SAT 检查](tests/fazy/atto_ex_redirect.py) 为 MUX2_LUT6 提供组合模型并保留其逻辑。另在副本中强制 B 操作数第 7 位为零，SAT 找到反例。
- [布线网表测试](tests/interconnect/atto_onehot_routed_tb.v) 的旧激励只驱动了 APB 译码的一份输出，V7.0.9 网表把该函数复制进 SP 清零 LUT，原测试在第 3 次检查失败。现改为驱动译码输入，保留 SP 清零、存储阵列和读回网络。基线和 V7.0.9 均通过 768 次检查。此测试不含 SDF。

## 构建和验证

在正式 `atto` 工作树按[工具链记录](docs/environment.md)配置环境，用下列命令在空输出目录构建。正式版与实验分支 `build/shared10` 的 RTL 逐字节相同，布线网表和位流仅创建时间不同。工程、板级 RTL、约束、固件和初始化等 15 个输入文件与 V7.0.8 及实验版一致。

```powershell
./script/release_fazy/build.ps1 -Version 7.0.9 -Gowin "$env:GOWIN_IDE/bin/gw_sh.exe" -Java "$env:JAVA_HOME/bin/java.exe" -Launcher "$env:SBT_HOME/bin/sbt-launch.jar"
$d = 'build/v709_socdsp0_soc'
$p = "$env:GOWIN_IDE/simlib/gw1n/prim_sim.v"
python -B script/release_fazy/test_dsp.py --version 7.0.9 --rtl "$d/MuraxJtag.v"
python -B tests/fazy/atto_ex_redirect.py $d
python -B script/release_fazy/benchmark.py $d
iverilog -g2012 -s sp_hold_tb -o build/v709-sp.vvp tests/interconnect/sp_hold_tb.v $p
vvp build/v709-sp.vvp
iverilog -g2012 -DSYNTHESIS -s routed_onehot -o build/v709-gate.vvp "$d/impl/pnr/MuraxV4.vo" "$d/gw_jtag.v" $p tests/interconnect/atto_onehot_routed_tb.v
vvp build/v709-gate.vvp
$tb = (Resolve-Path tests/jtag/murax_jtag_status8_tb.v).Path
$top = 'jtag_user1_word_loader_sync_tb'
Push-Location $d
foreach ($r in 0,1) {
    iverilog -g2012 -DSYNTHESIS -DAREA_DSP_REG -DFAZY_NO_BOUNDS -DJTAG_ACK_DURING_DROP -s $top -P "$top.USER2_SCAN_WIDTH=8" -P "$top.USER2_SYS_SYNC=1" -P "$top.RAM_RESULTS=$r" -o "jtag$r.vvp" MuraxJtag.v $p rtl/jtag_user1_word_loader_ram.v rtl/jtag_user1_word_loader_sync_ip.v $tb
    vvp "jtag$r.vvp"
}
Pop-Location
python -B script/release_fazy/package_atto.py --version 7.0.9
```

实际回归使用 `build/v709_socdsp0_soc`，将上述定向测试按 dual18 和其余 19 项并行运行。20 项全部通过，其中 dual18 完成 113664 次写回检查，额外 EX 周期 36736。Yosys SAT、SP 保持与清零、布线读回、JTAG 两种 RAM_RESULTS 配置均通过。日志及报告保留在本工作树的 `build/`。

`dist/V7.0.9/` 的 22 个工程文件和 2 个发布文件均通过 SHA256 校验。解压 ZIP 后重新运行 `gw_sh.exe build_gowin.tcl`，Fmax 为 28.601 MHz，建立和保持违例端点均为零。重建位流与随包位流仅创建时间不同，重建网表通过 768 次读回检查。V7.0.8 原交付件校验通过。

两项仿真跑分的 results.json 与 V7.0.8 逐字节相同。Fmax 列按各自布线频率换算，未在板上测量。

| 项目 | 周期 | 退休指令 | EX 有效拍 | 每 MHz | 27 MHz | V7.0.8 Fmax | V7.0.9 Fmax |
|---|---:|---:|---:|---:|---:|---:|---:|
| CoreMark | 523099 | 250881 | 266701 | 1.911684 | 51.62 | 55.46 | 54.68 |
| Dhrystone 100 次，DMIPS | 74228 | 36213 | 36214 | 0.766762 | 20.70 | 22.25 | 21.93 |

---

# Atto V7.0.8 默认版 BSRAM 独热读回

2026-12-28，正式 `atto` 基于 V7.0.7（`599d6540`）合入 `exp/atto-v707-onehot` 的 `eb2a3437`，本地标签 `atto-v7.0.8`。数据 RAM 与外设使用独热读回，保留完整的 32 位计时器、原有读写周期和 JTAG 写数据选择器。未上板，未推送。

## 默认版结果

Gowin Education 1.9.11.03，GW1NSR-LV4CQN48PC6/I5，place 2、route 2。CPU 取综合报告 system_cpu 子树，整机取布线报告。表中各构建 CPU 均为 2 BSRAM，整机 8 BSRAM、1 DSP。27 MHz 建立及保持违例均为零。

| 读回与写入方案 | CPU LUT / ALU / FF | 整机 LUT / ALU / FF | CLS | Fmax MHz |
|---|---:|---:|---:|---:|
| V7.0.7 基线 | 296 / 13 / 34 | 504 / 48 / 164 | 453 | 28.467 |
| APB 接受读时清零，按位或 | 301 / 13 / 34 | 513 / 48 / 163 | 456 | 28.128 |
| APB 请求有效时清零，按位或 | 297 / 13 / 34 | 502 / 48 / 163 | 452 | 28.833 |
| **V7.0.8 请求有效时清零，bit 0 合入一个 LUT4，保留写选择器** | **295 / 13 / 34** | **495 / 48 / 163** | **448** | **29.013** |
| 上一行改为两路写数据分别门控再或，生成 RTL 对照 | 294 / 13 / 34 | 556 / 48 / 163 | 447 | 29.862 |

最终方案在 27 MHz 下最小建立、保持余量为 2.017 ns、0.690 ns。工程、约束、板级 RTL、固件和初始化等 15 个输入文件与 V7.0.7 相同。正式构建与实验候选 `build/bit0` 的 RTL 逐字节相同，位流和网表仅生成时间不同。综合层次中 SoC 直属 LUT 由 83 降至 80，Loader 子树 100 降至 97，顶层、CPU 和 Timer 各减 1。CPU 源码未改动，这 9 个 LUT 包含跨层综合映射的变化，不能全部归因于读回选择器。

## 实现与边界

- [SP 封装](src/memory/scala/MuraxDataSp4k.scala) 用两块 1024×16 SP。Gowin 原语仿真中，CE 低或 BLKSEL 不匹配保持 0xA55A。同步 RESET 将输出清零，重读仍是 0xA55A，低字节写后得到 0xA533。
- [SoC](src/fazy/scala/FazySoC.scala) 默认版在 APB 请求有效的时钟沿清零 RAM 输出，包括准备和访问两个阶段。APB 与 RAM 的命令互斥。RAM 读响应时，计数器读标志和 GPIO 采样均为零。外设读响应时，RAM 输出已为零。Loader 接管时 APB 请求被禁止，继续按原规则只在访问另一块 RAM 时清零，允许延迟抓取。保留带边界检查路径的旧行为。
- 省去原有的 apbRead 寄存器。读回高 31 位由 31 个 LUT4 变为 31 个 LUT3，函数为 RAM | (cycles & timer)。最低位增加 GPIO 输入，用一个 0xFEEE LUT4 取代两个 LUT。读回网络由 33 减到 32 LUT。直接将 BSRAM 和计时器接到 MUX2_LUT5 的尝试被 Gowin CK3001 拒绝，两个数据输入至少一个需要 LUT 驱动。
- 写入侧的 CPU 和 JTAG 数据来自独立信号，BSRAM 输出清零无法约束它们。直接相或时，store_regression 回读 0x1234564E，预期 0x12345644。用 loaderHold 分别门控完整 CPU 写字与 Loader 写字再或，566 次 Loader 传输和 300 次译码写测试通过，但增加 61 LUT。保留原有 32 个 MUX2_LUT5、16 个 MUX2_LUT6 和字节写掩码。

## 验证与复现

按[本机工具链记录](docs/environment.md)配置环境，在正式 `atto` 工作树运行以下命令。

```powershell
./script/release_fazy/build.ps1 -Version 7.0.8 -Gowin "$env:GOWIN_IDE/bin/gw_sh.exe"
$d = 'build/v708_socdsp0_soc'
$p = "$env:GOWIN_IDE/simlib/gw1n/prim_sim.v"
python -B script/release_fazy/test_dsp.py --version 7.0.8 --rtl "$d/MuraxJtag.v"
python -B tests/fazy/atto_ex_redirect.py $d
python -B script/release_fazy/benchmark.py $d
iverilog -g2012 -s sp_hold_tb -o build/sp.vvp tests/interconnect/sp_hold_tb.v $p
vvp build/sp.vvp
iverilog -g2012 -DSYNTHESIS -s routed_onehot -o build/gate.vvp "$d/impl/pnr/MuraxV4.vo" "$d/gw_jtag.v" $p tests/interconnect/atto_onehot_routed_tb.v
vvp build/gate.vvp
python -B script/release_fazy/package_atto.py --version 7.0.8
```

- 默认版 20 项定向仿真全部通过，两路实际执行 19+1 项。包括 566 次 Loader 传输、300 次实际译码存储、1202 次 Loader 与存储检查、113664 次 dual18 写回检查和 36736 个额外 EX 拍。
- [互连测试](tests/interconnect/read_response_tb.v) 逐拍核对 425 次响应标记和 341 次总线操作，包含全 1 RAM、非零 GPIO、全零 RAM 交替访问及原数据回读。实验阶段在对照副本中撤去 APB 清零后，在 0xF0000004 的读响应检测到 RAM 残值。
- [布线后局部仿真](tests/interconnect/atto_onehot_routed_tb.v) 通过 768 次检查。注入总线使能、写数据及外设采样值，保留 SP、输出清零和读回网络。依赖此版布线节点名，未做 SDF 回标。
- Yosys SAT 及[两组 JTAG 仿真](docs/experiments/fazy-v5030-mux.md#复现)通过。Verilator 短测 results.json 与基线逐字节相同，CoreMark 523099 拍、退休 250881 条，每 MHz 1.911684，27 MHz 为 51.62，29.013 MHz 为 55.46。Dhrystone 100 次 74228 拍、退休 36213 条，每 MHz 0.766762 DMIPS，两频率折算为 20.70 和 22.25 DMIPS。
- `dist/V7.0.8/` 的 22 个文件以及 `release/` 的位流和 ZIP 均通过 SHA256 校验。解压重建后，位流只有生成时间不同，Fmax 仍为 29.013 MHz，两类时序违例均为零。解压重建的布线网表也通过 768 次局部读回检查。
- 正式版日志位于 `build/`，以 `v708-` 开头，包含 tests、dual18、sp、gate、zip-gate、sat、jtag、bench、compare 和 verify。写入对照方案仅保存在实验工作树。

# Atto V7.0.7 默认版分支判等与比较译码优化

2026-12-28，正式 `atto` 基于 V7.0.6（`fad7e4e8`）合入 `exp/atto-v706-lut2` 的 `795cffea`，本地标签 `atto-v7.0.7`。保留指令时序、15 位 DSP 暂存及原有寄存器堆布局。

## 结果

Gowin Education 1.9.11.03，GW1NSR-LV4CQN48PC6/I5，place 2、route 2，默认版。CPU 取综合报告 `MuraxV4_syn_rsc.xml` 的 system_cpu 子树，整机取布线报告 `MuraxV4.rpt.txt`，时序取 `MuraxV4_tr_content.html`。所有表内构建均为 CPU 2 BSRAM、整机 8 BSRAM、1 个 MULTALU36X18，27 MHz 建立和保持违例均为零。

| 构建 | CPU LUT / FF / ALU | 整机 LUT / FF / ALU | CLS | Fmax MHz |
|---|---:|---:|---:|---:|
| V7.0.6 | 299 / 34 / 13 | 505 / 164 / 48 | 450 | 28.039 |
| pair，逐对判等，生成 RTL 探索 | 295 / 34 / 13 | 507 / 164 / 48 | 465 | 27.308 |
| halfpair，低半字逐对判等，生成 RTL 探索 | 295 / 34 / 13 | 503 / 164 / 48 | 461 | 27.253 |
| sign，按位 14 区分比较，Scala | 301 / 34 / 13 | 510 / 164 / 48 | 454 | 30.985 |
| eq8，按字节判等，Scala | 296 / 34 / 13 | 504 / 164 / 48 | 458 | 29.508 |
| **V7.0.7（eqcmp），按字节判等并按操作码区分比较，Scala** | **296 / 34 / 13** | **504 / 164 / 48** | **453** | **28.467** |

V7.0.7 的 CPU 减少 3 个 LUT（1.00%），整机减少 1 个 LUT（0.20%），代价是整机增加 3 个 CLS。CPU 的 MUX2_LUT5 从 172 增至 176，MUX2_LUT6 保持 8 个。DSP 外围模块均为 64 LUT，其余 CPU 逻辑从 235 降至 232 LUT。最小建立和保持余量分别为 1.835 和 0.408 ns。实际布局利用率取决于专用选择器及其相邻 LUT 的分组，不能直接从 LUT 数推断 CLS 数。若以整机 CLS 优先，V7.0.6 仍更小。

## 实现

- [FazyFetch.scala](src/fazy/scala/FazyFetch.scala) 复用 BEQ/BNE 的 32 位 XOR 输出。四个字节并行判等。每个字节用两个 LUT4 分别判断高、低四位是否非零，再用专用选择器合并成一个差异标志。四个标志全零时，两个 32 位操作数相等。没有缩短比较宽度或改变 EX 提前取指条件。
- [FazyDatapath.scala](src/fazy/scala/FazyDatapath.scala) 在非乘移、非位运算的 DSP 算术通路上，只有比较会使用结果位 32。操作码位 4 在 SLT、SLTI 类指令为 1，在大小分支为 0。这两类的无符号标志分别取 funct3 的位 0 和位 1。乘法、移位和位运算沿用原有符号控制。
- 逐对判等方案多占 11 至 15 CLS，故未选用。只改比较译码或移位列译码没有降低 CPU LUT。表中探索项只用来比较资源，最终选择 eqcmp 进行完整验证。

## 验证与复现

按[工具链记录](docs/environment.md)配置环境，在正式 `atto` 工作树中运行以下命令。正式构建的 RTL 和寄存器堆初始化文件与实验候选 `build/eqcmp` 相同，位流和布线网表仅生成时间不同。

```powershell
./script/release_fazy/build.ps1 -Version 7.0.7 -Gowin "$env:GOWIN_IDE/bin/gw_sh.exe"
$d = 'build/v707_socdsp0_soc'
python -B script/release_fazy/test_dsp.py --version 7.0.7 --rtl "$d/MuraxJtag.v"
python -B tests/fazy/atto_ex_redirect.py $d
python -B script/release_fazy/benchmark.py $d
python -B script/release_fazy/package_atto.py --version 7.0.7
```

- 工程、约束、板级 RTL、固件和 RF 初始化等 15 个输入文件与 V7.0.6 逐字节相同。Yosys SAT 对实际生成的 RTL 验证通过，见 `build/v707-sat.log`。实验阶段分别屏蔽四个字节的差异标志及交换两类比较的无符号标志，五组独立副本均得到预期反例。反例见实验工作树的 `build/eqcmp-checks.log`。
- Icarus 与 Gowin 原语模型的 20 项定向回归全部通过。19 项子集包括 14336 个分支与 ALU 用例、1024 次大小分支比较、4096 个 JALR 偏移和 4096 次 AUIPC。独立 dual18 长测完成 113664 次 RF 写回检查及 36736 个额外 EX 拍。见 `build/v707_tests.log` 和 `build/v707_dual18.log`。
- [JTAG 仿真](docs/experiments/fazy-v5030-mux.md#复现) 两种 RAM_RESULTS 配置通过，见 `build/v707-jtag.log`。未上板，未做 SDF 回标。
- `dist/V7.0.7/` 的 22 项文件和 `release/` 的位流、工程压缩包均通过 SHA256 校验。ZIP 解压后重建得到相同的 28.467 MHz，建立和保持违例均为零，位流仅生成时间不同。见 `build/v707-verify.log`。

Verilator 短测的 results.json 与 V7.0.6 逐字节相同。下表的总分按 27 MHz 和本次布线 Fmax 折算。

| 短测 | 周期 | 退休指令 | EX 有效拍 | 每 MHz | 27 MHz 折算 | 28.467 MHz 折算 |
|---|---:|---:|---:|---:|---:|---:|
| CoreMark | 523099 | 250881 | 266701 | 1.911684 | 51.62 | 54.42 |
| Dhrystone 100 次，DMIPS | 74228 | 36213 | 36214 | 0.766762 | 20.70 | 21.83 |

# Atto V7.0.6 默认版 CPU LUT 优化

2026-12-28，正式分支 `atto` 从 V7.0.5（`01263a67`）合入 `exp/atto-v705-cpu-lut` 的 `80576326`，采用下表的 inline 实现。本地标签 `atto-v7.0.6`。正式构建的 RTL 和 RF 初始化文件与实验版一致，布线网表及位流仅创建时间不同。默认版功能、板级 RTL 和约束不变。

## 测量

使用 Gowin Education 1.9.11.03，GW1NSR-LV4CQN48PC6/I5，place 2、route 2。CPU 取 `MuraxV4_syn_rsc.xml` 中 system_cpu 子树，整机取 `MuraxV4.rpt.txt`，时序取 `MuraxV4_tr_content.html`。所有表内候选均使用 2 个 CPU BSRAM、8 个整机 BSRAM 及 1 个 MULTALU36X18。

| 构建 | CPU LUT / FF / ALU | 整机 LUT / FF / ALU | CLS | Fmax MHz | 27 MHz |
|---|---:|---:|---:|---:|---|
| V7.0.5 | 324 / 34 / 13 | 533 / 164 / 48 | 452 | 27.136 | 通过 |
| logic，合并偏移选择及高半字反馈 | 302 / 34 / 13 | 512 / 164 / 48 | 452 | 26.859 | 建立违例 |
| pick，简化写回窗口选择 | 302 / 34 / 13 | 508 / 164 / 48 | 456 | 30.005 | 通过 |
| early，复用提前跳转译码 | 302 / 34 / 13 | 508 / 164 / 48 | 450 | 28.516 | 通过 |
| **inline，最终实现** | **299 / 34 / 13** | **505 / 164 / 48** | **450** | **28.039** | **通过** |

最终 CPU 减少 25 LUT（7.72%），整机减少 28 LUT（5.25%）。其中 DSP 外围模块从 87 降至 64 LUT，其余 CPU 逻辑从 237 降至 235 LUT。布线网表的 CPU MUX2_LUT5 从 156 增至 172，MUX2_LUT6 仍为 8。专用选择器也占用布局资源，整机净省 2 CLS。最紧建立路径从 DSP 的 DOUT[53] 到寄存器堆下降沿写端口 DI[24]。27 MHz 最小建立及保持余量为 0.686 ns 和 0.408 ns，均无违例。单次布局的 Fmax 不保证换布局后复现。

## 实现依据

- [ExMulShift](src/fazy/scala/ExMulShift.scala) 为 10 位跳转偏移共用两个控制信号。每位一个 LUT4 在 Decode 取预装数据，在分支和跳转 EX 取上拍偏移，在乘移反馈时输出符号扩展的 0 或 1。保留 C[49:48] 互补保护和位 35 偏置。
- 加减和大小比较时，位运算 LUT 已能透传 rs1。将它的高 16 位接到专用选择器，可和 DSP 反馈选择共用原数据通路。直接把高半字接到 MUX2_LUT6 的早期尝试因 I0 必须由 MUX2_LUT5 驱动而触发 CK2068，已放弃。
- [FazyDatapath](src/fazy/scala/FazyDatapath.scala) 在 Decode 清除原有 dual18High，避免前条移位影响首拍反馈。SLT 和窄加载均不选择上窗口，写回选择可直接使用窗口位或有效加载的符号。最早的 logic 实现建立余量为 −0.097 ns，简化选择后通过。
- BEQ/BNE 复用已有 EX_TARGET 并排除跳转。大小分支保留 rs1 透传，避免高半字错误参与比较。位操作和 SLT 的 funct3 与两种移位编码互斥，只需另行排除乘法。内联这两个译码条件后，Gowin 能进一步合并逻辑。
- 仅将 Scala 重新生成并通过验证的 inline 作为最终结果。探索时一次对生成网表的文本替换误删了其他模块的同名实例，CPU FF 异常降到 25，已排除这组数据。最终构建的工程、约束、板级 RTL、固件及 RF 初始化共 15 个输入与正式版逐文件相同。

## 验证与复现

按[环境记录](docs/environment.md)配置工具，在 V7.0.6 工作树根目录执行。正式默认构建和交付目录分别为 `build/v706_socdsp0_soc` 和 `dist/V7.0.6/`。

```powershell
./script/release_fazy/build.ps1 -Version 7.0.6 -Gowin "$env:GOWIN_IDE/bin/gw_sh.exe"
$d = 'build/v706_socdsp0_soc'
python -B script/release_fazy/test_dsp.py --version 7.0.6 --rtl "$d/MuraxJtag.v"
python -B tests/fazy/atto_ex_redirect.py $d
python -B script/release_fazy/benchmark.py $d
python -B script/release_fazy/package_atto.py --version 7.0.6
```

- Icarus 配合 Gowin 原语模型跑完 20 项定向仿真，全部通过。19 项子集含 4096 个 JALR 偏移、1024 次大小分支比较和 4096 次 AUIPC。独立 dual18 长测完成 113664 次寄存器写回检查和 36736 个额外 EX 拍。日志为 `build/v706_tests.log`、`build/v706_dual18.log`。
- [Yosys SAT](tests/fazy/atto_ex_redirect.py) 增加 17 位乘移反馈符号扩展及 XOR、OR、AND 的 DSP 输入检查。原版和最终版均通过。实验时分别破坏符号复制、位操作选择、大小分支透传和高位操作数，四次均得到预期反例。
- [JTAG 仿真](docs/experiments/fazy-v5030-mux.md#复现)两种 RAM_RESULTS 配置通过。Verilator 结果文件与 V7.0.5 逐字节相同。下表为短测和频率折算，未做 SDF 回标或上板。
- 交付工程 22 个文件和 release 下 2 个文件均通过 SHA256 校验。解压 ZIP 后执行 `gw_sh.exe build_gowin.tcl`，重建的位流仅创建时间不同，Fmax 仍为 28.039 MHz，建立和保持违例均为零。

| 短测 | 周期 | 退休指令 | EX 有效拍 | 每 MHz | 27 MHz 折算 | 28.039 MHz 折算 |
|---|---:|---:|---:|---:|---:|---:|
| CoreMark | 523099 | 250881 | 266701 | 1.911684 | 51.62 | 53.60 |
| Dhrystone 100 次，DMIPS | 74228 | 36213 | 36214 | 0.766762 | 20.70 | 21.50 |

# Atto V7.0.5 默认版单 DSP 暂存 15 位指令

2026-12-28，正式分支 `atto` 从 V7.0.4（`d75f56bf`）合入 `6b0da19a` 的公共改动，选用实验工作树 `build/src15` 的 15 位实现及对应 SAT 检查，保留完整的 MEM 指令追踪。本地标签 `atto-v7.0.5`。下方的 12 位方案保留为实验记录。

## 资源与时序

Gowin Education 1.9.11.03，GW1NSR-LV4CQN48PC6/I5，place 2、route 2。CPU 取综合报告 system_cpu 子树，整机取布线报告。两版的 CPU 均用 2 BSRAM，整机均用 8 BSRAM 和 1 个 MULTALU36X18。

| 版本 | 指令 FF | CPU LUT / FF / ALU | 整机 LUT / FF / ALU | CLS | Fmax MHz |
|---|---:|---:|---:|---:|---:|
| V7.0.4 | 29 | 298 / 49 / 13 | 506 / 179 / 48 | 443 | 29.823 |
| V7.0.5 | 14 | 324 / 34 / 13 | 533 / 164 / 48 | 452 | 27.136 |

布线网表中 CPU 共 34 FF，包含 14 位指令、11 位取指 PC、2 位跨界 PC 和 7 位控制。节省 15 FF（30.61%），代价是增加 26 个 CPU LUT、27 个整机 LUT 和 9 个 CLS。27 MHz 建立和保持违例均为零，最小余量分别为 0.093 ns 和 0.704 ns。最紧建立路径是 dual18High 上升沿到寄存器堆 DI[31] 下降沿，半周期预算 18.518 ns，数据延迟 18.401 ns。重新布局后须复查时序。

## 暂存和覆盖时机

- Decode 发射沿将指令 [19:17] 放入 DSP 的 [52:50]，将 [16:15]、[31]、[29:26] 和 [24:20] 依次放入 [47:36]。保持原有同步 RF 读地址和 CE，不占用 RF 空闲地址。C[49] 与 C[48] 互补，即使加上任意有符号 49 位乘积，也不会改变 [53:50]。
- EX 首拍读取暂存字段。Decode 时置位的 [53] 复用 SLT 清零逻辑，阻止旧结果进入首拍反馈。乘移随后覆盖暂存字段，大幅右移第二拍复用 dual18Second 选择结果窗口。
- 13 位 PC 的跳转重试只需保留暂存字段中的 10 位。EX 将 DOUT[45:36] 反馈到 C 的相同位置，位 35 的偏置隔离来自低位的进借位。链接地址和比较位可同时写入 DSP。MEM 若再次遇到取指阻塞，目标由取指 PC 保持。
- MEM 的完整跟踪指令高位来自原始指令，默认顶层未引出该追踪，综合会移除无用的副本。与实验 imm15 相比，生成的 RTL 只改变了这一行，布线网表和位流仅创建时间不同，RF 初始化文件完全相同。

## 验证与交付

按 [默认版命令](README.md#构建与测试) 构建到 `build/v705_socdsp0_soc`。以下短测使用 Verilator，周期、退休指令、EX 有效拍和每 MHz 分数与 V7.0.4 完全相同。

| 项目 | 周期 | 退休指令 | EX 有效拍 | 每 MHz | 27 MHz 折算 | Fmax 折算 |
|---|---:|---:|---:|---:|---:|---:|
| CoreMark | 523099 | 250881 | 266701 | 1.911684 | 51.62 | 51.88 |
| Dhrystone 100 次，DMIPS | 74228 | 36213 | 36214 | 0.766762 | 20.70 | 20.81 |

- Icarus 与 Gowin 原语模型的定向仿真通过 20/20 项。19 项子集含 4096 个 JALR 偏移、1024 次大小分支比较和 4096 次 AUIPC。独立 dual18 长测完成 113664 次 RF 写回和 36736 个额外 EX 拍。日志为 `build/v705_tests.log` 和 `build/v705_dual18.log`。在 JALR 用例中额外比较 MEM 完整指令的 4096 次检查也通过。
- Yosys SAT 检查预装、偏移反馈、保护位、算术、比较、PC 和访存地址。对生成 RTL 的独立副本分别破坏偏移反馈、预装位序、位 35 偏置、预装清零标记、位 49 保护及高三位映射，六项均得到反例。
- [JTAG 仿真](docs/experiments/fazy-v5030-mux.md#复现)在 RAM_RESULTS 为 0 和 1 时均通过。验证了 USER2 状态、USER1 地址边界及 HOLD 后读回。
- 交付目录 `dist/V7.0.5/`。工程 22 个文件和 release 下两项资产均通过 SHA256 校验。将 ZIP 解压到 `build/v705-zipcheck` 后执行 `gw_sh.exe build_gowin.tcl`，Fmax 仍为 27.136 MHz，无建立和保持违例，位流仅创建时间不同。未做 SDF 回标或实板验证。

# 基于 V7.0.4 的 DSP 暂存实验记录

2026-12-28，实验分支 `exp/atto-v704-dsp-imm12`，基线 `atto-v7.0.4`（`d75f56bf79eede2cacd4dd098583cce2258087c3`）。实验分支提交的是 12 位方案，正式 V7.0.5 选择了下表的 15 位方案。原实验目标是在 Decode 发射沿一次保存 12 位，避免新增控制 FF、DSP 或借用 RF 地址，并保证 EX 运算和 MEM 重试都能拿到需要的数据。

## 实测结果

Gowin Education 1.9.11.03，GW1NSR-LV4CQN48PC6/I5，place 2、route 2，时钟约束和默认配置不变。CPU 数字取综合报告 `MuraxV4_syn_rsc.xml` 的 system_cpu 子树，指令 FF 逐一核对布线网表的 FazyPipeline_saved，整机和时序取 PNR 报告。四行均为 CPU 2 BSRAM、整机 8 BSRAM、1 个 MULTALU36X18，27 MHz 均无建立和保持违例。

| 方案 | 指令 FF | CPU LUT / FF / ALU | 整机 LUT / FF / ALU | CLS | Fmax MHz |
|---|---:|---:|---:|---:|---:|
| V7.0.4 | 29 | 298 / 49 / 13 | 506 / 179 / 48 | 443 | 29.823 |
| 12 位，连续存放，保留的实现 | 17 | 318 / 37 / 13 | 524 / 167 / 48 | 447 | 27.232 |
| 12 位，分散存放，布线对照 | 17 | 322 / 37 / 13 | 531 / 167 / 48 | 451 | 28.749 |
| 15 位，分散存放 | 14 | 324 / 34 / 13 | 533 / 164 / 48 | 452 | 27.136 |

连续存放节省 12 个 CPU FF（24.49%），整机 FF 减少 6.70%。其余 20 个 CPU FF 由 11 位取指 PC、2 位跨界 PC 和 7 位控制构成。代价为 CPU 多 20 LUT，整机多 18 LUT 和 4 CLS。27 MHz 最小建立和保持余量为 0.158 和 0.587 ns，建立最紧路径从 dual18Second 到寄存器堆下降沿写端口。按 FF 目标保留连续 12 位实现，若以整机 CLS 和频率选版则 V7.0.4 更好。单次布线结果不能保证换种子后仍有相同余量。

## 数据生命周期

- Decode 发射沿，上一条已在下降沿完成 RF 写回。将指令 [19:15]、[29:28]、[24:20] 一起送到 C[47:36]。此时关闭乘移、存储数据及减法因子，A 只能为 0 或 1。C[35:33] 取 100，使低 33 位加数和有符号 B 的和或差都不会向位 36 借位或进位。位 48 保持为零。
- 首拍 EX 读取 DOUT[47:36]。借用既有 SLT 标记 DOUT[53] 使逻辑及乘移反馈归零，标记本身受 C[52:49] 的 1000 保护。首拍结束后，乘移恢复正常反馈窗口。超过 16 位的右移第二拍使用已有 dual18Second 判断上窗口，避免重读被部分积覆盖的移位量。
- 默认 13 位 PC 在 MEM 无须 [19:15]。分支和跳转仅让 [29:28]、[24:20] 从 DOUT[42:36] 回送 C，比较位 32 和低 32 位链接值独立保留。EX 访存被阻塞或 MEM 等待时，原 CE 保持数据。若 EX 提前取指失败，MEM 使用保留的偏移重算目标。再次被拒时取指 PC 接管目标。
- MEM 的完整指令追踪保留原有高位。默认顶层不引出该追踪，综合后没有对应的额外 FF。若引出完整追踪、扩宽 PC 或允许 EX 与 MEM 重叠，需要重新评估。
- 对照方案把 3 位搬到 [52:50]，令 C[49] 与 C[48] 互补，保护高位不受有符号 49 位乘积影响。15 位版进一步把 [31]、[27:26] 纳入暂存，建立和保持余量为 0.093 和 0.704 ns。两组对照保存在本工作树 build/direct12 和 build/imm15，源文件快照在 build/direct12src 和 build/src15，仅作研究参考。

## 验证

以下命令对应实验提交 `6b0da19a`。按 [工具链记录](docs/environment.md) 配置环境，在该提交的干净实验工作树运行。版本号只用于复用默认入口。

```powershell
./script/release_fazy/build.ps1 -Version 7.0.4 -Gowin "$env:GOWIN_IDE/bin/gw_sh.exe"
$d = 'build/v704_socdsp0_soc'
python -B script/release_fazy/test_dsp.py --version 7.0.4 --rtl "$d/MuraxJtag.v"
python -B tests/fazy/atto_ex_redirect.py $d
python -B script/release_fazy/benchmark.py $d
```

- 实验首次构建为 build/v704_socdsp0_soc，最终重建为 build/final12。两者生成的 RTL 只有 memory_INSTRUCTION 的追踪高位一行不同。逐行对比布线网表和位流，差异均只有 Created Time 注释。
- Yosys SAT 从真实 DSP 输入引脚检查暂存位序、保护位和重试偏移，保留原有算术、比较、访存地址和 PC 检查。分别禁用偏移反馈、错接位序、去掉位 35 偏置和去掉预装清零标记，四组均产生反例。SAT 对组合逻辑做检查，时序交接由仿真覆盖。
- 连续 12 位方案共通过 20 项定向仿真。Icarus 配合 Gowin 原语模型运行 18 项子集和 dual18 长测，覆盖 113664 次 RF 写回和 36736 个额外 EX 拍。另在 final12 上运行新增 JALR 测试。日志为 build/imm12_tests.log、build/imm12_dual18.log 和 build/final12/immtest.log。15 位对照也通过以上 20 项，日志为 build/imm15_tests.log、build/imm15_dual18.log 和 build/imm15/immtest.log。
- [JTAG 测试方法](docs/experiments/fazy-v5030-mux.md#复现)覆盖 RAM_RESULTS 为 0 和 1。直接注入 EX 的旧测试须显式驱动空闲 Decode，避免未连接信号污染原语仿真。新增 atto_imm_tb 遍历全部 4096 个 JALR 偏移，交替执行被拒的无链接跳转和同寄存器读写的链接跳转，同时切换 Decode 数据，再拒绝一次 MEM 取指，检查最终 PC 和 RF 写回。
- Verilator 短测中连续 12 位及 15 位方案的 results.json 与基线一致。未做 SDF 回标、上板或正式合入。

| 短测 | 周期 | 退休指令 | EX 有效拍 | 每 MHz | 27 MHz 折算 | 12 位版 Fmax 折算 |
|---|---:|---:|---:|---:|---:|---:|
| CoreMark | 523099 | 250881 | 266701 | 1.911684 | 51.62 | 52.06 |
| Dhrystone 100 次，DMIPS | 74228 | 36213 | 36214 | 0.766762 | 20.70 | 20.88 |

# Atto V7.0.4 默认版单 DSP 加减法

2026-12-28，正式分支 `atto` 从 V7.0.3（`49b22040`）合入 `exp/atto-v703-dsp-add` 的 `15c189c0`。本地标签 `atto-v7.0.4`。保留单 DSP 和原有寄存器数量，将 CPU 进位链缩至 13 位。下表中 first、half、logic 和 tag 为实验过程记录，正式版采用 halftag 的实现。

## 数据路径

- `ExMulShift.scala` 的 MULTALU36X18 仍采用模式 0 和 OUT_REG=1。算术时 C 接原左操作数，B 接右操作数，A 取 +1 或 −1。ADD、ADDI、AUIPC、链接地址等计算 C+B，SUB 计算 C−B。逻辑与乘移仍用原来的 B 输入通道和 C 反馈窗口，两个乘法拍之间不借用寄存器堆。
- `FazyDatapath.scala` 将现有移位因子的行列译码同时置位以构造 −1。SLT、SLTU 及大小分支对左右操作数按比较类型扩展，再取差值的位 32。把比较写回标记放入 C[53]，C[52:49] 固定为 1000。乘积绝对值小于 2^48，低 49 位加数小于 2^49，加入 2^52 后不会借用或进位到位 53。DOUT[53] 与比较结果共用 CE 和复位，MEM 使用原来的窄加载填充逻辑输出 0 或 1。
- 组合进位链只算低 13 位。PC 直接取和的 [12:2]。对 I/S 型地址，正偏移且产生进位时高位加一，负偏移且没有进位时高位减一，其他情况高位保持。高位通过前缀与或和逐位异或产生，保留全部 32 位总线地址及原有 EX 请求时机。加载的字节位置随 DSP 结果保存。
- `FazyFetch.scala` 保持 BEQ/BNE 和无链接 JAL/JALR 的 EX 提前取指。BLT/BGE/BLTU/BGEU 在 EX 发起减法，MEM 用差值判定是否执行原重定向。没有增加流水级或额外的访存等待拍。

## 默认版测量

Gowin Education 1.9.11.03，GW1NSR-LV4CQN48PC6/I5，place 2、route 2。CPU 取 `MuraxV4_syn_rsc.xml` 的 system_cpu 子树，整机取 PNR `MuraxV4.rpt.txt`。所有行均为 CPU 2 BSRAM、整机 8 BSRAM，整个设计使用 1 个 MULTALU36X18。

| 方案 | CPU LUT / FF / ALU | 整机 LUT / FF / ALU | CLS | Fmax MHz | 27 MHz |
|---|---:|---:|---:|---:|---|
| V7.0.3 | 278 / 49 / 32 | 471 / 179 / 67 | 436 | 28.896 | 通过 |
| first，组合选择比较结果 | 312 / 49 / 13 | 524 / 179 / 48 | 445 | 22.953 | 失败 |
| half，低半字用专用选择器，单独寄存比较标记 | 298 / 50 / 13 | 506 / 180 / 48 | 444 | 27.466 | 通过 |
| logic，上半字复用逻辑输出 | 286 / 50 / 13 | 498 / 180 / 48 | 457 | 26.436 | 失败 |
| tag，上半字复用逻辑输出并用 DSP 保存比较标记 | 286 / 49 / 13 | 498 / 179 / 48 | 461 | 26.346 | 失败 |
| V7.0.4，低半字用专用选择器并用 DSP 保存比较标记 | 298 / 49 / 13 | 506 / 179 / 48 | 443 | 29.823 | 通过 |

首版在 ex_writeback_tb 切入 SLT 时出现上升沿前写回变化。单独登记比较标记解决此问题，最终改为随 DSP 输出同步保存。把专用 MUX2_LUT5 或 MUX2_LUT6 同样用于直接接收高半字的两个试验分别触发 CK3001、CK2068，原因是高半字的输入驱动类型不满足原语限制。最终版由综合器映射这部分选择逻辑。

最终版减少 19 个 ALU，CPU 多用 20 个 LUT，整机多用 35 个 LUT 和 7 个 CLS。按 CPU 综合层次拆分，execute_FazyMul_unit 使用的 LUT 从 42 增至 61，其余 CPU 逻辑从 236 增至 237。新增的输入选择与地址高位修正抵消了进位链的面积收益。本次合入优先减少 ALU 占用，保留这一面积取舍。实测 27 MHz 最小建立和保持余量为 1.753 ns 和 0.439 ns，违例均为零。单次布线结果不能说明所有布局的频率趋势。

| Verilator 短测 | 周期 | 退休指令 | EX 有效拍 | 每 MHz | 27 MHz 折算 | Fmax 折算 |
|---|---:|---:|---:|---:|---:|---:|
| CoreMark | 523099 | 250881 | 266701 | 1.911684 | 51.62 | 57.01 |
| Dhrystone 100 次，DMIPS | 74228 | 36213 | 36214 | 0.766762 | 20.70 | 22.87 |

两项短测的周期、退休指令和 EX 有效拍与 V7.0.3 相同。未上板，未做 SDF 回标。

## 验证与复现

按 [工具链记录](docs/environment.md) 配置环境，在干净的 V7.0.4 工作树运行。版本号只选择目录。

```powershell
./script/release_fazy/build.ps1 -Version 7.0.4
$d = 'build/v704_socdsp0_soc'
python -B script/release_fazy/test_dsp.py --version 7.0.4 --rtl "$d/MuraxJtag.v"
python -B tests/fazy/atto_ex_redirect.py $d
python -B script/release_fazy/benchmark.py $d
python -B script/release_fazy/package_atto.py --version 7.0.4
```

- Yosys SAT 从生成的 DSP A/B/C 引脚检查加减因子及低 33 位结果，验证 SLT 标记、大小分支选择、链接地址、PC 反推、EX 跳转重试和所有合法 I/S 型访存的完整地址。将任意有符号 49 位乘积加入 C，检查比较标记。单独在实验 RTL 副本中反转地址位 31、清除保护偏置、禁止减法，各自得到预期反例。SAT 检查的是组合逻辑，跨拍行为由仿真覆盖。
- [JTAG 仿真命令](docs/experiments/fazy-v5030-mux.md#复现)在上述默认目录运行 RAM_RESULTS=0 和 1。USER2 状态、USER1 地址边界和 HOLD 后结果读回均通过。
- Icarus 与 Gowin 原语模型的 19 项定向回归全部通过。18 项子集覆盖 1024 组大小分支、4096 次 AUIPC 和 2048 次后继取指被拒。独立 dual18 长测通过 113664 次寄存器写回检查，记录到 36736 个额外 EX 拍。日志为 `build/v704-tests.log` 和 `build/v704-dual18.log`。
- 正式工作树从 Scala 重建，生成的 MuraxJtag.v 与实验分支最终重建结果逐字节一致。布线网表与位流仅有生成时间注释不同。寄存器堆初始化文件与 V7.0.3 一致。
- 交付目录 `dist/V7.0.4/` 中的默认工程 22 项、`release/` 下的位流和压缩包均通过 SHA256 校验。解压 `AttoV7.0.4.zip` 后重新校验 22 项，在解压目录运行 `gw_sh.exe build_gowin.tcl`，生成的 `impl/pnr/AttoV7.fs` 与随包位流仅生成时间注释不同，布线 Fmax 同为 29.823 MHz。

# Atto V7.0.3 默认版 PC 反推

2026-12-28，基于 V7.0.2 `05ccc65c`。从 `exp/atto-v702-asic-pc` 的 `35d0028f` 选取 PC 反推和相关测试。正式生成的 MuraxJtag.v 与实验目录 `build/split` 下的 PC 单项版本逐字节相同。乘移 DSP 与寄存器堆保持原设计，RF 初始化文件和 V7.0.2 相同。

## 设计取舍

- 顺序取指寄存器保留 11 位字地址。执行 PC 只另存 PC[12:11]，由顺序地址的 PC[10:2] 按模 512 减一恢复低 9 位。跨 2 KiB 边界时仍使用发射前保存的高两位。布线网表中执行 PC 的 11 个 FF 减为 2 个，保存指令仍用 29 个 FF。
- 顺序取指与执行共用 B 端低 9 位选择器，+4 进入 A 端。原 32 位 ALU 继续承担取指与算术运算。EX 提前跳转被拒时保留顺序基址，保证 MEM 重试使用原指令的 PC。
- 同时暂存立即数的实验可再省 5 个 FF，但整机需 437 CLS，最小建立余量仅 0.078 ns。本次选择 PC 单项方案，保留 436 CLS。

## 资源与短测

Gowin Education 1.9.11.03，GW1NSR-LV4CQN48PC6/I5，布局及布线选项均为 2。CPU 取综合报告 `MuraxV4_syn_rsc.xml` 的 system_cpu 子树，整机取 `MuraxV4.rpt.txt`，时序取 `MuraxV4_tr_content.html`。两版 CPU 均为 2 BSRAM，整机 8 BSRAM，乘移共用 1 个 DSP。

| 默认版 | CPU LUT / FF / ALU | 整机 LUT / FF / ALU | CLS | Fmax MHz | 27 MHz 最小 Setup / Hold ns |
|---|---:|---:|---:|---:|---:|
| V7.0.2 | 264 / 58 / 32 | 452 / 188 / 67 | 436 | 29.210 | 1.496 / 0.704 |
| V7.0.3 | 278 / 49 / 32 | 471 / 179 / 67 | 436 | 28.896 | 1.675 / 0.558 |

| Verilator 短测 | 周期 | 退休指令 | EX 有效拍 | 每 MHz | 27 MHz 折算 | Fmax 折算 |
|---|---:|---:|---:|---:|---:|---:|
| CoreMark | 523099 | 250881 | 266701 | 1.911684 | 51.62 | 55.24 |
| Dhrystone 100 次，DMIPS | 74228 | 36213 | 36214 | 0.766762 | 20.70 | 22.16 |

两项周期与 V7.0.2 相同。未上板，未做 SDF 回标。

## 验证与交付

使用 [README 的默认命令](README.md#构建与测试)，构建目录为 `build/v703_socdsp0_soc`。

- Icarus 与 Gowin 原语模型的 18 项定向测试全部通过。17 项与 dual18 长测分开运行，后者完成 112640 次写回检查和 36736 个额外 EX 拍。
- PC 扫描遍历全部 2048 个字地址，两轮检查 4096 次 AUIPC，第二轮逐次拒绝后继取指。另验证 EX 跳转被拒、MEM 重试、回绕与 JALR 别名。
- Yosys SAT 验证低 9 位反推、顺序取指、EX 跳转选择、链接和重试的组合逻辑。跨拍行为用仿真验证。
- 按 [JTAG 复现命令](docs/experiments/fazy-v5030-mux.md#复现) 在上述目录运行 RAM_RESULTS=0 和 1，USER2 状态、USER1 地址边界和 HOLD 后结果回读均通过。
- `dist/V7.0.3/` 默认工程 22 项与 `release/` 下 2 项 SHA256 校验通过。解压 `AttoV7.0.3.zip` 后在解压目录执行 `gw_sh.exe build_gowin.tcl`。重建结果 `impl/pnr/AttoV7.fs` 与随包 `AttoV7.0.3.fs` 仅生成时间注释不同，27 MHz 建立及保持违例均为零。

# Atto 默认版 EX 提前跳转

2026-12-27（本地）。在 `D:/CodexWork/Vex/experiments/atto-ex-redirect` 创建长期分支 `exp/atto-ex-redirect`，基于 `D:/2026work/Vex/atto_worktree` 的 `atto` 提交 `98a6b733b13b2db9243c58b97f9d1807095bc197`。下方保留上轮面积实验的原始记录。

## 目标与实现

验证能否在不增加进位链的情况下，每次命中的 BEQ、BNE、JAL x0、JALR x0 少用一拍。BEQ/BNE 的 XOR 从 PC 选择之前取两个寄存器操作数，原 32 位加法器同时计算目标。无链接跳转复用写使能判定，JALR 仍从第二读口取基址，保留低位进位，最后按 13 位 PC 对齐截断。

EX 有效时仍阻止 Decode 和寄存器文件前进。只有跳转成立并且 EX 前进才允许提前替换同步指令 RAM 的输出。取指成功则抑制原 MEM 重定向，下一拍 MEM 退休的同时 Decode 接收目标指令。拒绝请求时仍在 MEM 重定向。需要写链接的跳转和大小比较留在 MEM 计算目标。不改变普通指令的串行间隔。

## 实测

Gowin Education 1.9.11.03，GW1NSR-LV4CQN48PC6/I5，布局和布线选项均为 2。对照用上轮 `build/runs/r2` 默认版。CPU 取综合报告 `MuraxV4_syn_rsc.xml` 的 `system_cpu` 子树，整机取布线报告 `MuraxV4.rpt.txt`，时序取 `MuraxV4_tr_content.html`。

| 默认版 | CPU LUT / FF / ALU | 整机 LUT / FF / ALU | CLS | Fmax MHz | 27 MHz 最小 Setup / Hold ns |
|---|---:|---:|---:|---:|---:|
| 基线 | 249 / 58 / 32 | 440 / 188 / 67 | 433 | 28.982 | 1.267 / 0.703 |
| 首版，单独判断 rd | 267 / 58 / 32 | 460 / 188 / 67 | 445 | 29.507 | 1.574 / 0.558 |
| 最终版，复用写使能 | 264 / 58 / 32 | 452 / 188 / 67 | 436 | 29.210 | 1.496 / 0.704 |

CPU 增加 15 LUT，整机增加 12 LUT、3 CLS。CPU 保持 2 BSRAM、1 DSP，整机保持 8 BSRAM、1 DSP。最终版系统时钟建立和保持违例均为零。试筛控制表达式后重新由 Scala 生成最终 RTL，未使用手改 Verilog 交付。单次布线的 Fmax 差值不能代表多种子平均提升。

| Verilator 短测 | 基线周期 | 最终周期 | 退休指令 | 每 MHz | 27 MHz 折算 | Fmax 折算 | 同频提升 |
|---|---:|---:|---:|---:|---:|---:|---:|
| CoreMark | 549195 | 523099 | 250881 | 1.911684 | 51.62 | 55.84 | 4.99% |
| Dhrystone 100 次（DMIPS） | 77528 | 74228 | 36213 | 0.766762 | 20.70 | 22.40 | 4.45% |

退休数和 EX 有效周期分别保持不变，Dhrystone 恰好减少 3300 拍。CoreMark 未做正式长测。未上板，未做 SDF 回标。

## 验证与复现

```powershell
$env:OSS_CAD_SUITE = "$env:LOCALAPPDATA/oss-cad-suite"
$env:GOWIN_IDE = 'C:/Gowin/Gowin_V1.9.11.03_Education_x64/IDE'
$env:PATH = "$env:OSS_CAD_SUITE/bin;$env:OSS_CAD_SUITE/lib;$env:PATH"
./script/release_fazy/build.ps1 -Version 7.0.0
$d = 'build/v700_socdsp0_soc'
python -B script/release_fazy/test_dsp.py --version 7.0.0 --rtl "$d/MuraxJtag.v"
python -B tests/fazy/atto_ex_redirect.py $d
python -B script/release_fazy/benchmark.py $d
```

以上用于干净工作树，版本号仅选择目录。本次首版占用 `build/v700_socdsp0_soc`。最终版在 `build/final` 复用相同的板级输入、固件、工程和约束，执行以下命令后按上面三条 Python 命令验证。JTAG 按[现有命令](docs/experiments/fazy-v5030-mux.md#复现)仅在最终目录运行 RAM_RESULTS=0、1。

```powershell
$d = 'build/final'
./script/release_v4844/generate.ps1 -Java "$env:JAVA_HOME/bin/java.exe" -Launcher "$env:SBT_HOME/bin/sbt-launch.jar" -OutputDirectory $d
Push-Location $d
& "$env:GOWIN_IDE/bin/gw_sh.exe" build_gowin.tcl
Pop-Location
```

Yosys 0.71+50 在有效 EX、取指器运行、Decode 暂停、13 位对齐 PC 和实际 RF 端口约定下验证分支条件、目标地址、链接和任意取指 ready 下的重试决定。仅证明组合逻辑。临时取消取指握手判定后得到 ready 为零的反例。将目标地址位 2 固定为零或反转跳转条件也分别得到反例。两组 JTAG 通过。Icarus 定向回归 17/17 通过，覆盖提前跳转、拒绝后重试和 112640 次乘移写回检查。

## 归档

本地分支 `exp/atto-ex-redirect`。本次输出保留于 `build/final/`，包括日志、综合与布线报告和位流。位流 `impl/pnr/MuraxV4.fs` 的 SHA-256 为 `4b950badafb92485bfdce3355236e4527225610a189194fd7156d15c235ba019`。未改正式交付目录或标签。

---

# Atto V7.0.0 默认版 CPU 面积实验

2026-12-27 19:39（本地）。从 D:/2026work/Vex/atto_worktree 的 atto 分支提交 `634a8b1b4e34f495b5909a323393a3d89d5ab77c` 创建实验分支 `exp/atto-v700-area`。目标是优先减少 CPU 的 LUT 和 FF，保持指令拍数、32 位计时器和 27 MHz 时序，同时减少整机占用。

## 测量

Gowin Education 1.9.11.03，GW1NSR-LV4CQN48PC6/I5，布局和布线选项均为 2。CPU 统计综合报告 `MuraxV4_syn_rsc.xml` 的 `system_cpu` 子树，整机统计布线报告 `MuraxV4.rpt.txt`。时序取 `MuraxV4_tr_content.html`。

| 目录和改动 | CPU LUT / FF / ALU | 整机 LUT / FF / ALU | CLS | Fmax MHz | Setup / Hold ns |
|---|---:|---:|---:|---:|---:|
| ref 基线复建 | 254 / 59 / 32 | 450 / 189 / 67 | 433 | 28.084 | 0.715 / 0.558 |
| runs/r1-cpu 操作数和译码初版 | 253 / 59 / 32 | 450 / 189 / 67 | 436 | 30.096 | 3.810 / 0.411 |
| runs/r2-cpu 仅改 CPU | 249 / 58 / 32 | 446 / 188 / 67 | 433 | 28.945 | 2.489 / 0.561 |
| runs/r2 同时改加载器，采用 | 249 / 58 / 32 | 440 / 188 / 67 | 433 | 28.982 | 1.267 / 0.703 |
| runs/r3 再合并 DSP 窗口标志，淘汰 | 252 / 57 / 32 | 442 / 187 / 67 | 434 | 26.601 | -0.278 / 0.408 |

CPU 节省 5 LUT（1.97%）和 1 FF（1.69%），整机节省 10 LUT（2.22%）和 1 FF。CPU 仍用 2 BSRAM、1 DSP，整机仍用 8 BSRAM、1 DSP。专用 MUX2_LUT5 从 180 增至 192，MUX2_LUT6 保持 24。实际 CLS 数持平。采用版最紧建立路径从数据 RAM gowinSp16_1/DO[7] 到下降沿 RF 写口 DI[26]。

仅改 CPU 的构建与基线输入只差 MuraxJtag.v。加入加载器后，CPU 总 LUT 不变，直接层和乘移子模块从 208 + 41 变为 207 + 42。加载器子树从 106 降到 99 LUT，整机布线另省 6 LUT。综合层级的变化不能直接相加作为整机布线差值。

## 设计和取舍

- 原 EX/MEM 持有 25 位指令上部和 5 位规范化操作码。新方案保存原始 [31:6]、[5] XOR [3]、[4]、[2] 共 29 位。由保持的 4 个低位组合还原 5 位操作码。捕获使能和停顿期间的数据寿命不变，整个流水只省 1 FF。
- EX 与重定向分别选择 RS2 和 PC。JALR 保留位 0 对进位的影响，B 偏移位 11 复用低立即数选择。直接从规范化指令识别条件分支。移位只向 ALU 和乘移单元传递有效标志，方向与算术模式仍取自指令。后续若有插件需要方向枚举，应恢复完整 SHIFT_CTRL。乘法和移位按指令类别选择 DSP 高窗口。
- 12 位 USER1 地址各位由低位全 1 条件产生进位，专用 MUX2_LUT5 在递增值和现有扫描 LUT 输出间选择。有效命令或等待总线时禁止加载读数据，scan_next[12:1] 等于扫描寄存器 [13:2]。写数据低位直接来自原寄存器。未改扫描协议和读捕获时刻。普通加法器候选虽然整机为 432 LUT，却使用 79 ALU，未采用。
- r3 试图让第二拍状态同时编码写回窗口。EX 写回测试在 198000 ps 报 MEM changed before rising edge，且未达到 27 MHz。保留 r2 的独立窗口寄存器。初筛另有直接级联专用选择器的方案报 CK3001，未采用。

## 构建与验证

在实验工作树根目录使用本机 Java 17.0.21.1+2、sbt 1.6.0、SpinalHDL 1.13.0、OSS CAD Suite 和 Gowin 仿真库。构建脚本只接受空的 impl 路径。下面的版本参数选择目录，源码由当前实验提交决定。`build/baseline` 为正式默认构建的工程输入副本。复查时可用基线工作树的默认构建目录替代。

```powershell
$env:OSS_CAD_SUITE = "$env:LOCALAPPDATA/oss-cad-suite"
$env:GOWIN_IDE = 'C:/Gowin/Gowin_V1.9.11.03_Education_x64/IDE'
$env:PATH = "$env:OSS_CAD_SUITE/bin;$env:OSS_CAD_SUITE/lib;$env:PATH"
./script/release_fazy/build.ps1 -Version 7.0.0
python -X utf8 -B tests/fazy/atto_v700_equiv.py build/baseline build/v700_socdsp0_soc
python -B script/release_fazy/test_dsp.py --version 7.0.0 --rtl build/runs/r2/MuraxJtag.v
python -B script/release_fazy/benchmark.py build/runs/r2
```

本机对照由 `./build/run.ps1 r2` 调用 generate.ps1 生成一次，再分别用基线及修改后的板级 RTL 执行 `gw_sh.exe build_gowin.tcl`。独立脚本复建的 `build/v700_socdsp0_soc` 与 r2 的输入仅生成 Verilog 的换行符有差异，位流仅生成时间注释不同。新工作树可将上面仿真命令的 `build/runs/r2` 换成 `build/v700_socdsp0_soc`。JTAG 复现沿用[已有命令](docs/experiments/fazy-v5030-mux.md#复现)，仅在 r2 目录跑 RAM_RESULTS=0 和 1。

- Icarus 定向仿真通过 17/17，包含 24576 个跳转偏移、8192 个写使能、20480 个 RF 地址、3840 个移位及存储数据和 112640 次 RF 写回检查。额外 EX 拍 36736。两组 JTAG 仿真通过，包含延迟 ACK、丢帧、边界地址和 HOLD 后结果读回。
- Yosys 0.71+50 组合等价通过。将操作码捕获和高窗口寄存器的输入表达式展开，比较规范化指令、两个源操作数、逻辑结果、移位量、乘移因子和控制。重定向仅允许在指令位 6 为 1 时出现，与 FazyBranch 一致。未证明整颗 CPU 的时序等价。临时反转候选保存的奇偶位时得到反例。加载器隐藏四组仅在空闲期可能不同的内部 token 连线，保留全部外部输出及状态，424/424 个检查点通过。
- Verilator 短测与基线周期和退休数一致。CoreMark 549195 拍、250881 条，1.820847/MHz，27 MHz 折算 49.16，Fmax 折算 52.77。Dhrystone 100 次 77528 拍、36213 条，0.734124 DMIPS/MHz，27 MHz 折算 19.82，Fmax 折算 21.28。未做正式长测、实板验证、SDF 回标或多种子统计。

## 归档

实验工作树 `D:/CodexWork/Vex/experiments/atto-v700-area`。本地保留 `build/verified/` 的确认位流、报告和测试日志。确认位流 SHA-256 为 `c59bdaf42d8ecbc042e4057bc040b25919aabeef047c1fca741befeb8b973b91`。D 盘空间不足导致首次 sbt 复制依赖失败，实验临时输出通过目录联接放在 `%TEMP%/atto-v700-area-634a8b1b/`。清理临时目录会影响这些中间结果。正式 atto 工作树和交付目录保持原状。
