# Fazy IRQ 借用无中断版的 PC 和取指优化

2026-12-28，基线为 V5.0.35（161dcb62）。实验保留在 exp/fazy-irq-dsp-alu-20261228。

## 结果

IRQ 使用一个奇偶位重建 EX PC，复用无中断版的取指 MUX 组合。保留独立加法器可以减少选择逻辑。DSP 加法复用方案也完成了布线和仿真。

| 配置 | CPU LUT / ALU / FF | 整机 LUT / ALU / FF | CLS | Fmax MHz | Setup / Hold ns |
|---|---|---|---:|---:|---|
| V5.0.35 IRQ | 316 / 43 / 80 | 514 / 79 / 212 | 441 | 30.309 | 4.044 / 0.708 |
| DSP 共享，原 EX PC | 333 / 11 / 79 | 531 / 45 / 211 | 446 | 27.707 | 0.945 / 0.709 |
| DSP 共享，压缩 PC 和取指 MUX | 341 / 11 / 69 | 538 / 45 / 201 | 447 | 28.190 | 1.564 / 0.567 |
| 独立加法，压缩 PC 和取指 MUX | 321 / 43 / 70 | 517 / 79 / 202 | 443 | 30.014 | 3.720 / 0.709 |

器件 GW1NSR-LV4CQN48PC6/I5，Gowin Education 1.9.11.03，27 MHz，布局和布线选项 2。CPU 数据来自综合 XML，整机资源和 CLS 来自布线报告，Fmax 来自静态时序。各版使用 2 个 DSP 宏、8 个 BSRAM。单次布线结果。

推荐独立加法和压缩 PC 的组合用于节省 FF，较基线减少 10 FF，增加 3 LUT 和 2 CLS。以 LUT 和 CLS 为首要目标时，保留原 IRQ 版仍有优势。

单独压缩 PC、保留原取指选择时整机 529 LUT、442 CLS、Fmax 29.378 MHz。将中断进入和返回分别编码到取指输出 LUT 的方案为 518 LUT、445 CLS、Fmax 29.428 MHz，未采用。

## 验证

推荐组合通过 22 组定向仿真，包括 EX PC 对照、停顿、跳转、访存、100 次 IRQ 和复位。额外通过取指停顿与保持电平测试。单拍脉冲测试超时，原 V5.0.35 IRQ 同样超时，现有接口要求中断保持至接收。

CoreMark 345058 拍，Dhrystone 100 次 47816 拍，IRQ 保持低电平，周期与基线一致。无 IRQ 默认 RTL 与基线逐字节一致。未上板。

```powershell
./script/release_fazy/build.ps1 -Version 5.0.35 -InterruptEnable 1
python -B script/release_fazy/test_dsp.py --version 5.0.35 --dsp-output-reg 1 --interrupt-enable 1
python -B script/release_fazy/benchmark.py build/v5035_socdsp0_irq_soc
```

正式 fazy 分支保持不变。实验未推送。
