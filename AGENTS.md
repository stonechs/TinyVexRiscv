# 项目工作约定

- 后续开发直接在正式 `area` 分支进行。用户明确要求隔离实验时再创建实验分支。
- 实验版本及其构建、仿真产物统一放在 `experiments` 下，每项实验使用独立子目录。正式构建留在 `build/`。
- 保留任务开始前的修改和未跟踪文件，验证通过后仅提交本任务文件。
- FPGA 修改分别验证构建、布线和适用仿真。未经明确要求不推送远程。

- 每轮资源优化默认将验证通过的推荐方案合入 area，递增补丁版本号，更新构建入口、报告和版本标签。用户指定其他方案时按指定方案执行。

- 从 V4.8.38 起，Dhrystone 只运行 100 次，记录短测周期、退休指令和 DMIPS/MHz。保留旧版长测记录，不填充未测的 50000 次数据。CoreMark 同时报每 MHz 分数、全局 Fmax 折算总分和时序支持时的 27 MHz 总分。

## fazy 分支

`fazy` 以最小 FPGA 面积为首要目标，性能权重低于 `area`。允许在保持功能正确的前提下以性能换取面积，记录资源、性能及时序变化。V5 系列是 `fazy` 分支的发布版本，优化结果保留在 `fazy`。用户明确要求时才合入 `area`。


## GitHub 发布关系

- `fazy` 跟踪 `vexriscv/fazy`，远端为 https://github.com/stonechs/VexRiscv.git。
- V5.0.x 使用 `fazy-v5.0.x` 标签和同名 GitHub Release，发布到 `stonechs/VexRiscv`。交付默认及 IRQ 工程、位流和 SHA256 校验文件。
- `origin` 保留原有 murax_tangnano4k 地址。发布 V5 时明确使用 `vexriscv` 远端。
- 用户已授权当前 V5 发布流程。后续按用户当次发布要求执行，常规本地优化无需重复询问远端地址或分支。
- V5.0.29 已发布，代码提交 `77683b7a`，标签 `fazy-v5.0.29`。Release 见 https://github.com/stonechs/VexRiscv/releases/tag/fazy-v5.0.29。


## asic 分支

- V6.0.0 为无乘法、无 DSP、逐位移位基线。
- 后续报告同时列出 CPU 和整机的 LUT、FF、ALU、DSP、BSRAM。整机另列 CLS、Fmax 和跑分。
- 先优化 FPGA 逻辑并验证布线、仿真和跑分，再对选定的同一份 RTL 做 ASIC 评估。CoreMark 只报 Zmmul `-O3`。
- CPU 和整机的标准单元面积只报等效门数（GE），与上一版同配置对比。Nangate45 以 NAND2_X1 为基准，SAED32 RVT SS 以 NAND2X0_RVT 为基准。分别报告寄存器堆单列和映射为标准单元两种结果，注明未计入的硬宏。方法见 docs/asic_nangate45.md 和 docs/asic_saed32.md。
- SAED32 同时评估 CPU 和整机的面积与时序。普通版本只跑默认配置。用户明确要求时加 `-EPost`，正式 release 加 `-Release`（或用 `package_rvc.py --release`），对同一输入同时报告默认和 E_post 的 GE、时序估算及差异。保留默认基线，注明寄存器堆和布线前估算假设。见 docs/asic_reports/asic_v6.1.8_timing.md。
- 基线构建和 FF 归属见 README.md 与 docs/asic_baseline.md。
- Nangate45 分层 RTL / C2 默认使用自动修复后的 GE。RF 单列和展开均报告 CPU、整机。已配置 OpenSTA 时默认运行 0.50 ns 阵列预算加 SRAM 输出驱动，按需用 `--sram-sweep` 评估阵列。修复前对照用 `--no-repair`，详见 docs/asic_nangate45.md。
- FPGA 板级流程在 `script/fpga/`，标准单元评估在 `script/asic/`。工艺库放在 `third_party/asic/<tech>/`。只随仓库提供已核对来源和许可的 Nangate45 及 SKY130 HD 文件。SAED32 必须保持本地，禁止提交。
