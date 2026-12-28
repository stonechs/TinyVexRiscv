# Fazy V5.0.34 的 LUT 优化实验

2026-12-28，从 `fazy-v5.0.34`（`12520a3cc389ae3f8b623ce543a91c4f645e2fd0`）建立独立工作树 `experiments/fazy-v5034-lut`。实验提交由本地标签 `exp/fazy-v5034-lut` 标识。目标是减少默认整机的 LUT，保持 CPU 55 FF、原有 ALU 数量和执行周期。

## 选择逻辑

- [寄存器堆](../../src/fazy/scala/FazyRegFile.scala)先按停顿状态选 Decode 或 EX 指令的两个源地址，再把同一个 rs1 地址送入两个读口的选择逻辑。JALR 仍由第二口读基址，第一口读 x0。
- [取指](../../src/fazy/scala/FazyFetch.scala)将 PC[12:3] 的选择配到已有的 EX PC 和偏移 LUT 上。顺序取指用当前 PC，直接跳转用 EX PC，间接跳转用第二读口。仅在重定向且间接跳转时选第二路，此时该路必为基址，偏移继续送加法器 I1。PC[2] 和 JALR 最低两位进位保持原逻辑。
- [DSP](../../src/fazy/scala/ExMulShift.scala)把上半乘加器 C[48:39] 的选择分配给已有乘数 LUT 对应的专用 MUX。两级使用相同的 low 控制。low 为 0 时，外层只取第一路的符号扩展。low 为 1 时，外层只取第二路的下半乘加器 DOUT[10:1]。接到未选通路的乘数位不影响结果。保留 MEM 的高低字选择和 DSP 输出寄存器。

仅在共享加法器及显式 MUX2 同时启用时使用这些改动。保持原有 EX/MEM、RAW 互锁和 RAM 等待协议。本轮验证默认配置，未复测 IRQ、外部写回及关闭显式 MUX2 的配置。

## 资源和时序

GW1NSR-LV4CQN48PC6/I5，Gowin Education 1.9.11.03，27 MHz。正式基线取自 `fazy_worktree/build/v5034_socdsp0_soc`，实验版取自本工作树同名目录。比对了 TCL、顶层、CST、SDC、初始化文件和两个跑分固件，内容一致。CPU 取综合 XML 的 system_cpu 子树，整机取布线报告。频率为各次布线的静态时序结果。

| 方案 | CPU LUT / ALU / FF | 整机 LUT / ALU / FF | Logic | CLS | Fmax MHz |
|---|---|---|---:|---:|---:|
| V5.0.34 | 330 / 11 / 55 | 526 / 45 / 185 | 571 | 406 | 30.819 |
| PC 恢复用进位链 | 320 / 21 / 55 | 514 / 56 / 185 | 570 | 409 | 27.800 |
| 只共享 RF 地址 | 327 / 11 / 55 | 523 / 45 / 185 | 568 | 415 | 27.426 |
| PC 进位链加 RF | 320 / 21 / 55 | 513 / 56 / 185 | 569 | 414 | 30.352 |
| 只改取指选择 | 321 / 11 / 55 | 519 / 45 / 185 | 564 | 412 | 27.862 |
| 取指加 RF | 317 / 11 / 55 | 515 / 45 / 185 | 560 | 417 | 29.413 |
| 取指加 DSP | 308 / 11 / 55 | 506 / 45 / 185 | 551 | 411 | 28.279 |
| 三项合并，先选跳转基址 | 312 / 11 / 55 | 505 / 45 / 185 | 550 | 417 | 28.808 |
| **最终版，三项合并** | **310 / 11 / 55** | **503 / 45 / 185** | **548** | **418** | **29.431** |

按整机 LUT 选择最终版。仅合并取指和 DSP 的 CPU 综合结果少 2 LUT，但整机多 3 LUT，Fmax 低 1.152 MHz。中间方案只用于筛选，最终源码去掉实验开关，重新生成 RTL、综合、布线和验证。

最终版 CPU 综合节省 20 LUT，布线网表按 CPU 层级统计的 LUT1 至 LUT4 从 329 降至 309，FF 保持 55。整机节省 23 LUT（4.37%），Logic 减少 23。整机 MUX2_LUT5 从 154 增至 189，MUX2_LUT6 从 33 增至 53。专用 MUX 需要配对布局，实际 CLS 增加 12。两版均使用 8 BSRAM 和同一 DSP Block 的两个 MULTALU36X18。

建立和保持裕量从 4.590 / 0.411 ns 变为 3.060 / 0.411 ns。最终版最差建立路径从 CPU 的 FazyPipeline_saved_2_s0 到指令 RAM 的 ram_ram_0。Fmax 下降 1.388 MHz，两版均满足 27 MHz。未做实板测试。

## 仿真与跑分

最终版 21 项定向仿真通过，包括 RF 地址选择、停顿重读、PC 恢复、DSP 运算与使能、乘法边界及延迟访存。另通过 JTAG 状态与地址边界、32,768 次地址递增检查。下表的周期、退休指令、RAW 和 DSP RAW 取自 RTL 仿真，两版 `bench/results.json` 逐字节一致。总分按时钟频率折算。

| 固件 | 周期 | 退休指令 | RAW | DSP RAW | 每 MHz | 27 MHz | 基线 Fmax | 最终 Fmax |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| CoreMark | 345058 | 250881 | 62563 | 8181 | 2.898064 | 78.25 | 89.32 | 85.29 |
| Dhrystone 100（DMIPS） | 47816 | 36213 | 6501 | 200 | 1.190296 | 32.14 | 36.68 | 35.03 |

## 复现最终版

从实验提交的全新工作树执行。构建脚本会保护已有输出。保留的本地实验目录含 `build/v5034_socdsp0_soc` 下的 RTL、综合布线报告、位流和跑分结果，以及 `build/final*.log` 日志。

```powershell
$env:OSS_CAD_SUITE="$env:LOCALAPPDATA/oss-cad-suite"
$env:GOWIN_IDE='C:/Gowin/Gowin_V1.9.11.03_Education_x64/IDE'
$env:JAVA_TOOL_OPTIONS='-XX:ActiveProcessorCount=2'
./script/release_fazy/build.ps1 -Version 5.0.34
python -B script/release_fazy/test_dsp.py --version 5.0.34
python -B script/release_fazy/benchmark.py build/v5034_socdsp0_soc
python -B tests/jtag/test_sync_ack.py build/v5034_socdsp0_soc
$env:PATH="$env:OSS_CAD_SUITE/bin;$env:OSS_CAD_SUITE/lib;$env:PATH"
iverilog.exe -g2012 -s loader_increment_tb -o build/v5034_inc.vvp src/board/tangnano4k/rtl/jtag_user1_word_loader_ram.v tests/jtag/v5030_loader_increment_tb.v
vvp.exe build/v5034_inc.vvp
```
