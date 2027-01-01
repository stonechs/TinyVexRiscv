# AsicNano V6.1.5 F2 取指时序实验

2027-01-01 01:26（本机时间），实验分支 `exp/asic615-phase`，基于 AsicNano 的 `c092d9184ca75e5419d44ba8fe28c5bac8d9f6fe`。硬件来自 `asic-v6.1.5`，PC13，压缩指令开启，IRQ 关闭。Gowin Education 1.9.11.03，GW1NSR-LV4CQN48PC6/I5。

## 目的与边界

验证忽略指令输出至下次取指地址的建立检查后，整机时序是否仍受限。用 [实验脚本](script/asic/rvc_phase_sta.py) 从参考网表选择四块 IRAM 的 DO 和半字选择 PC[1]，只对这组起点到 IRAM AD 和 PC 基址 D 使用 `set_false_path -setup`。PC[1] 按完整位号匹配，不能误选 PC[10:12]。保留保持检查、PC 使能、RF 写回、上升沿到下降沿的 PC 计算以及原有执行阶段多周期约束。两份 RF 的十位 ADB 继续使用 20 ns 预算。取指有效到 RF 读使能及 EX 发射按半周期检查。

时序规则不依赖 LUT 或 MUX 编号。布线后复查两份 RF、IRAM、PC、状态寄存器和实际生效的约束。仅用于这一配置的诊断，假定被跳过的路径能在下次取指前稳定。实验没有验证它们的实际时序余量，也没有证明所有工作模式下都可豁免。请勿将本次 Fmax 用作无条件的板级频率保证。

## 固定布局测量

各行 CPU / 整机为 268 / 414 CLS、429 / 659 LUT、50 / 178 FF、32 / 67 ALU、99 / 123 MUX、560 / 849 LUT+ALU+MUX、2 / 8 BSRAM、0 / 0 DSP。CPU 包含 31 个共享位置。逻辑位置和 RAM 位置按正式版锁定，每次重布线。去掉注释后各版 VO 与正式版一致。原约束 16 MHz 重建的 SDF 去掉注释后也与正式版一致。

| 约束 | 目标 MHz | 整机 Fmax MHz | 首条建立裕量 ns | RF 20 ns 裕量 ns | 建立 / 保持违例端点 |
|---|---:|---:|---:|---:|---:|
| 原版 | 16 | 20.136 | +7.747 | +0.094 | 0 / 0 |
| 修改 | 16 | 20.558 | +6.929 | +0.207 | 0 / 0 |
| 修改 | 20 | 20.908 | +1.086 | +0.351 | 0 / 0 |
| 修改 | 21 | 21.288 | +0.322 | +0.618 | 0 / 0 |
| 修改 | 22 | 22.057 | +0.059 | +0.297 | 0 / 0 |
| 修改 | 23 | 22.615 | −0.369 | −0.204 | 4 / 0 |
| 修改 | 24 | 22.326 | −1.562 | +0.318 | 15 / 0 |
| 原版 | 25 | 21.440 | −5.853 | −0.057 | 57 / 0 |
| 修改 | 25 | 22.237 | −2.484 | −0.407 | 25 / 0 |

22 MHz 通过，23 至 25 MHz 未通过。修改后 22 MHz 和 25 MHz 的首条路径均从 state[5] 上升沿经乘数选位、upperFill、偏移选择和 ALU 到 IRAM bank 1 的 AD[11] 下降沿。前述互斥的偏移选择链仍在检查范围内。25 MHz 下 RF 读地址也有违例。布线随约束改变，不能将差异全部归于时序例外。未改 RTL 或 PLL，未重新跑固件、ASIC 面积或实板验证。

不锁定布局时，原约束 25 MHz 为 272 / 413 CLS，Fmax 18.856 MHz，55 个建立违例。修改后 25 MHz 为 267 / 413 CLS，20.231 MHz，42 个建立违例。修改后 16 MHz 为 274 / 419 CLS，18.382 MHz，0 个违例。三者保持违例均为零。

## 复现

在本实验工作树根目录运行，输入为正式版已有构建和 audit 目录。下列命令使用新的实验输出路径。对已有目录加 `--verify-only` 复查。`--probe` 允许记录超频组的负裕量，常规模式遇到违例会失败。

```powershell
$ref = '../../asic_worktree/build/asic_v615_rvc_f2_soc'
foreach ($mhz in 16,25) {
    python -B script/asic/rvc_phase_sta.py $ref build/fixedref$mhz --mhz $mhz --lock --probe
}
foreach ($mhz in 16,20,21,22,23,24,25) {
    python -B script/asic/rvc_phase_sta.py $ref build/fixedskip$mhz --mhz $mhz --lock --skip-pc-setup --probe
}
python -B script/asic/rvc_phase_sta.py $ref build/regression22 --mhz 22 --lock --skip-pc-setup
```

报告保留在每个实验构建的 `impl/pnr/MuraxV4.tr` 和 `MuraxV4_tr_content.html`，资源表在 `audit/data.csv`。去掉 `--lock` 可复现自由布局对照，需另选空目录。未合并或推送。

# AsicNano V6.1.2 压缩指令基线

2026-12-31，基于 `df466fc1` 发布本地 [V6.1.3](docs/asic_reports/asic_v6.1.3.md)。`-CompressedEnable` 在 PC13 无中断时默认走 D6，`-RvcLegacyE` 保留旧版。实测完整译码 170 LUT，CPU / 整机 441 / 671 LUT、275 / 425 CLS。16 MHz 验收通过，整机 Fmax 18.420 MHz，未满足板载 27 MHz。默认及 E 版仿真、两项跑分、中间 Verilog 校验和独立重建通过。交付包位于 `dist/V6.1.3`。

2026-12-31，`exp/asic612-auto-d` 基于 `9c6a45cb`。[D3 至 D6 自动联合化简](docs/asic_reports/asic_v6.1.2_auto_d.md) 在 Scala C2 和自动 D2 之后按布尔函数提取交换边界。D3、D4、D5、D6 实测 180、176、175、170 个译码 LUT。最终 CPU / 整机为 441 / 671 LUT、275 / 425 CLS，读地址等效 25.610 MHz，整机 18.420 MHz。固定普通布线，保留 57 个逻辑输出和 276 处连接。未调整布局或合入正式分支。

2026-12-31，`exp/asic612-scala-c2` 基于 `87eb6f5e`。[C2 乘法译码迁入 Scala](docs/asic_reports/asic_v6.1.2_scala_c2.md)。独立 `-RvcStep m` 和自动化构建使用相同的展开指令译码。真值表仅负责三个字段，禁止修改乘法控制。默认压缩基线 RTL 与迁移前逐字节一致。无表 C2、C4、D1、D2 分别为 233、182、181、181 个译码 LUT。形式化、四组 RTL 和网表功能仿真、两项跑分通过。RF25 对照按 16 MHz 验收，独立入口的板级 27 MHz 未通过。

2026-12-31，`exp/asic612-auto-c` 基于 `919e24c0`。[自动译码 C 阶段](docs/asic_reports/asic_v6.1.2_auto_c.md) 从原始 RTL 生成 C4、D1、D2 中间 RTL。完整译码由无表 206 降至 181 LUT，CPU / 整机为 452 / 682 LUT、286 / 432 CLS，读地址等效 25.102 MHz，整机 17.637 MHz。六组常规布线、消费端等价、独立联合掩码复核、RTL 与网表仿真、CoreMark -O3 和 Dhrystone100 通过。未做物理布局优化，未合入正式分支。

2026-12-31，`exp/asic612-auto-ab` 基于 `f2996e29`。[Scala RTL 译码自动提取 A、B](docs/asic_reports/asic_v6.1.2_auto_ab.md) 可用 `./script/asic/extract_decode.ps1` 构建。自动提取 72 路输出、68 个不同函数、252 处直接连接、35 组消费端及六阶段有效条件。等价、联合掩码、改名与新增消费端测试、混合 RVC 回归、两项跑分及 Gowin 纯综合通过。CPU / 整机综合为 474 / 711 LUT。未执行布局布线或合入正式分支。

2026-12-31，`exp/asic612-rtl-d` 基于 `6886f91f`。[译码 D1 至 D6](docs/asic_reports/asic_v6.1.2_rtl_d.md) 在 37 个 RTL 字段和 57 路网表输出上提取联合无关项。d6rf5 完整译码 170 LUT，CPU / 整机 441 / 671 LUT、275 / 425 CLS，读地址等效 25.610 MHz，整机 18.420 MHz。相比无表原版少 36 个译码 LUT。16 组阶段等价与 32 项网表仿真通过，三个时序负对照另列。仅实验网表，未做物理优化，未合入正式版。

2026-12-31，`exp/asic612-rtl-c` 基于 `b9b9a2e3`。[C1 至 C4 译码实验](docs/asic_reports/asic_v6.1.2_rtl_c.md) 在 V6.1.2 的 ahi_ref 上分别测试寄存器地址分时、EX 互斥、立即数与操作数共享、LUT4 多级分解。组合项 mul-lutifs 将译码 204 降至 182 LUT，CPU / 整机 453 / 683 LUT，RF 等效 27.293 MHz，整机 16.804 MHz。未达到 170 LUT，未超过原 73 输出方案的面积成绩。仅在实验工作树测量，不调整布局或正式版本。

2026-12-31，`exp/asic612-rtl-ab` 基于 `e34e7da1`。[RTL 输出及阶段有效条件](docs/asic_reports/asic_v6.1.2_rtl_ab.md) 从 V6.1.2 的 ahi_ref 提取。纯指令 72 位、66 个不同函数，按阶段互斥可分配 51 路，允许反相为 49 路。含阶段边界 83 个函数，扣除 10 个纯状态函数后为 73 个，分时 58 路。两套全域函数校验、阶段联合扰动检查、独立复跑与 2,048 组 RTL 对照通过。仅完成 A、B，未修改硬件或测量面积收益。

2026-12-31，`exp/asic612-espresso` 基于 `7ddcc96d`。[Espresso 73 路联合化简](docs/asic_reports/asic_v6.1.2_espresso.md) 的独立映射最小 243 LUT，未通过 RF25。保留上轮多级网络并替换四个函数后仍是 182 LUT，CPU / 整机 451 / 680 LUT、284 / 435 CLS，译码等效 27.882 MHz，整机 16.104 MHz。距 170 LUT 仍差 12。十份网表 SAT 及 20 项布线仿真通过，参考 RTL 跑分已复测。未调整物理布局策略，未改正式设计或上板。

2026-12-31，`exp/asic612-symbol` 基于 `0b598560`。[73 输出全输入域化简](docs/asic_reports/asic_v6.1.2_symbol.md) 取消 59 类限制。严格等价 186 LUT，使用已证无关项时 182 LUT 通过 RF25，183 LUT 版 CPU / 整机 452 / 681 LUT、283 / 426 CLS，译码等效 27.512 MHz。最小 180 LUT 未通过 RF25，未达 170。八份网表的 SAT 和 16 项仿真通过，参考 RTL 跑分已复测。未上板，未改正式设计。

2026-12-31，`exp/asic612-word` 基于 `e925c432`。[73 位译码实验](docs/asic_reports/asic_v6.1.2_word.md) 在交换后消去 PC[1]，按低两位分域。逐位等价 163 + 34 = 197 LUT，CPU / 整机 466 / 695 LUT、295 / 444 CLS，译码等效 25.637 MHz。只放宽 C.J 和 C.JAL 三个位可到 196 LUT。两版独立 SAT 及布线网表仿真通过，参考 RTL 跑分已复测。含交换未达 170 LUT。未上板，未合入正式分支。

2026-12-31，`exp/asic612-phase` 基于 `aa5b8eb8`。[分阶段 MUX 实验](docs/asic_reports/asic_v6.1.2_phase.md) 把 ID、EX、MEM 及后级选路纳入真值表。42 个方案含对照，另复建两次。xbcq 纯译码 204 → 170 LUT，含阶段控制 227 → 242 LUT，CPU / 整机 487 / 723 LUT、312 / 448 CLS。三拍形式化、四项仿真及跑分通过。实验豁免 SYSTEM 与 C.EBREAK。整机面积增加，保留原版，未上板。

2026-12-31，`exp/asic612-mux` 基于 `53cbb858`。[选择信号实验](docs/asic_reports/asic_v6.1.2_mux.md) 保留共享数据通路，42 份不同 RTL 及 3 次复建。sel_A 严格等价，纯译码 204 → 201 LUT，未达 170。CPU / 整机 473 / 707 LUT、295 / 441 CLS。27 项局部形式化、四项仿真、同固件跑分通过。整机多用 5 LUT、4 CLS，保留原版。未上板。

2026-12-31，`exp/asic612-care` 基于 `a7918386`。[A 至 F 报告](docs/asic_reports/asic_v6.1.2_care.md) 覆盖 139 个消费端位及 59 类编码，共 60 组常规布线。通过审计的最小译码为 203 LUT，未达 170。CPU / 整机为 477 / 713 LUT，高于原版 469 / 702。候选通过局部形式化、仿真和跑分，建议保留原版。未改动默认设计，未上板。

2026-12-31，`exp/asic612-dc` 基于 `155b7ed3`。[C 至 F 实测](docs/asic_reports/asic_v6.1.2_dc.md) 采用常规布局。译码 209 → 204 LUT，未达 170。CPU / 整机 469 / 702 LUT、303 / 437 CLS，译码等效 26.801 MHz，整机 16.068 MHz。严格等价、27 项局部形式化、四项仿真、跑分与独立重建通过。未上板，未合入基线。

2026-12-31，基于 `ca3c0dff` 的 [RF25 译码实验](docs/asic_reports/asic_v6.1.2_rf25.md) 位于 `exp/asic612-rf25`。A、B+C 及组合均独立复测。组合版保持 276 / 427 CLS，译码等效 30.975 MHz，整机 18.382 MHz。默认关闭，未合入基线或推送。

2026-12-31，`exp/asic610-rvc`。E 从 `exp/asic611-cls` 合入，沿用 D 的 RTL。设计提交记录原始改动，版本标签指向 `VERSION` 已同步的提交。旧标签 `exp/asic610-rvc-baseline` 保留。

| 版本 | 主要改动 | CPU / 整机 CLS | 设计提交 | 本地标签 |
|---|---|---:|---|---|
| [V6.1.0](docs/asic_reports/asic_v6.1.0_rvc.md) | 首版可选 RV32C | 320 / 460 | `1b41ee80` | `asic-v6.1.0` |
| [V6.1.1](docs/asic_reports/asic_v6.1.1_rvc_d.md) | D，半字选择与译码融合 | 302 / 449 | `09f11f4f` | `asic-v6.1.1` |
| [V6.1.2](docs/asic_reports/asic_v6.1.2_rvc_e.md) | E，物理布局及布线优化 | 276 / 427 | `6e6f6a27` | `asic-v6.1.2` |

均为 PC13、RVC 开启、IRQ 关闭、16 MHz 分阶段约束的布局结果。压缩指令仍默认关闭。无中断时 `./script/asic/build.ps1 -CompressedEnable -SkipArea` 自动生成 D 参考布局并执行 E，最终输出为 `build/asic_v612_rvc_e_soc`。开启中断时仍使用 D 的单独构建流程。板级 PLL 保持 27 MHz，未上板。

以下为首版实验记录。

## 目标与基线

2026-12-30 从 `D:/2026work/Vex/asic_worktree` 的 `AsicNano` 提交 `ffa5bd8a0f68577dc631a4e43c30adcd0e18ac13` 创建长期实验分支 `exp/asic610-rvc`，起始时间为本地 23:17。目标是验证在没有额外取指拍和跨字缓存的情况下支持 RV32IC + Zmmul，测量压缩前后资源和吞吐量。

## 变更和验证

实现独立半字寻址、组合解压、半字 PC、链接地址和中断返回。保留 V6.0.41 的默认配置。更新构建、固件、STA 和回归入口。详见[实现、测量、命令和限制](docs/asic_reports/asic_v6.1.0_rvc.md)。

| 实测 | 关闭 RVC | 开启 RVC |
|---|---:|---:|
| 同一原始约束下 CPU / 整机 CLS | 210 / 351 | 325 / 463 |
| CPU / 整机 FF | 49 / 177 | 50 / 178 |
| CoreMark -O3 代码字节 | 8012 | 5742 |
| CoreMark / Dhrystone 周期 | 700598 / 73826 | 700598 / 73826 |

## 结论和保留范围

RVC 版 16 MHz STA、RTL 和两项布线功能仿真通过。25 MHz 探测存在 57 个建立违例。未上板。四组指令验证保留两个历史豁免，未发现新增失败。未开展第三阶段优化。构建产物留在本工作树的 `build/`。实验仅归档到本地实验分支，提交可通过 `git log -1 -- EXPERIMENT.md` 查询。
