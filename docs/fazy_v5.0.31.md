# Fazy V5.0.31　恢复 EX/MEM 流水并精简加载写回

2026-12-27。以 [V5.0.29](fazy_v5.0.29.md) 为性能和资源基线。使用目录整理后的 `9cd70778` 重建，默认配置的资源、时序与 V5.0.29 报告吻合。正式分支用提交 `9648c258` 恢复了相同的 src 树，保留现有目录、工具链支持和历史验证记录。V5.0.30 保留在原标签，未改动 Atto。V5.0.31 仅在本地验证。

## 资源与时序

| 版本及配置 | CPU LUT / ALU / FF | 整机 LUT / ALU / FF | CLS | Fmax MHz | Setup / Hold ns |
|---|---:|---:|---:|---:|---:|
| 5.0.29 默认 | 290 / 43 / 66 | 501 / 79 / 196 | 399 | 30.878 | 4.652 / 0.565 |
| 5.0.31 默认 | 280 / 43 / 66 | 483 / 79 / 196 | 414 | 29.048 | 2.612 / 0.563 |
| 5.0.29 IRQ | 334 / 43 / 80 | 541 / 79 / 212 | 430 | 29.605 | 2.096 / 0.587 |
| 5.0.31 IRQ | 315 / 43 / 80 | 524 / 79 / 212 | 447 | 29.849 | 3.535 / 0.709 |
| 5.0.29 和 5.0.31 外部写回 | 395 / 43 / 97 | 607 / 79 / 227 | 431 | 32.048 | 5.835 / 0.708 |

CPU 取 Gowin 综合报告的 system_cpu 子树，整机取布局布线报告。器件 GW1NSR-LV4CQN48PC6/I5，Gowin Education 1.9.11.03，布局和布线选项均为 2。三套均使用 2 DSP、8 BSRAM，SocDsp=0、TimerBits=32、BoundsCheck=0。默认和 IRQ 使用 DSP 内部写回，MUX2_LUT5 和 MUX2_LUT6 分别为 152 和 24。默认相对基线增加 17 和 1 个专用选择器，整机少 18 LUT（3.59%），多 15 CLS。CPU 层次少 10 LUT，其余差异来自综合映射，未裁剪外设。

默认版 Fmax 降低 5.93%，最小建立余量路径从 EX 指令寄存器 FazyPipeline_saved 到指令 RAM 地址口。27 MHz 下三套均满足时序。默认版以相同 RTL 另试布局/布线 1/1、1/2、2/1，均为 483 LUT、414 CLS，Fmax 依次为 28.861、29.048、28.861 MHz。

## 实现与筛选

保留 EX 与 MEM 重叠、独立分支加法器、两路 RAW 比较、命中后暂停与重读 RF、MULT36X36 乘移通路。相对 V5.0.29 的硬件改动只涉及 FazyDatapath.scala 的加载写回。

- 低 8 位用专用选择器把普通结果和四个字节合并。LB/LBU 已选好的第 7 位直接提供字节符号。低字节不受符号填充影响，避免组合反馈。LH 从地址选中的半字读出符号，LBU/LHU 仍清零扩展。
- 第 8 至 15 位用两级专用选择器选取半字高字节或普通结果。外部 FF 写回保留原数据路径。

| 默认版筛选项 | CPU LUT | 整机 LUT | CLS | Fmax MHz |
|---|---:|---:|---:|---:|
| 原流水线 base | 290 | 501 | 399 | 30.878 |
| 仅改半字高字节 upper | 288 | 494 | 408 | 29.607 |
| 两个半字并行算符号 lane | 283 | 490 | 422 | 30.055 |
| lane 加前缀取负和提前译码 prefix | 288 | 493 | 421 | 30.911 |
| 复用字节符号 sign，采用 | 280 | 483 | 414 | 29.048 |
| 另复用半字符号选择器 share | 280 | 485 | 417 | 29.792 |
| sign 加前缀取负 opt | 280 | 487 | 412 | 29.530 |

## 跑分与验证

| 版本及配置 | CoreMark/MHz | CM @27 | CM @Fmax | DMIPS/MHz | DMIPS @27 | DMIPS @Fmax |
|---|---:|---:|---:|---:|---:|---:|
| 5.0.29 默认 | 2.898064 | 78.25 | 89.49 | 1.190296 | 32.14 | 36.75 |
| 5.0.31 默认 | 2.898064 | 78.25 | 84.18 | 1.190296 | 32.14 | 34.58 |
| 5.0.31 IRQ | 2.898064 | 78.25 | 86.50 | 1.190296 | 32.14 | 35.53 |
| 5.0.31 外部写回 | 2.898064 | 78.25 | 92.88 | 1.190296 | 32.14 | 38.15 |

三套 Verilator 结果分别与 V5.0.29 对应配置逐项相同。CoreMark 345058 拍、退休 250881 条、RAW 62563 拍，其中 DSP RAW 8181 拍。Dhrystone 100 次为 47816 拍、退休 36213 条、RAW 6501 拍，其中 DSP RAW 200 拍。中断版跑分时 IRQ 为低。以上是仿真短测和按频率折算的分数，CoreMark 未达到正式计分的 10 秒要求。

默认、IRQ、外部写回分别通过 16、17、14 项 Icarus 回归，包含每套 208 组延迟加载与符号位组合。默认及 IRQ 各通过 107520 项 DSP 时钟和使能检查。Yosys 对重建基线和两个 DSP 内部写回配置的生成 RTL 提取组合逻辑，以 MEM 指令、返回数据、加载标志、DSP 输出及高低字选择寄存器为输入，验证 32 位 RF 写回数据等价。检查仅覆盖该组合逻辑。默认复建位流与 sign 筛选版去掉生成时间后相同。未上板、未做 SDF 回标。

[构建数据、计数器与位流 SHA-256](fazy_reports/v5031.json)

## 复现

工具见[环境记录](environment.md)。在对应提交的空构建目录运行。版本号选择输出路径，V5.0.31 复用 V5.0.29 流水线用例并增加延迟加载测试。

```powershell
$env:OSS_CAD_SUITE = "$env:LOCALAPPDATA/oss-cad-suite"
$env:GOWIN_IDE = 'C:/Gowin/Gowin_V1.9.11.03_Education_x64/IDE'
foreach ($mode in 1,0) {
    foreach ($irq in 0,1) {
        if (!$mode -and $irq) { continue }
        ./script/release_fazy/build.ps1 -Version 5.0.31 -DspOutputReg $mode -InterruptEnable $irq
        python -B script/release_fazy/test_dsp.py --version 5.0.31 --dsp-output-reg $mode --interrupt-enable $irq
        $name = if ($mode) { 'v5031_socdsp0' } else { 'v5031_ext_socdsp0' }
        if ($irq) { $name += '_irq' }
        python -B script/release_fazy/benchmark.py "build/${name}_soc"
    }
}
```

### 2026-12-27 本机工作树与迁移验证

正式分支 `fazy` 的 V5.0.31 代码提交为 `4d569bea`。三套工程及对应的仿真目录均已从 C 盘迁回 `D:/2026work/Vex/fazy_worktree/build/v5031_*`，不再使用目录联接。

实验分支 `exp/fazy-v5029-fast` 位于 `D:/CodexWork/Vex/experiments/fazy-fast-storage/fazy-v5029-fast/`，已用 `git worktree repair` 更新登记。原始筛选时，正式工作树的测试脚本通过 `--rtl` 指定实验目录中的 `MuraxJtag.v`，基准脚本读取同一配置。基线和各筛选方案保留在实验工作树的 `build/` 下，组合验证文件在 `verify_load/` 中。

迁移前后核对了 4,943 个文件的 SHA-256 和目录结构。随后分别更新正式和实验目录中 38 个综合、布线及编译依赖文件的绝对路径，并复核其余文件未变。三份位流的 SHA-256 与 [V5.0.31 记录](fazy_reports/v5031.json) 一致。在 D 盘重跑已有仿真镜像，默认、IRQ、外部写回配置分别通过 16、17、14 项。三套配置的 CoreMark 和 Dhrystone 100 次循环分别为 345,058 和 47,816 周期，均与原记录一致。本次迁移未重新综合、布线或上板。
