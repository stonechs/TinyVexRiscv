# AsicNano V6.1.2 半字交换后的 73 位译码优化

2026-12-31，`exp/asic612-word` 基于 `e925c432`。PC13、RVC 开、IRQ 关，普通布局。参考为 [204 LUT 译码器](asic_v6.1.2_dc.md)，沿用 [阶段实验](asic_v6.1.2_phase.md) 的基准网表。没有修改 Scala、板级 PLL、布局策略或正式分支。

**保留 73 位逐位一致时，交换后译码用 163 LUT，连同交换前端合计 197 LUT，较 204 少 7 个。** 若允许 C.J 和 C.JAL 的三个未使用输出变化，合计可到 196 LUT。两种方案都通过 25 MHz 译码约束。170 LUT 目标只在交换后的口径达成，原边界仍差 27 或 26 LUT。

## 输入域和无关项

设 h 为交换后的第一半字，t 为另一半字。先对物理指令 RAM 两个 bank 和 PC[1] 建布尔决策图，分别验证两种交换方向在同一 (h,t) 上的 73 个函数完全一致。PC[1] 仅在前端选路。译码表没有阶段信号或交换选择位，输出仍按基准网名排序，外部 278 处连接保持不变。

| h[1:0] | 首半字种数 | 处理方式 |
| --- | ---: | --- |
| 00、01、10 | 49,152 | 只由 h 确定，所有 t 均无关。压缩子表可跳过 11。 |
| 11 | 16,384 | 原生子表固定低两位，按 h[6:2] 分为 32 组。t 的 65,536 种取值全部保留。 |

覆盖低两位为 11 的整个输入域，包括保留编码。37 个输出在该域依赖 t，另 36 个不依赖。整张表若只剩 16 个输入而不另传 t，将丢失有效信息。实现用了 16 路 h 交换、2 路原生使能、16 路带使能的 t 交换。对 bank0 在前的情况，使能为 !PC[1] 且 bank0[1:0] 等于 11，反向同理。压缩时将 t 置零，原生时取完整 t。输出 69 是 h[13] 的反相，折入交换 LUT 后省一项。未给交换网络增加 FF。

[分组掩码](asic_v6.1.2_word/masks.csv) 的第 i 位对应 [输出表](asic_v6.1.2_word/outputs.csv) 第 i 项。用 Z3 分别检查单独翻转和联合任意翻转，覆盖寄存器读写、迭代、执行、访存、重定向和启动取指时可观察的状态及数据。阶段只用于分析。本轮没有排除 SYSTEM、C.EBREAK 或非法编码。联合掩码为按位贪心求得的可证安全集合，未证明全局最大。

| 分类 | 类别 × 输出 | 单独可放宽 | 联合可放宽 |
| --- | ---: | ---: | ---: |
| 压缩 | 27 × 73 | 616 | 581 |
| 原生 | 32 × 73 | 764 | 740 |

严格方案仅利用输入不可达组合和内部逻辑的无关项，所有 73 位对所有输入保持等价。放宽方案 d1g1x40 仅在 C.J、C.JAL 有变化。输出 51 为 `execute_FazySrc_sub_5`，涉及 1,024 个首半字。输出 68、72 为 `system_cpu_dBus_cmd_payload_size[1]` 和 `system_takeByte_6`，各涉及 2,048 个首半字。这些是同一批 2,048 个跳转编码的重叠集合。所有 h[1:0] 为 11 的输入仍逐位相同。

## 综合和布线

Gowin 1.9.11.03 Education、GW1NSR-4C。按原始网表提取 LUT，ABC 做四输入映射，再按局部真值表合并相邻 LUT，最后尝试用已有节点替换第四输入。把修改后的原语模型重新交给 Gowin 综合布线。对照 repack 走相同流程，仅做可逆的层次名转换。脚本验证 SDC、CST 还原一致，检查实际生效路径。未扫布局或改时序例外。

| 方案 | 交换后 LUT | 含交换 LUT | CPU / 整机 LUT | CPU / 整机 CLS | RF 裕量 ns | 译码等效 MHz | 整机 Fmax MHz |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 以前的普通布局 | — | 204 | 469 / 702 | 303 / 437 | +1.344 | 26.801 | 16.068 |
| 同流程 repack | — | 204 | 469 / 702 | 300 / 441 | +1.210 | 26.610 | 18.018 |
| 普通交换 d0g0l00 | 170 | 202 | 471 / 700 | 302 / 440 | −0.834 | 23.999 | 16.288 |
| 原生使能 d0g1l00 | 164 | 198 | 467 / 696 | 306 / 437 | −0.436 | 24.467 | 16.271 |
| 六级 RF 路径 d0g1l40 | 165 | 199 | 468 / 697 | 296 / 437 | +0.136 | 25.171 | 17.097 |
| 逐位一致 d0g1x40 | 163 | 197 | 466 / 695 | 295 / 444 | +0.497 | 25.637 | 16.058 |
| 仅放宽跳转 d1g1x40 | 162 | 196 | 465 / 694 | 295 / 437 | +1.107 | 26.465 | 18.191 |

原 204 LUT 中有 198 个归于 CPU，6 个归于外围。重映射保持原输出实例的归属，新内部节点都归 CPU，外围只剩 2 个。故逐位一致版整机净省 7 LUT，按实例名前缀统计 CPU 净省 3 LUT。CPU CLS 为包含混用单元的估算，整机 CLS 取自 Gowin。频率来自单次布局，RF 等效频率按 500 / (20 − 裕量 ns) 计算，整机使用 16 MHz 约束。板级 PLL 仍是 27 MHz，本实验没有验证整机 25 或 27 MHz。

| CPU / 整机 | repack | d0g1l40 | d0g1x40 | d1g1x40 |
| --- | ---: | ---: | ---: | ---: |
| FF | 50 / 178 | 50 / 178 | 50 / 178 | 50 / 178 |
| ALU | 32 / 67 | 32 / 67 | 32 / 67 | 32 / 67 |
| MUX | 99 / 123 | 99 / 123 | 99 / 123 | 99 / 123 |
| LUT + ALU + MUX | 600 / 892 | 599 / 887 | 597 / 885 | 596 / 884 |
| DSP Core | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| BSRAM | 2 / 8 | 2 / 8 | 2 / 8 | 2 / 8 |

[48 组 ABC 映射](asic_v6.1.2_word/abc.csv) 在折入输出 69 之前统计，含不同分解后映射相同的结果。逐输出展开全部无关项会复制共享逻辑，最少也需 260 LUT。局部裁剪能保留共享。见 [10 次 Gowin 布线](asic_v6.1.2_word/routes.csv)，包含不满足 RF25 的候选。若要求每位一致并看重整机 CLS，建议保留 d0g1l40 作为对照。若只看完整译码 LUT，严格版优先 d0g1x40。d1g1x40 只作额外实验，未合入。

## 验证和跑分

- 10 份网表核对两种方向、73 个输出及 278 处外接负载，核对译码外原语和连接。d0g1l40、d0g1x40、d1g1x40 另用 Yosys SAT 独立证明。跳转版同时证明差异范围和阶段模型下的外部行为。
- repack、d0g1l00、d0g1l40、d0g1x40、d1g1r40、d1g1x40 各通过 Icarus 的 routed_iram_tb 与 routed_rvc_tb。各 100 次取指、48 次 x28 写回、27 次跨字取指。曾遇到 vvp 启动异常，补齐 OSS CAD 的 bin、lib 路径并单独复跑，按退出码 0 且日志有 PASS 判定。
- 原始 RTL 复跑同固件，CoreMark Zmmul -O3 用 700,598 周期、250,881 条退休指令，1.427352 / MHz。Dhrystone 100 用 73,826 周期、36,213 条退休指令，0.770937 DMIPS / MHz。跑分入口依赖 RTL 层次，候选未直接跑分。下表按相同周期和各自整机 Fmax 折算，未反标 SDF、上板或做 ASIC 映射。

| 折算 | repack | d0g1l40 | d0g1x40 | d1g1x40 |
| --- | ---: | ---: | ---: | ---: |
| CoreMark | 25.718 | 24.403 | 22.920 | 25.965 |
| DMIPS | 13.891 | 13.181 | 12.380 | 14.024 |

## 复现

使用同版工具链和未使用过的输出目录。参考 MuraxJtag.v 的 SHA-256 为 `2c2cc48a5a15dfa7bfc4c95a14b959c3f2165e43b462e06d019fc7349e07fa82`。参考 .vo 取 [阶段实验](asic_v6.1.2_phase.md) 的 runs/base。脚本校验观察模型的哈希以避免套用其他网表的编号。

~~~powershell
$b = '../asic612-dc/build/ahi_ref'
$r = 'build/ref'
New-Item -ItemType Directory -Path "$r/impl/pnr" -Force
Copy-Item ../asic612-phase/build/runs/base/impl/pnr/MuraxV4.vo "$r/impl/pnr/"
python -B script/fpga/phase_mapped.py $r build/nets
python -B script/fpga/word_care.py build/nets/mapped.v build/all
$f = 'build/all/free.csv'
python -B script/fpga/word_map.py $r $f build/m2
python -B script/fpga/word_local.py $r $f build/m2 build/local
python -B script/fpga/word_local.py $r $f build/local build/obs obs
python -B script/fpga/word_local.py $r $f build/local build/div div
python -B script/fpga/word_route.py $b build/repack "$r/impl/pnr/MuraxV4.vo"
python -B script/fpga/word_audit.py $b $r $f build/repack
foreach ($n in 'd0g1l40','d0g1x40','d1g1x40') {
    $dir = if ($n.Contains('x')) { 'div' } else { 'local' }
    $mode = if ($n.StartsWith('d1')) { 'jump' } else { 'strict' }
    python -B script/fpga/word_audit.py $b $r $f "build/$n" "build/$dir/$n.blif"
    python -B script/fpga/word_proof.py $r build/all/joint.v "build/$n/audit" $mode
}
~~~

布线仿真使用每个构建的 audit/impl/pnr/MuraxV4.vo、gw_jtag.v、Gowin gw1n/prim_sim.v 和 tests/asic 下对应测试台。用 `iverilog -g2012 -DSYNTHESIS -DRVC_TEST -s <测试台>` 编译，运行目录下准备 build/isa/rtl/rvc/images.hex。参考 RTL 跑分用 `python -B script/fpga/benchmark.py <设计副本> --coremark-o3`。
