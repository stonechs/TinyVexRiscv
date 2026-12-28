# Fazy V5.0.32　双 MULTALU36X18 乘移通路

2026-12-27，本地 `fazy` 分支从 `fcfc6ed6` 合入[实验三](fazy_quad18.md)的提交 `9ab2791c`。基线为 [V5.0.31](fazy_v5.0.31.md)。本次未上板、未发布。

## 实现

默认版与 IRQ 版把原来的 MULT36X36 换成两个并行的 MULTALU36X18。B 的低 16 位 BL 零扩展，高 16 位 BH 按指令扩展。A 保留 SLT/SLTU 在第 32 位注入比较结果的逻辑。两个乘积均在 EX 结束时捕获，MEM 停顿时由同一使能保持。

```text
T = A × BL
U = A × BH + (T >>> 16)
低字 = {U[15:0], T[15:0]}
高字 = U[47:16]
```

低半乘积使用 OUT_REG，高半乘积使用 PIPE_REG。MEM 前半拍由高半宏的 ALU 加上 T 算术右移 16 位的值。部分积固定对齐，保留 1 位 lowReg 和写回选字逻辑。EX/MEM 仍可重叠，RAW 互锁和加载扩展不变。外部写回配置沿用原实现。

构建脚本为两套内部写回工程的 CST 写入 INS_LOC，lower 和 upper 分别使用 DSP_R19[3][A]、DSP_R19[3][B]。这两个 Macro 占用同一个 DSP Block，Gowin 报告记为 DSP 2/8。选择该位置依据实验三的四组同址测试。实验三自动放置的 31.156 MHz 未作为本版指标。

## 资源与时序

器件 GW1NSR-LV4CQN48PC6/I5，Gowin Education 1.9.11.03，布局、布线选项均为 2。CPU 取综合报告 system_cpu 子树，整机取布局布线报告。三套配置均使用 8 个 BSRAM、2 个 DSP Macro。SocDsp=0、TimerBits=32、BoundsCheck=0。

| 版本及配置 | CPU LUT / ALU / FF | 整机 LUT / ALU / FF | CLS | Fmax MHz | Setup / Hold ns |
|---|---:|---:|---:|---:|---:|
| 5.0.31 默认 | 280 / 43 / 66 | 483 / 79 / 196 | 414 | 29.048 | 2.612 / 0.563 |
| 5.0.32 默认 | 280 / 43 / 66 | 483 / 79 / 196 | 416 | 30.904 | 4.679 / 0.411 |
| 5.0.31 IRQ | 315 / 43 / 80 | 524 / 79 / 212 | 447 | 29.849 | 3.535 / 0.709 |
| 5.0.32 IRQ | 315 / 43 / 80 | 524 / 79 / 212 | 443 | 30.844 | 4.616 / 0.558 |
| 两版外部写回 | 395 / 43 / 97 | 607 / 79 / 227 | 431 | 32.048 | 5.835 / 0.708 |

默认版与 IRQ 版各用 152 个 MUX2_LUT5 和 24 个 MUX2_LUT6，外部写回版分别为 48 和 0。三套均满足 27 MHz，最紧建立路径均从 FazyPipeline_saved 到指令 RAM。相对 V5.0.31，默认版多 2 CLS，IRQ 版少 4 CLS。频率来自单次静态时序分析，未做多种子统计或 SDF 回标。

默认版的生成 RTL、RF 初值、固件和板级输入与实验三同位置工程一致，CST 的换行格式有差异。位流仅生成时间注释不同。外部写回版的生成 RTL 和 RF 初值与 V5.0.31 逐字节一致。

## 验证

三套配置共通过 49 项 Icarus 定向回归。默认版 17 项，IRQ 版 18 项，外部写回版 14 项。默认和 IRQ 版各完成 107520 次 DSP 时钟与使能检查、2048 次边界乘法及停顿检查。各配置都通过 208 次延迟加载和符号扩展检查。

| 配置 | CoreMark/MHz | 27 MHz 折算 CoreMark | Fmax 折算 CoreMark | DMIPS/MHz | 27 MHz 折算 DMIPS | Fmax 折算 DMIPS |
|---|---:|---:|---:|---:|---:|---:|
| 默认 | 2.898064 | 78.25 | 89.56 | 1.190296 | 32.14 | 36.78 |
| IRQ | 2.898064 | 78.25 | 89.39 | 1.190296 | 32.14 | 36.71 |
| 外部写回 | 2.898064 | 78.25 | 92.88 | 1.190296 | 32.14 | 38.15 |

三套 Verilator 仿真与 V5.0.31 对应配置的计数逐项相同。CoreMark 为 345058 周期，退休 250881 条指令，RAW 停顿 62563 周期，其中 DSP RAW 8181 周期。Dhrystone 100 次为 47816 周期，退休 36213 条指令，RAW 停顿 6501 周期，其中 DSP RAW 200 周期。IRQ 版跑分时中断输入拉低。均为仿真短测，CoreMark 未达到正式计分的 10 秒要求。

[三套构建数据、跑分计数和位流 SHA-256](fazy_reports/v5032.json)

## 复现

在本版本工作树的空输出目录构建。工具链见[环境记录](environment.md)，使用 JDK 17、sbt 1.6.0、SpinalHDL 1.13.0、OSS CAD Suite 和 Gowin 的 gw1n 仿真模型。

```powershell
$env:OSS_CAD_SUITE="$env:LOCALAPPDATA/oss-cad-suite"
$env:GOWIN_IDE='C:/Gowin/Gowin_V1.9.11.03_Education_x64/IDE'
foreach ($mode in 1,0) {
    foreach ($irq in 0,1) {
        if (!$mode -and $irq) { continue }
        ./script/release_fazy/build.ps1 -Version 5.0.32 -DspOutputReg $mode -InterruptEnable $irq
        python -B script/release_fazy/test_dsp.py --version 5.0.32 --dsp-output-reg $mode --interrupt-enable $irq
        $name = if ($mode) { 'v5032_socdsp0' } else { 'v5032_ext_socdsp0' }
        if ($irq) { $name += '_irq' }
        python -B script/release_fazy/benchmark.py "build/${name}_soc"
    }
}
```
