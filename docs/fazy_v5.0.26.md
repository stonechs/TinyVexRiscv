# fazy V5.0.26 PC 选择映射优化

基于 V5.0.25。`InterruptEnable` 仍默认关闭。仅在开启时，将 IRQ 跳转与正常取指 PC 的逐位选择显式映射至 `MUX2_LUT5`，保留中断接收、MRET、暂停和重定向控制。IRQ 开启配置通过 level、取指停顿、持续电平及停顿下重入四种定向仿真。

## 资源与性能

|中断|CPU LUT/FF/ALU|整机 LUT/FF/ALU|CLS|DSP/BSRAM|Fmax|Setup/Hold ns|CoreMark/MHz|DMIPS/MHz|
|---|---|---|---:|---|---:|---|---:|---:|
|关|306/66/43|509/196/79|401|2/8|31.562 MHz|2.873/0.558|2.898064|1.190296|
|开|344/80/43|549/212/79|438|2/8|30.061 MHz|3.771/0.558|2.898064|1.190296|

与 V5.0.25 IRQ 开启版比，CPU 减少 27 LUT，整机减少 31 LUT，CLS 减少 2，FF 和 ALU 不变。Fmax 提高 1.901 MHz。控制逻辑保持不变，改善来自 FPGA mux 原语映射。两种配置的 CoreMark 均为 345058 周期，Dhrystone 100 次均为 47816 周期。开启时按 Fmax 折算为 87.12 CoreMark、35.78 DMIPS。

## 构建与交付

```powershell
./script/release_fazy/build.ps1 -Version 5.0.26
./script/release_fazy/build.ps1 -Version 5.0.26 -InterruptEnable 1
python -B script/release_fazy/test_dsp.py --version 5.0.26
python -B script/release_fazy/test_dsp.py --version 5.0.26 --interrupt-enable 1
```

正式位流及 Gowin 工程位于 `dist/V5.0.26` 和 `dist/V5.0.26/irq`。两套工程均独立复建，位流仅生成时间注释不同。资源、时序及位流哈希见 [V5.0.26 数据](fazy_reports/v5026.json)。[独立回归](fazy_reports/v5026_regression.md) 100/100 通过，两个正式测试入口也均通过。未进行实板验证，代码覆盖率未采集。
