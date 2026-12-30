# Fazy V5.0.36 第二轮 CLS 优化

2026-12-30，在 `exp/fazy-cls2` 上以[第一轮](cls15.md)的 `7e0d853d` 为基线。正式版对照为 `fazy` 的 `f7bc1bba`。只验证默认配置，保留每拍发射、RAW 互锁、DSP 共享加法和原有访存时序。未合入正式分支，未上板。

## 三项指标

| 指标 | 正式版 | 第一轮 | 第二轮 | 本轮变化 | 相对正式版 |
|---|---:|---:|---:|---:|---:|
| CPU 涉及的 CLS（含共享） | 295 | 245 | **241** | −4（−1.63%） | −18.31% |
| CPU LUT4 + MUX2_LUT5 + MUX2_LUT6 + ALU | 424 | 359 | **301** | −58（−16.16%） | −29.01% |
| 整机 CLS | 418 | 389 | **387** | −2（−0.51%） | −7.42% |

第二项按布线网表逐个原语相加。LUT4 减少 56 个，同时 LUT3 增加 56 个。把 LUT1 至 LUT3 也纳入统计，CPU 只减少 4 个原语，整机减少 5 个。判断实际面积收益应以布局结果为主。

| 布线网表原语 | CPU 第一轮 | CPU 第二轮 | 整机第一轮 | 整机第二轮 |
|---|---:|---:|---:|---:|
| LUT1 / LUT2 | 0 / 22 | 0 / 20 | 1 / 47 | 1 / 44 |
| LUT3 / LUT4 | 84 / 257 | 140 / 201 | 126 / 416 | 223 / 319 |
| MUX2_LUT5 / MUX2_LUT6 | 89 / 2 | 88 / 1 | 115 / 2 | 114 / 1 |
| ALU | 11 | 11 | 43 | 43 |
| LUT4 + 两级 MUX + ALU | 359 | 301 | 576 | 477 |
| LUT1 至 LUT4 + 两级 MUX + ALU | 465 | 461 | 750 | 745 |

[统计脚本](../../script/release_fazy/cls_audit.py)按 `MuraxV4.vo` 实例名识别 `murax/system_cpu/`，关联同次布线的 `MuraxV4.db`，按位置去重。CPU 独占 210 → 201，共享 35 → 40。MUX2_LUT5 同位置具有两个 LUT 的数量从 85/89 变为 86/88。时序报告中可核对的 106 / 91 个实例坐标均相符。两版可定位的整机 CLS 为 385 / 382，与厂商报告相差 4 / 5，未将差额分摊给 CPU。CPU 的 4 个 CLS 差异较小，受布局和层级归属影响。整机 CLS 直接取厂商报告。

## 设计和选型

- 取指 PC[4] 与 PC[12:5] 共用相同结构，将顺序取指或 JALR 的基址与恢复的 EX PC 交给一级专用 MUX。PC[3] 保留两级选择，减少各一个 MUX2_LUT5 和 MUX2_LUT6。
- 移位因子采用 8 行 × 4 列独热译码。行只看 index[4:2]，列合并移位使能与 index[1:0]。Store 低字节直接取 RS2，解除与移位译码的耦合。
- EX 复用访存使能识别 Store，统一共享加法路径的低五位清零条件，PC[4:2] 在 encodedAddend 端注入。两位移位控制共用掩码 0x3054。
- RF 读地址、Load、乘法回写低字节、取指与装载器的三输入选择改为 LUT3，保留相邻专用 MUX 所需的 LUT 输出。没有新增流水寄存器。

| 布线筛选方案 | CPU CLS | CPU 三类原语合计 | 整机 CLS | Fmax（MHz） |
|---|---:|---:|---:|---:|
| 仅替换三输入选择 | 249 | 312 | 394 | 29.850 |
| 首版移位矩阵 | 247 | 304 | 393 | 28.675 |
| 候选 orpw | 240 | 310 | 389 | 28.938 |
| 候选 cbwp | 241 | 311 | 384 | 29.147 |
| 最终版 cojp 清理后重建 | 241 | 301 | 387 | 29.981 |

仅替换三输入选择会增加 CLS。orpw 的整机 CLS 持平。cbwp 的整机更小，但改变了 FENCE 相关译码，且原语合计更高、时序更差。筛选行只用于比较布局，完整回归针对最终版。去掉实验开关后从 Scala 重新生成，最终版的 RTL 与布局数据库分别和入选候选逐字节相同。第一轮重新布线的数据库与原实验一致。

## 资源与时序

器件 GW1NSR-LV4CQN48PC6/I5，Gowin Education 1.9.11.03，布局和布线选项均为 2，27 MHz。默认 13 位 PC、32 位定时器、IRQ 关闭、SoC DSP 选项 0。两版顶层、约束、工程、初始化和跑分固件一致。

| 报告项 | 第一轮 | 第二轮 |
|---|---:|---:|
| CPU 综合 LUT / FF / ALU | 364 / 55 / 11 | 362 / 55 / 11 |
| 整机 PNR LUT / FF / ALU | 594 / 185 / 45 | 591 / 185 / 45 |
| 整机 Logic | 639 | 636 |
| BSRAM / DSP Block | 8 / 1 | 8 / 1 |
| Fmax（MHz） | 29.943 | 29.981 |
| 最差建立 / 保持余量（ns） | 3.641 / 0.710 | 3.684 / 0.558 |

整机 PNR 报告计 45 ALU，网表可见 43 ALU，两种口径分别统计。相对正式版，CPU 综合 LUT 仍多 52 个，整机 LUT 多 88 个。两个 MULTALU36X18 均在 DSP_R19[3]。27 MHz 建立和保持均无违例。最终最差建立路径从 EX 保存位经 ALU 控制、encodedAddend、低半 DSP、分支选择与 PC 加法链到指令 RAM 地址口。

## 功能和性能

21 项定向仿真全部通过。JTAG 应答、状态与边界检查通过，地址递增 32768 次通过。复用第一轮连续发射测试台，两版均连续发射和退休 256 条，共提交 272 条，延迟读 8 次，MEM 停顿 20 拍，仅 EX 停顿 11 拍，RAW 28 拍。

新增[逐拍对比测试台](../../tests/fazy/cls_trace_tb.v)，固定种子 0x50360002，改变指令相关性、数据总线就绪和读返回延迟。复位后 5000 拍取指、流水握手、RAW、总线请求和 RF 写回记录逐字节相同。覆盖 167 次写存储器、302 次读、1017 拍 RAW、362 拍重定向和 2359 次 RF 写回。该测试对比两版行为，未做形式等价证明。

Verilator 短测 results.json 与第一轮一致。频率对应的分数由仿真周期折算。

| 固件 | 周期 | 退休 | RAW / DSP RAW | 每 MHz | 27 MHz | 第一轮 Fmax | 第二轮 Fmax |
|---|---:|---:|---:|---:|---:|---:|---:|
| CoreMark 单轮 | 345058 | 250881 | 62563 / 8181 | 2.898064 | 78.25 | 86.78 | 86.89 |
| Dhrystone 100（DMIPS） | 47816 | 36213 | 6501 / 200 | 1.190296 | 32.14 | 35.64 | 35.69 |

## 复现

两版在各自工作树使用以下构建命令。将第一轮生成目录另存为第二轮的 `build/0`。在第二轮工作树运行对比，确保两次使用同一路径的测试台。JTAG 和连续发射检查沿用[第一轮命令](cls15.md#复现与归档)，其中 `build/baseline` 换为 `build/0`。本地日志保存在 `build/cls-*.log` 和 `build/summary.log`。实验提交可用 `git log -1 -- docs/fazy_reports/cls2.md` 查询。

```powershell
$env:OSS_CAD_SUITE="$env:LOCALAPPDATA/oss-cad-suite"
$env:GOWIN_IDE='C:/Gowin/Gowin_V1.9.11.03_Education_x64/IDE'
$env:JAVA_TOOL_OPTIONS='-XX:ActiveProcessorCount=2'
./script/release_fazy/build.ps1 -Version 5.0.36
$b='build/v5036_socdsp0_soc'
python -B script/release_fazy/cls_audit.py build/0 $b
python -B script/release_fazy/test_dsp.py --version 5.0.36
python -B script/release_fazy/benchmark.py $b
$env:PATH="$env:OSS_CAD_SUITE/bin;$env:OSS_CAD_SUITE/lib;$env:PATH"
$tb=(Resolve-Path tests/fazy/cls_trace_tb.v).Path
foreach ($dir in 'build/0',$b) {
    Push-Location $dir
    try {
        iverilog.exe -g2012 -DSYNTHESIS -s cls_trace_tb -o trace.vvp MuraxJtag.v "$env:GOWIN_IDE/simlib/gw1n/prim_sim.v" $tb
        if ($LASTEXITCODE) { throw 'compile failed' }
        vvp.exe trace.vvp > trace.log
        if ($LASTEXITCODE) { throw 'simulation failed' }
        Get-Content trace.log -Tail 2
    } finally { Pop-Location }
}
if ((Get-FileHash build/0/trace.log).Hash -ne (Get-FileHash "$b/trace.log").Hash) { throw 'trace mismatch' }
```
