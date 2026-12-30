# Fazy V5.0.38 默认核 PC 布局与乘移优化

2026-12-30，从 [V5.0.37](fazy_v5.0.37.md)（`7a3a2fb8`）合入[第三轮 CLS 实验](cls3.md)（`cb2995e0`）。保留 EX/MEM 重叠执行、RAW 互锁和 DSP 内部寄存器。正式版的 RTL、CST、布局数据库与入选实验逐字节一致。位流只有文件头的生成时间注释不同。详见[正式构建数据与哈希](v5038.json)。

## 布局和时序

器件 GW1NSR-LV4CQN48PC6/I5，Gowin Education 1.9.11.03，27 MHz，布局和布线选项均为 2。默认 13 位 PC、32 位计时器、内部 DSP 写回、显式 MUX2，SoC DSP 选项 0，IRQ 和越界检查关闭。

| 项目 | V5.0.37 | V5.0.38 | 变化 |
|---|---:|---:|---:|
| CPU 涉及的 CLS（含共享） | 241 | **231** | −10（−4.15%） |
| CPU 独占 / 共享 CLS | 201 / 40 | 197 / 34 | −4 / −6 |
| CPU 全部 LUT + MUX + ALU | 461 | **457** | −4 |
| CPU LUT4 + MUX + ALU | 301 | 296 | −5 |
| 整机 CLS | 387 | **377** | −10（−2.58%） |
| CPU 综合 LUT / FF / ALU | 362 / 55 / 11 | 360 / 55 / 11 | −2 / 0 / 0 |
| CPU MUX2_LUT5 / MUX2_LUT6 | 88 / 1 | 87 / 0 | −1 / −1 |
| PC 的 ALU 与 FF 同槽对数 | 0 | 11 | +11 |
| 整机布线 LUT / FF / ALU | 591 / 185 / 45 | 586 / 185 / 45 | −5 / 0 / 0 |
| 整机 MUX2_LUT5 / MUX2_LUT6 | 114 / 1 | 113 / 0 | −1 / −1 |
| BSRAM / DSP Block | 8 / 1 | 8 / 1 | 不变 |
| Fmax（MHz） | 29.981 | 29.600 | −0.381 |
| 27 MHz 建立 / 保持余量（ns） | 3.684 / 0.558 | 3.254 / 0.558 | −0.430 / 0 |

[构建脚本](../../script/release_fazy/build.ps1)在默认版 CST 中将 PC[12:2] 的各位 ALU 和 FF 分别约束到 R8C21、R8C22 的对应槽位。复现时须保留这些约束，核对[统计脚本](../../script/release_fazy/cls_audit.py)输出的 PC_pairs 为 11。PC[3] 的基址选择与高位统一，取消最后一级 MUX2_LUT6。Store 写数据独立于乘移因子，计算 Store 地址时因子固定为 1。上半 DSP 的 C[48:39] 直接选择下半结果的符号位或低位数据。

CPU 的 CLS 按布局位置去重，网表原语按实例计数。正式版可定位 373 个 CLS，另有 4 个无法归属，整机采用厂商报告总数。与时序报告匹配的 99 个逻辑实例坐标均一致。27 MHz 建立及保持均无违例。最差建立路径从 EX 指令寄存器 FazyPipeline_saved_2_s0/Q 到指令 RAM 的 AD[11]。两个 MULTALU36X18 仍共用 DSP_R19[3]。

## 回归与短测

仅验证默认配置，未上板。21 项定向仿真及两项 JTAG 检查通过，涵盖同步应答、状态、地址边界和 32768 次地址递增。两个正式版本连续发射并退休 256 条独立指令，累计提交 272 条，8 次延迟读、20 拍 MEM 停顿、11 拍仅 EX 停顿、28 拍 RAW。另一次固定种子仿真中，复位后 5000 拍取指、流水握手、总线与 RF 写回轨迹逐字节一致。

两个正式版本的 Verilator 短测 results.json 完全一致。以下分数由频率和仿真周期折算，CoreMark 单轮时长低于正式计分要求。

| 固件 | 周期 | 退休指令 | RAW / DSP RAW | 每 MHz | 27 MHz | 29.600 MHz |
|---|---:|---:|---:|---:|---:|---:|
| CoreMark 单轮 | 345058 | 250881 | 62563 / 8181 | 2.898064 | 78.25 | 85.78 |
| Dhrystone 100 次（DMIPS） | 47816 | 36213 | 6501 / 200 | 1.190296 | 32.14 | 35.23 |

## 复现

在标签 `fazy-v5.0.38` 对应源码的新工作树运行。工具链见[环境记录](../environment.md)。如需对照，请用旧标签单独生成 V5.0.37 默认工程，版本参数不会切换源码。

```powershell
$env:OSS_CAD_SUITE="$env:LOCALAPPDATA/oss-cad-suite"
$env:GOWIN_IDE='C:/Gowin/Gowin_V1.9.11.03_Education_x64/IDE'
$env:JAVA_TOOL_OPTIONS='-XX:ActiveProcessorCount=2'
./script/release_fazy/build.ps1 -Version 5.0.38
$b='build/v5038_socdsp0_soc'
python -B script/release_fazy/cls_audit.py $b
python -B script/release_fazy/test_dsp.py --version 5.0.38
python -B script/release_fazy/benchmark.py $b
python -B tests/jtag/test_sync_ack.py $b
$env:PATH="$env:OSS_CAD_SUITE/bin;$env:OSS_CAD_SUITE/lib;$env:PATH"
iverilog.exe -g2012 -s loader_increment_tb -o build/v5038_inc.vvp src/board/tangnano4k/rtl/jtag_user1_word_loader_ram.v tests/jtag/v5030_loader_increment_tb.v
vvp.exe build/v5038_inc.vvp
```

连续发射和逐拍对比见[实验复现命令](cls3.md#复现与归档)，将 build/0 换成 V5.0.37 默认工程目录，$b 指向本版工程。连续发射测试台取自本地历史提交 `01f04ac7`。
