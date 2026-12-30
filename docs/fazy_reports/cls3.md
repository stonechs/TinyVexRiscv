# Fazy V5.0.37 第三轮 CLS 优化实验

2026-12-30，基线为本地 `fazy-v5.0.37`（`7a3a2fb87fe178604a0afdd016d162d17ba36c6e`），实验分支 `exp/fazy-cls3`。验证 PC 加法器和 FF 配对、乘移因子简化、DSP 上半 C 口编码能否在保留每拍发射和周期数的前提下减少布局占用。仅测试默认配置，未合入正式分支，未上板。

## 结果

| 指标 | 正式版 | 第三轮 | 变化 |
|---|---:|---:|---:|
| CPU 涉及的 CLS（含共享） | 241 | **231** | −10（−4.15%） |
| CPU 独占 / 共享 CLS | 201 / 40 | 197 / 34 | −4 / −6 |
| CPU 全部 LUT + MUX + ALU | 461 | **457** | −4（−0.87%） |
| CPU LUT4 + MUX + ALU | 301 | 296 | −5 |
| 整机 CLS | 387 | **377** | −10（−2.58%） |
| CPU 布线 LUT2 / LUT3 / LUT4 | 20 / 140 / 201 | 23 / 138 / 198 | +3 / −2 / −3 |
| CPU 布线 MUX2_LUT5 / MUX2_LUT6 | 88 / 1 | 87 / 0 | −1 / −1 |
| CPU 综合 LUT / FF / ALU | 362 / 55 / 11 | 360 / 55 / 11 | −2 / 0 / 0 |
| 整机布线 LUT / FF / ALU | 591 / 185 / 45 | 586 / 185 / 45 | −5 / 0 / 0 |
| 整机全部 LUT + MUX + ALU（网表） | 745 | 738 | −7 |
| BSRAM / DSP Block | 8 / 1 | 8 / 1 | 不变 |
| Fmax（MHz） | 29.981 | **29.600** | −0.381 |
| 27 MHz 建立 / 保持余量（ns） | 3.684 / 0.558 | 3.254 / 0.558 | −0.430 / 0 |

Gowin Education 1.9.11.03，GW1NSR-LV4CQN48PC6/I5，布局和布线选项均为 2。13 位 PC、32 位定时器、显式 MUX2、DSP 内部写回，SoC DSP 选项 0，关闭 IRQ 和越界检查。两个 MULTALU36X18 仍共用 DSP_R19[3]。顶层、SDC、TCL、工程、固件和 RF 初始化相同。CST 增加 PC 位置约束，未修改时钟要求。27 MHz 建立和保持均无违例。最差建立路径由 FazyPipeline_saved_2_s0/Q 经 wideMux_86、下半 DSP 的 DOUT[33]、分支及取指选择、PC 进位链到指令 RAM 的 AD[11]。

CPU 的 CLS 由[布局统计脚本](../../script/release_fazy/cls_audit.py)按位置去重，CPU 与其他层级共用时计一次。能与时序报告匹配的 91 / 99 个实例坐标均一致。两版网表可定位 382 / 373 个 CLS，厂商报告另有 5 / 4 个无法归属。整机 CLS 取厂商报告，原语合计取布线网表。全部 LUT 合计包含 LUT1 至 LUT4。三项主指标均改善，CPU 原语总数仍比上轮预想的 450 多 7 个。

## 实现和对照

1. [PC 配对](../../script/release_fazy/build.ps1)将 PC[12:2] 对应的 11 个 ALU 及 11 个 FF 放在 R8C21 和 R8C22。逐位核对行、列和 A/B 槽，配对数从 0 变成 11，仍用 6 个进位链 CLS。网表中每位 SUM 与对应 FF 的 D 接同一条线，原 CE 和复位保留。单改同步复位无法自动配对。让 PC 经过保持选择器会增加 11 个 LUT，未采用。[PC 基址选择](../../src/fazy/scala/FazyFetch.scala)把 PC[3] 与 PC[12:4] 统一为一级专用选择。87 个 MUX2_LUT5 均有两个 LUT 同位置。
2. [乘移因子](../../src/fazy/scala/FazyDatapath.scala)的寄存器输入统一由 MUL 使能。Store 数据直接走原来的 RS2 数据通路，因子固定为 1。最低位用互斥条件相或，普通算术取 1，乘法取 RS2[0]，移位取零移位指示，按位逻辑取 0。定向测试对新实现检查完整 32 位 Store 因子，同时保留整字总线数据与高半字检查。
3. [DSP C 口](../../src/fazy/scala/ExMulShift.scala)的交叉项为下半乘加结果算术右移 16 位，C[48:39] 的高字输入均等于下半 DOUT[53]。显式使用 10 个 LUT3 在该符号位和 DOUT[10:1] 间选择，布线由 6 个 CLS 收至 5 个。未删除 MEM 高低字选择，未增加寄存器或流水级。

| 默认配置筛选 | CPU CLS | CPU 全部 LUT + MUX + ALU | 整机 CLS | Fmax MHz |
|---|---:|---:|---:|---:|
| 基线，无 PC 约束 | 241 | 461 | 387 | 29.981 |
| 最终 RTL，无 PC 约束 | 251 | 457 | 388 | 29.760 |
| 基线 + R8C21 起始位置 | 238 | 461 | 382 | 28.677 |
| 同位置 + 乘移因子全宽统一、最低位化简 | 240 | 462 | 383 | 28.391 |
| 同位置再加 C 口 LUT3 | 240 | 460 | 386 | 28.387 |
| 同位置再统一 PC[3]，最终版 | 231 | 457 | 377 | 29.600 |
| 最终 RTL，R11C21 起始位置 | 234 | 457 | 379 | 29.867 |
| 最终 RTL，R9C23 起始位置 | 235 | 457 | 375 | 27.689 |

各行独立布局，差值受整个设计的重新摆放影响。优先 CPU CLS，选择 R8C21。只合入 RTL 而遗漏 CST 会使结果变差。位置依赖当前器件、工具及层级命名，改版后应复核 PC_pairs 为 11。筛选只用于比较布局，最终版从无实验开关的 Scala 重新生成并完整验证，RTL、布局库与入选候选逐字节一致。

## 验证

默认配置 21 项定向仿真通过，包括 3840 组移位因子与 Store、107520 组 DSP 时钟与使能、18496 组共享运算和 5119 次 EX PC 检查。JTAG 应答、状态和地址边界通过，另通过 32768 次地址递增。两版均连续发射并退休 256 条独立指令，总计提交 272 条，8 次延迟读，MEM 停顿 20 拍、仅 EX 停顿 11 拍、RAW 28 拍。5000 拍轨迹逐字节一致，覆盖 167 次 Store、302 次 Load、1017 拍 RAW、362 拍重定向和 2359 次 RF 写回。

两版 Verilator 短测 results.json 逐字节一致。下表按仿真周期和频率折算。Fmax 略降，在板载 27 MHz 下两版分数相同。

| 项目 | 周期 | 退休 | RAW / DSP RAW | 每 MHz | 27 MHz | 原 Fmax | 新 Fmax |
|---|---:|---:|---:|---:|---:|---:|---:|
| CoreMark 单轮 | 345058 | 250881 | 62563 / 8181 | 2.898064 | 78.25 | 86.89 | 85.78 |
| Dhrystone 100 次（DMIPS） | 47816 | 36213 | 6501 / 200 | 1.190296 | 32.14 | 35.69 | 35.23 |

## 复现与归档

从实验提交的新工作树运行。版本参数沿用 5.0.37。将正式标签独立构建的默认工程复制到实验目录 build/0，保留正式树产物。执行下列命令，连续发射测试台来自本地历史提交 01f04ac7，仅使用其测试文件。

```powershell
$env:OSS_CAD_SUITE="$env:LOCALAPPDATA/oss-cad-suite"
$env:GOWIN_IDE='C:/Gowin/Gowin_V1.9.11.03_Education_x64/IDE'
$env:JAVA_TOOL_OPTIONS='-XX:ActiveProcessorCount=2'
./script/release_fazy/build.ps1 -Version 5.0.37
$b='build/v5037_socdsp0_soc'
python -B script/release_fazy/cls_audit.py build/0 $b
python -B script/release_fazy/test_dsp.py --version 5.0.37
python -B script/release_fazy/benchmark.py $b
python -B tests/jtag/test_sync_ack.py $b
$env:PATH="$env:OSS_CAD_SUITE/bin;$env:OSS_CAD_SUITE/lib;$env:PATH"
iverilog.exe -g2012 -s loader_increment_tb -o build/cls-inc.vvp src/board/tangnano4k/rtl/jtag_user1_word_loader_ram.v tests/jtag/v5030_loader_increment_tb.v
vvp.exe build/cls-inc.vvp
git show 01f04ac7:tests/fazy/dsp_fields_tb.v | Set-Content build/dsp_fields_tb.v -Encoding ascii
$tb=(Resolve-Path tests/fazy/cls_trace_tb.v).Path
foreach ($dir in 'build/0',$b) {
    Push-Location $dir
    try {
        iverilog.exe -g2012 -DSYNTHESIS -s cls_trace_tb -o trace.vvp MuraxJtag.v "$env:GOWIN_IDE/simlib/gw1n/prim_sim.v" $tb
        if ($LASTEXITCODE) { throw 'trace compile failed' }
        vvp.exe trace.vvp > trace.log
        if ($LASTEXITCODE) { throw 'trace failed' }
        iverilog.exe -g2012 -DSYNTHESIS -s dsp_fields_tb -o issue.vvp MuraxJtag.v "$env:GOWIN_IDE/simlib/gw1n/prim_sim.v" ../dsp_fields_tb.v
        if ($LASTEXITCODE) { throw 'issue compile failed' }
        vvp.exe issue.vvp > issue.log
        if ($LASTEXITCODE) { throw 'issue failed' }
    } finally { Pop-Location }
}
foreach ($n in 'trace','issue','bench/results.json') {
    $file = if ($n -like '*.json') { $n } else { "$n.log" }
    if ((Get-FileHash "build/0/$file").Hash -ne (Get-FileHash "$b/$file").Hash) { throw "mismatch $file" }
}
```

实验提交可用 `git log -1 -- docs/fazy_reports/cls3.md` 查询。保留本地 build/0、build/v5037_socdsp0_soc、build/layout、build/candidates、build/final.log 和 build/cls-*.log。
