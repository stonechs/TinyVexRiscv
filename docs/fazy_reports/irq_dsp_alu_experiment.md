# Fazy IRQ 复用 DSP 加法器实验

2026-12-28，基线 fazy V5.0.35，提交 161dcb62。实验分支 exp/fazy-irq-dsp-alu-20261228。

## 方法

IRQ 保留原有 EX PC 保存方式，开启 DSP 内部加法器路径。IRQ 取指保留原有 MUX 结构。默认无中断配置保持原有路径。

首次综合检查出现 CK3001，专用 MUX 输入连接到 LUT。禁用 IRQ 的取指专用 MUX 合并后综合和布线通过。

## 实测

GW1NSR-LV4CQN48PC6/I5，Gowin Education 1.9.11.03，27 MHz，布局和布线选项 2。CPU 资源来自综合 XML 的 system_cpu，整机资源和 CLS 来自布线报告，Fmax 来自布线静态时序报告。

| 配置 | CPU LUT / ALU / FF | 整机 LUT / ALU / FF | CLS | Fmax MHz | Setup / Hold ns |
|---|---|---|---:|---:|---|
| V5.0.35 IRQ | 316 / 43 / 80 | 514 / 79 / 212 | 441 | 30.309 | 4.044 / 0.708 |
| IRQ 共享加法实验 | 333 / 11 / 79 | 531 / 45 / 211 | 446 | 27.707 | 0.945 / 0.709 |

两版均使用 2 个 DSP 宏和 8 个 BSRAM。实验增加 17 LUT、5 CLS，减少 34 个整机 ALU。单次布线满足 27 MHz，Fmax 下降 2.602 MHz。

## 验证

23 组定向仿真通过，包括 100 次 IRQ 请求、中断返回、复位、共享加法、访存地址和流水停顿。CoreMark 短测 345058 拍，Dhrystone 100 次 47816 拍，与基线一致。跑分期间 IRQ 保持低电平。默认配置生成的 MuraxJtag.v 与基线逐字节一致。未上板。

```powershell
./script/release_fazy/build.ps1 -Version 5.0.35 -InterruptEnable 1
python -B script/release_fazy/test_dsp.py --version 5.0.35 --dsp-output-reg 1 --interrupt-enable 1
python -B script/release_fazy/benchmark.py build/v5035_socdsp0_irq_soc
```

默认配置的 RTL 使用 script/release_v4844/generate.ps1 生成后与基线比较。工具路径见 environment.md。实验保留在独立工作树，尚未合入 fazy。
