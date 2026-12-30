# Fazy V5.0.37 默认核 CLS 优化

2026-12-30，从 `fazy` 的 `f7bc1bba` 合入[第一轮](cls15.md)（`7e0d853d`）和[第二轮](cls2.md)（`6b59acc6`）。默认配置保留 EX/MEM 重叠执行、RAW 互锁和 DSP 内部输出寄存器。主要调整取指和写回选择、移位因子译码、RF 地址、Store 与 JTAG 选择器的布局。正式工程重新生成的 RTL 和布局数据库分别与第二轮逐字节一致。

## 布局与资源

器件 GW1NSR-LV4CQN48PC6/I5，Gowin Education 1.9.11.03，布局和布线选项均为 2。默认配置为 13 位 PC、32 位计时器、IRQ 关闭、显式 MUX2、DSP 内部写回、SoC DSP 选项 0、边界检查关闭。详见[构建数据及哈希](v5037.json)。

| 指标 | [V5.0.36](fazy_v5.0.36.md) | V5.0.37 | 变化 |
|---|---:|---:|---:|
| CPU 涉及的 CLS（含共享） | 295 | 241 | −54（−18.31%） |
| CPU LUT4 + MUX2_LUT5 + MUX2_LUT6 + ALU | 424 | 301 | −123（−29.01%） |
| 整机 CLS | 418 | 387 | −31（−7.42%） |
| CPU 独占 / 共享 CLS | 227 / 68 | 201 / 40 | −26 / −28 |
| CPU LUT1 至 LUT4 + 两级 MUX + ALU | 504 | 461 | −43 |
| CPU 布线网表 LUT4 / MUX5 / MUX6 / ALU | 229 / 147 / 37 / 11 | 201 / 88 / 1 / 11 | −28 / −59 / −36 / 0 |
| CPU 综合 LUT / FF / ALU | 310 / 55 / 11 | 362 / 55 / 11 | +52 / 0 / 0 |
| 整机布线 LUT / FF / ALU | 503 / 185 / 45 | 591 / 185 / 45 | +88 / 0 / 0 |
| 整机 MUX5 / MUX6 | 189 / 53 | 114 / 1 | −75 / −52 |
| 整机 BSRAM / DSP Block | 8 / 1 | 8 / 1 | 0 / 0 |
| Fmax（MHz） | 29.431 | 29.981 | +0.550 |
| 27 MHz 建立 / 保持余量（ns） | 3.060 / 0.411 | 3.684 / 0.558 | +0.624 / +0.147 |

CPU 综合 LUT 增多，专用 MUX 减少。部分三输入选择从 LUT4 改为 LUT3，因此只计 LUT4 的原语降幅大于全部 LUT 的合计降幅。按[统计脚本](../../script/release_fazy/cls_audit.py)从布线网表及布局数据库提取 CPU 所在位置，每个共享位置计一次。两版可定位 413 / 382 个 CLS，各比厂商整机报告少 5 个，未将差额归给 CPU。新版本中时序报告能匹配的 91 个实例坐标均一致。整机 CLS 直接取厂商报告。

两个 MULTALU36X18 位于 DSP_R19[3]。27 MHz 无建立或保持违例，Fmax 来自本次静态时序分析。

## 验证

仅验证默认配置，未上板。定向仿真通过 21 项。JTAG 同步应答、状态和地址边界仿真通过，另通过 32768 次地址递增检查。使用同一个[测试台](../../tests/fazy/cls_trace_tb.v)分别运行两个正式版本，复位后 5000 拍轨迹完全一致，包括 167 次 Store、302 次 Load、1017 拍 RAW 和 2359 次 RF 写回。

Verilator 短测结果与 V5.0.36 一致。下表按周期和时钟折算，CoreMark 单轮时长未达到正式计分要求。

| 短测 | 周期 | 退休指令 | RAW / DSP RAW | 每 MHz | 27 MHz | 29.981 MHz |
|---|---:|---:|---:|---:|---:|---:|
| CoreMark | 345058 | 250881 | 62563 / 8181 | 2.898064 | 78.25 | 86.89 |
| Dhrystone 100 次（DMIPS） | 47816 | 36213 | 6501 / 200 | 1.190296 | 32.14 | 35.69 |

## 复现

在 `fazy-v5.0.37` 对应源码的新工作树执行。工具链见[环境记录](../environment.md)。对照目录应从 `fazy-v5.0.36` 对应源码独立生成，版本参数不会切换源码。

```powershell
$env:OSS_CAD_SUITE="$env:LOCALAPPDATA/oss-cad-suite"
$env:GOWIN_IDE='C:/Gowin/Gowin_V1.9.11.03_Education_x64/IDE'
$env:JAVA_TOOL_OPTIONS='-XX:ActiveProcessorCount=2'
./script/release_fazy/build.ps1 -Version 5.0.37
$b='build/v5037_socdsp0_soc'
python -B script/release_fazy/cls_audit.py $b
python -B script/release_fazy/test_dsp.py --version 5.0.37
python -B script/release_fazy/benchmark.py $b
python -B tests/jtag/test_sync_ack.py $b
$env:PATH="$env:OSS_CAD_SUITE/bin;$env:OSS_CAD_SUITE/lib;$env:PATH"
iverilog.exe -g2012 -s loader_increment_tb -o build/v5037_inc.vvp src/board/tangnano4k/rtl/jtag_user1_word_loader_ram.v tests/jtag/v5030_loader_increment_tb.v
vvp.exe build/v5037_inc.vvp
```

逐拍对比沿用[第二轮命令](cls2.md#复现)，将 `build/0` 替换为 V5.0.36 对照目录，`$b` 使用上面的 V5.0.37 目录。
