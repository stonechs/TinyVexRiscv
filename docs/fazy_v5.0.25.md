# fazy V5.0.25 中断编译开关

基于 V5.0.24。新增 `InterruptEnable`，默认 0。关闭时不生成 IRQ 输入、同步器、EPC、处理中标志、MRET 逻辑和额外的 PC 选择，板级工程也移除 `irq_pin` 及其约束。GPIO 输入读值为 0。设为 1 时保留 V5.0.24 的单源电平中断，入口 0x20，使用 MRET 返回。

## 构建

```powershell
./script/release_fazy/build.ps1 -Version 5.0.25
./script/release_fazy/build.ps1 -Version 5.0.25 -InterruptEnable 1
python -B script/release_fazy/test_dsp.py --version 5.0.25
python -B script/release_fazy/test_dsp.py --version 5.0.25 --interrupt-enable 1
```

开关在 RTL 生成时生效，需重新生成完整工程。默认 SocDsp=0、DspOutputReg=1、BoundsCheck=0。开启时板级 IRQ 使用脚 23、LVCMOS18，连接前核对板卡走线和电压。短脉冲可能丢失，外部源应保持电平至接收。未实现通用 CSR、优先级或嵌套中断。

## 实测资源

CPU 为综合层级统计，整机为布线报告。资源按 LUT / FF / ALU 排列。Fmax 为单次布线静态时序结果，器件 GW1NSR-LV4CQN48PC6/I5。

|中断|CPU|整机|CLS|DSP/BSRAM|Fmax MHz|Setup/Hold ns|CoreMark/MHz|DMIPS/MHz|
|---|---|---|---:|---|---:|---|---:|---:|
|关|306/66/43|509/196/79|401|2/8|31.562|2.873/0.558|2.898064|1.190296|
|开|371/80/43|580/212/79|440|2/8|28.160|1.006/0.558|2.898064|1.190296|

开启后 CPU 增加 65 LUT、14 FF，整机增加 71 LUT、16 FF。CPU 本体直接归属 LUT 从 263 增至 324，乘法单元周边从 43 增至 47。CPU 直接归属 FF 增加 12，符合对齐后 11 位 EPC 和处理中标志的开销，另有 2 FF 用于 IRQ 同步。整机 GPIO 输入同步另增加 2 FF。MRET 全指令匹配、跳转仲裁、取指校正和 PC 选择均会改变组合映射。层级统计无法精确分离各条路径的 LUT，需进一步进行网表逻辑锥分析才能归因。ALU 原语数保持不变。

两种配置无中断运行时 CoreMark 均为 345058 周期，Dhrystone 100 次均为 47816 周期。按 Fmax 折算，关闭时为 91.47 CoreMark、37.57 DMIPS，开启时为 81.61 CoreMark、33.52 DMIPS。数据见 [资源与位流哈希](fazy_reports/v5025.json)。

## 验证与交付

[独立回归](fazy_reports/v5025_regression.md) 共 90 项通过，失败和跳过均为 0。包含两种配置的单元、集成、板级仿真、静态检查、开关隔离和 IRQ 定向测试。两套交付工程位于 `dist/V5.0.25` 和 `dist/V5.0.25/irq`，均独立复建，位流仅生成时间注释不同。未采集代码覆盖率，尚未实板验证。
