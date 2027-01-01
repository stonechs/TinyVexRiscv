# AsicNano V6.1.4 · 实验性 Yosys FPGA 输出

2026-12-31，基于 AsicNano `4972e565`，验证工作树 `exp/asic613-pr1-oss`。感谢 [@tansiret](https://github.com/tansiret) 在 [PR #1](https://github.com/stonechs/TinyVexRiscv/pull/1)（`a62f8b3a`）中提供 V4.8.44 的开源构建命令和专用 TAP 接法。本版将这两项适配到当前板级顶层，未导入旧版交付目录或预生成网表。

**验收范围为 FPGA 综合输出、复位与 JTAG 功能、时序失败处理及原 Gowin 回归。** nextpnr 对两种配置的 27 MHz 时序均报错。开源流程仍为实验功能，不提供可上板的 OSS 位流。默认工具链仍为 Gowin，未对实板进行操作。

## 使用

在空输出目录下从仓库根目录运行。环境见[工具链记录](../environment.md)。设备为 GW1NSR-LV4CQN48PC6/I5，PC13，关闭中断。开源流程不调用 Gowin，单独运行 Icarus 仿真时才需要 Gowin 原语模型。

```powershell
./script/fpga/build.ps1 -OssCad
./script/fpga/build.ps1 -OssCad -CompressedEnable
```

输出位于 `build/asic_v614_oss_synth` 和 `build/asic_v614_oss_rvc_synth`。每个目录下 `raw/` 存放 Scala 生成的分层 RTL 和初始化文件，`fpga/` 中的 `synth.json` 可交给 nextpnr，`gate.v` 是由该 JSON 导出的原语网表。仿真需要配套的 `gw_jtag.v` 与原语库。开源 RVC 从 C2 开始，不需要先生成专供 Gowin 使用的 D6。两版的分层 RTL 都与相应 Gowin 构建中的 `MuraxJtag.v` 逐字节相同。

```powershell
./script/fpga/build.ps1 -OssCad -OssRoute
./script/fpga/build.ps1 -OssCad -OssRoute -CompressedEnable
```

布线单独生成到相应的 `_pnr/fpga` 目录。这两个命令在本版均因未满足 27 MHz 而返回错误。查看 `pnr.log`、`pnr.json` 和 `report.json`。未使用 `--timing-allow-fail`。只有通过时序检查才会打包 `AsicNano.fs`。已验证严格模式未生成位流，额外的诊断模式只写 `TIMING_FAILED.fs` 并保持失败状态。重复输出目录、非 PC13、中断、旧 E 配置及单独使用 `-OssRoute` 均会被拒绝。

## 设计与测量

- [板级顶层](../../src/board/tangnano4k/rtl/top.v) 将外部异步复位和同步 PLL 失锁判断分开，沿用原 ASIC 面积脚本的语义。两条流程都在锁定后两拍释放复位。`OSS_CAD` 仅切换 JTAG PAD 连接，Gowin 的端口与 SDC 保留。
- [FPGA 脚本](../../script/fpga/oss_board.py) 通过 [techmap](../../script/fpga/oss_mux.v) 将显式宽 MUX 还原为二选一函数，再执行 `synth_gowin -nolutram -nowidelut`。原 PR 命令直接用于当前 RVC 设计时，nextpnr 在 `pack_luts.cc:127` 发生聚类断言。新流程能完成布线，检查 TAP 位置、内部连接和 RAM 数量。
- 两份布线结果均将专用 TAP 绑定到 `X0Y0/GW_JTAG`。两个时钟均保留，PLL 输出经 LUT1 反相给 IRAM。nextpnr 报告主时钟部分走专用全局资源。仅沿用 IO 约束，未转用 Gowin 的物理约束和时序例外。没有将违例认定为假路径。

各格为 CPU / 整机。开源 CPU 仅按 `murax.system_cpu.` 实例名前缀估计，整机统计单元总数。Gowin 采用项目原口径。两套流程的映射和时序模型不同。全部配置均为 0 / 0 DSP，2 / 8 BSRAM。开源版禁用宽 LUT 映射，不提供 Gowin CLS 数。

| 阶段 | LUT | FF | ALU | 专用 MUX | LUT+ALU+MUX | CLS |
|---|---:|---:|---:|---:|---:|---:|
| 默认 Yosys 综合 | 458 / 678 | 52 / 175 | 37 / 81 | 0 / 0 | 495 / 759 | — |
| 默认 nextpnr 布线 | 462 / 708 | 52 / 175 | 40 / 88 | 0 / 0 | 502 / 796 | — |
| RVC Yosys 综合 | 626 / 854 | 52 / 176 | 37 / 92 | 0 / 0 | 663 / 946 | — |
| RVC nextpnr 布线 | 628 / 878 | 52 / 176 | 40 / 100 | 0 / 0 | 668 / 978 | — |
| 默认 Gowin 布线 | 303 / 516 | 49 / 177 | 32 / 67 | 98 / 122 | 433 / 705 | 186 / 328 |
| RVC D6 Gowin 布线 | 441 / 671 | 50 / 178 | 32 / 67 | 99 / 123 | 572 / 861 | 275 / 425 |

| 方案 | 主时钟报告 MHz | 时序检查 | 结果 |
|---|---:|---|---|
| 默认 nextpnr | 18.687 | 27 MHz | 2 组频率错误，报告列出 10 条保持违例，最差 −1.70 ns |
| RVC nextpnr | 10.500 | 27 MHz | 6 组频率错误，报告列出 10 条保持违例，最差 −1.93 ns |
| 默认 Gowin | 26.382 | 25.62 MHz | 建立与保持均通过 |
| RVC D6 Gowin | 18.420 | 16 MHz | 建立与保持均通过，读地址预算 20 ns，余量 +0.476 ns |

默认版的保持违例包括 IRAM 数据、IRAM 复位和寄存器堆写数据，RVC 版列出的 10 条都从加载器写数据到 IRAM DI。主时钟报告值不能作为安全上板频率。两套 Gowin 构建的资源和 Fmax 均与 V6.1.3 一致。板载 PLL 仍为 27 MHz。

## 回归

```powershell
$prim = 'C:/Gowin/Gowin_V1.9.11.03_Education_x64/IDE/simlib/gw1n/prim_sim.v'
python -B script/fpga/oss_board.py build/asic_v614_oss_synth/raw build/check-base --sim $prim
python -B script/fpga/oss_board.py build/asic_v614_oss_rvc_synth/raw build/check-rvc --sim $prim
```

本次在两条仿真命令上另加 `--route --diagnostic` 验证失败处理。两次均在仿真通过后因时序返回 2。两组重新生成的 `gate.v`、`synth.json` 与综合入口输出逐字节一致。[板级仿真](../../tests/asic/oss_board_tb.v) 对 Gowin 顶层 RTL、开源顶层 RTL、Yosys 综合网表分别运行，共 6 组通过。仅驱动 PLL 和 TAP 硬宏输出，检查 USER1 写入程序、CPU 执行、暂停后读回地址 0x2004 的值 123 以及 USER2 状态。两种 RTL 另测外部异步复位、PLL 失锁和重新锁定，不覆盖硬宏内部与引脚电气行为。

```powershell
./script/fpga/build.ps1
./script/fpga/build.ps1 -CompressedEnable
./script/fpga/firmware.ps1 -CoreMarkO3
./script/fpga/firmware.ps1 -CompressedEnable -CoreMarkO3
python -B script/fpga/benchmark.py build/asic_v614_soc --coremark-o3
python -B script/fpga/benchmark.py build/asic_v614_rvc_d6_soc --coremark-o3
./script/fpga/test_rvc.ps1 -SkipIrq
python -B script/fpga/package_rvc.py
python -B tests/asic/rvc_d6_test.py
```

RVC 回归使用 [V6.1.0 的混合指令镜像](asic_v6.1.0_rvc.md)，本次复用同版 `build/isa/rtl/rvc/images.hex`，SHA-256 为 `4dfc258fbf9a34678b4a6b2368d851e2250a43a32c4ba7c2a7577ced43cf80cd`。

两项 RVC RTL 仿真和两项 Gowin 布线后仿真通过。两个配置分别重编固件，在对应分层 RTL 上测得相同的周期和退休数。CoreMark 为单次短测。未把跑分作为开源布线或实板验证结果。

| 固件 | 周期 | 退休指令 | 每 MHz | 默认按 26.382 MHz 折算 | D6 按 18.420 MHz 折算 |
|---|---:|---:|---:|---:|---:|
| CoreMark -O3 | 700598 | 250881 | 1.427352 | 37.656 | 26.292 |
| Dhrystone 100 次 | 73826 | 36213 | 0.770937 | 20.339 DMIPS | 14.201 DMIPS |

Nangate45 复算采用默认分层 RTL 和 RVC 最终 D6。单列寄存器堆时 CPU / 整机分别为 1635 / 3236 GE 和 2074 / 3732 GE。展开后分别为 15300 / 16902 GE 和 15453 / 17111 GE。均不含 6 个 SP、专用 JTAG 和 PLL 硬宏。没有用 OSS 的 LUT 数换算 GE。

[交付包校验清单](../../dist/V6.1.4/SHA256SUMS.txt)和包内文件均已核验。解压后的 C2、C4、D2 仿真通过，Gowin 工程独立重建后的布线网表去除时间戳后与原构建一致。
