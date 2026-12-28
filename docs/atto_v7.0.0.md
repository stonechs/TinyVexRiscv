# Atto V7.0.0 初始版本

2026-12-27。正式工作树为 `D:/2026work/Vex/atto_worktree`，本地分支 `atto`，标签 `atto-v7.0.0`。从 [Fazy V5.0.30](fazy_v5.0.30.md)（`4b339f80`）分出，快进合入优化提交 `a4022845`。保留原有 Scala 包、模块名和构建脚本路径，便于复用时序约束和测试台。V7 构建与测试使用独立的 `build/v700_*` 目录。未推送、未发布、未上板。

## 实现与资源

EX 与 MEM 分时执行。乘法和移位共用一个 MULTALU36X18。移位因子采用 4×4 行列译码，16 个专用选择器复用乘法和存储的高半字通路。USER1 扫描输入 LUT 提供加载器高半字，满足 Gowin 写入选择器的局部连接要求。替换加载器时须保留这一路 LUT 输入。详见[优化方案与对照实验](experiments/fazy-v5030-mux.md)。

| 配置 | CPU LUT / ALU / FF | 整机 LUT / ALU / FF | CLS | DSP | BSRAM | Fmax MHz | Setup / Hold ns |
|---|---:|---:|---:|---:|---:|---:|---:|
| Fazy V5.0.30 默认 | 272 / 32 / 59 | 474 / 67 / 189 | 414 | 1 | 8 | 29.615 | 1.635 / 0.558 |
| Atto V7.0.0 默认 | 254 / 32 / 59 | 450 / 67 / 189 | 433 | 1 | 8 | 28.084 | 0.715 / 0.558 |
| Fazy V5.0.30 IRQ | 302 / 32 / 74 | 511 / 67 / 206 | 440 | 1 | 8 | 27.415 | 0.281 / 0.708 |
| Atto V7.0.0 IRQ | 283 / 32 / 74 | 490 / 67 / 206 | 460 | 1 | 8 | 27.668 | 0.447 / 0.709 |
| Atto V7.0.0 外部写回 | 369 / 32 / 89 | 573 / 67 / 219 | 412 | 2 | 8 | 35.147 | 4.293 / 0.558 |

Gowin Education 1.9.11.03，GW1NSR-LV4CQN48PC6/I5，布局和布线选项均为 2。CPU 取综合报告 `system_cpu` 子树，整机取布线报告。默认和 IRQ 均有 180 个 MUX2_LUT5 和 24 个 MUX2_LUT6。与 Fazy 基线相比，默认整机少 24 LUT、多 19 CLS，IRQ 少 21 LUT、多 20 CLS。外部写回配置多 1 LUT、14 CLS。

在 Atto 工作树重新生成三套工程及位流。每套分别对照实验目录中的 16 个输入文件，包含生成 RTL、RF 初始化、板级 RTL、约束、工程、构建 TCL 和固件，内容均一致。三份位流去除 `//Created Time:` 行后均与实验版一致。[资源、时序、跑分与原始位流 SHA-256](atto_reports/v700.json)。

## 验证与性能

| 配置 | CoreMark 周期 | CM/MHz | CM @27 | CM @Fmax | Dhrystone 100 次周期 | DMIPS/MHz | DMIPS @27 | DMIPS @Fmax |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 默认 | 549195 | 1.820847 | 49.16 | 51.14 | 77528 | 0.734124 | 19.82 | 20.62 |
| IRQ | 549195 | 1.820847 | 49.16 | 50.38 | 77528 | 0.734124 | 19.82 | 20.31 |
| 外部写回 | 533376 | 1.874850 | 50.62 | 65.90 | 77528 | 0.734124 | 19.82 | 25.80 |

Verilator 短测分别退休 250881 和 36213 条指令。IRQ 跑分时中断输入为低。分数由周期折算，未达到正式 CoreMark 的 10 秒要求。三种配置的周期数、退休数和 EX 有效周期与对应的实验数据一致。

Icarus 运行 V7.0.0 生成的 RTL，默认、IRQ、外部写回分别通过 17、18、15 项定向测试。默认和 IRQ 各检查 112640 次 RF 写回和 36736 个额外 EX 周期。三种配置还各通过两组 JTAG 集成测试，覆盖程序装载与读回、边界地址、延迟应答及被拒绝扫描帧。此次验证限于以上配置，未做 SDF 回标。

## 复现

工具见[环境记录](environment.md)。在检出的 V7.0.0 工作树根目录运行，构建脚本会拒绝覆盖已有的 impl 目录。测试脚本复用 V5.0.30 的串行流水测试集，版本参数选择 V7.0.0 的 RTL 和独立仿真目录。

```powershell
$env:OSS_CAD_SUITE = "$env:LOCALAPPDATA/oss-cad-suite"
$env:GOWIN_IDE = 'C:/Gowin/Gowin_V1.9.11.03_Education_x64/IDE'
foreach ($mode in 1,0) {
    foreach ($irq in 0,1) {
        if (!$mode -and $irq) { continue }
        ./script/release_fazy/build.ps1 -Version 7.0.0 -DspOutputReg $mode -InterruptEnable $irq
        python -B script/release_fazy/test_dsp.py --version 7.0.0 --dsp-output-reg $mode --interrupt-enable $irq
        $name = if ($mode) { 'v700_socdsp0' } else { 'v700_ext_socdsp0' }
        if ($irq) { $name += '_irq' }
        python -B script/release_fazy/benchmark.py "build/${name}_soc"
    }
}
```

JTAG 测试沿用[实验报告中的命令](experiments/fazy-v5030-mux.md#复现)，将构建路径中的 `v5030_` 换为 `v700_`。

## 本地交付件

2026-12-27，基于 `atto` 工作树的 V7.0.0 构建，源码和验证记录见 `f1ed01d1`。完成上述默认和 IRQ 构建后执行以下命令。打包脚本拒绝覆盖已有目录，重复打包时用 `--output` 指定新目录。

```powershell
python -B script/release_fazy/package_atto.py
```

默认工程在 `dist/V7.0.0/`，IRQ 工程在其 `irq/` 子目录。`release/` 下有两套独立 ZIP、两份同名 FS 和 `SHA256SUMS.txt`。外部写回版仅用于验证。工程和压缩包保存在本地。解压单个 ZIP 后，在其目录执行 `gw_sh.exe build_gowin.tcl` 即可复建。两个工程的文件名不同，Gowin 均将复建位流命名为 `impl/pnr/AttoV7.fs`，请分目录使用。

本次从 Scala 重新生成的两套 Verilog 和 RF 初始化文件均与正式构建逐字节一致。两份交付位流的 SHA-256 与[版本记录](atto_reports/v700.json)一致。两套 ZIP 解压后各校验 22 项、检查 7 个工程引用，再用 Gowin Education 1.9.11.03 独立复建。默认和 IRQ 的 Fmax 分别为 28.084、27.668 MHz，建立和保持均无违规。复建位流仅 `//Created Time:` 注释不同。同一批输入在本机重复打包，全部 51 个文件逐字节一致。

随包工具用 USER1 在 CPU 保持复位时读取数据 RAM `0x2000` 处的基准结果，具体命令见包内 README。未进行实板操作。
