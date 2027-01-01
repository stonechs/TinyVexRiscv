# AsicNano V6.1.7 扩展译码与状态编码实验

2027-01-01，Vex，实验分支 `exp/asic617-phase`，基线 `asic-v6.1.7` 同一提交 `1484b1d3ada2117e338fb3b043501ad3afc2077d`。本地开始时间 08:04:38 -05:00。

## 目标和结论

验证语义拆分能否帮助消除阶段之间的无关项，以及将 6 位状态物理拆成 7 位或 8 位是否另有收益。目标为扩展译码 ≤155 LUT、CPU ≤400 LUT 和 ≤250 CLS，RF 读地址最长 ≤8 级。

**建议保留 V6.1.7 的 6 位物理编码。** C 和 D 在面积上并列最佳，扩展译码 163 LUT，CPU 410 LUT / 259 CLS，分别还差 8、10、9。RF 读地址保持 8 级，20 ns 延迟检查仍差 0.096 ns。没有同时改善 CPU LUT、CLS 并通过全部原约束的候选。所有数据来自实验工作树，未合入正式版本。

## FPGA 结果

同一 GW1NSR-LV4CQN48PC6/I5、Gowin Education 1.9.11.03、PC13、RVC、Zmmul、IRQ 关闭。复用 V6.1.7 的 F2-E 初次布线工程 `f2_guide`，固定 16 MHz 系统约束、20 ns RF 约束、place 2 / route 1。各组单独综合布线，不加区域、位置或路径例外，不扫描种子。逻辑变化仍会使自动布局变化。正式版 23.75 MHz 使用后续布局和时序例外，未纳入本表。

表内成对数值均按 CPU / 整机排列。扩展译码包含纯指令及 PC[1] 的组合逻辑和同时依赖指令、阶段的 LUT，排除只依赖状态的逻辑。CPU CLS 包含与其他模块共用的 CLS，整机 CLS 直接取 Gowin 报告。CPU 与整机不可相加。

| 组别 | 扩展 LUT / 输出 | LUT | CLS | FF | LUT+ALU+MUX | 相对上一步 CPU LUT / CLS | 相对基线 CPU LUT / CLS |
|---|---:|---:|---:|---:|---:|---:|---:|
| V6.1.7 | 168 / 69 | 414 / 644 | 263 / 410 | 50 / 178 | 545 / 834 | — | 0 / 0 |
| A 语义拆分 | 168 / 69 | 414 / 644 | 263 / 410 | 50 / 178 | 545 / 834 | 0 / 0 | 0 / 0 |
| B 加入可达性 | 168 / 69 | 414 / 644 | 263 / 410 | 50 / 178 | 545 / 834 | 0 / 0 | 0 / 0 |
| C 联合重写 | 163 / 68 | 410 / 640 | 259 / 401 | 50 / 178 | 541 / 830 | −4 / −4 | −4 / −4 |
| D 共享及分解 | 163 / 68 | 410 / 640 | 259 / 401 | 50 / 178 | 541 / 830 | 0 / 0 | −4 / −4 |
| E 7 位 | 163 / 68 | 416 / 646 | 261 / 409 | 51 / 179 | 547 / 836 | +6 / +2 | +2 / −2 |
| F 8 位 | 163 / 68 | 418 / 648 | 270 / 412 | 52 / 180 | 549 / 838 | +2 / +9 | +4 / +7 |

各组纯译码均为 143 LUT、55 路输出，ALU 32 / 67、MUX 99 / 123、BSRAM 2 / 8、DSP 0 / 0。E、F 分别从 D 生成。F 相对 D 增加 8 / 8 LUT、11 / 11 CLS 和 2 / 2 FF。

| 组别 | RF 最深级数 | RF 裕量 ns | RF 半周期折算 MHz | 整机摘要 MHz | 建立 / 保持违例端点 |
|---|---:|---:|---:|---:|---:|
| V6.1.7、A、B | 8 | +0.105 | 25.132 | 17.517 | 0 / 0 |
| C、D | 8 | −0.096 | 24.881 | 18.359 | 1 / 0 |
| E | 8 | −0.287 | 24.646 | 17.717 | 4 / 0 |
| F | 8 | +0.129 | 25.162 | 17.932 | 0 / 0 |

两组 RF 地址从 RAM 或 PC[1] 起算的逐位深度均为 [7,7,8,8,8] 和 [8,7,5,5,5]。C、D 和 E 的违例均从指令 RAM 到 RF 读地址，保持原有检查。单独的 RF 折算值不代表整机可用频率，Gowin 摘要也不能覆盖独立的最大延迟约束。

## 分步方法

1. A 将复位空闲、ID、EX 首拍、EX 迭代、MEM、重定向 MEM 拆为分析条件，保留 load/store、计数语义。状态 0 为空闲，2/3 为 MEM，4 为 EX 首拍，32～63 为迭代。ID 还要看下降沿更新的响应有效位。EX 首拍时该位仍可能为 1。拆分只在分析模型内进行。
2. B 继承 F2-E 的 28,460 个常规 RVC 编码和原有非压缩指令范围。排除 362 个 HINT、0x0000 和 C.EBREAK，未新增豁免。沿用乘法、寄存器移位、立即数移位和跳转的可达性上界，用 SAT 检查 EX 后继和 ID 装入。ID 新指令不受上一条跳转约束。该上界允许部分不可达组合，未声称找到全部无关项。
3. C 使用 Z3 按顺序扩大允许同时扰动的输出集合。一个集合中的任意子集均须不可观察。将阶段、指令、可达计数约束转为 BDD，逐个删除节点并对全部扇出重拟合 LUT4。检查所有 RF 地址不含阶段输入且深度 ≤8。共删除 4 个物理 LUT，另有 `execute_FazySrc_rs_12` 变为纯状态函数，故扩展口径减少 5。
4. D 在 C 上针对仍依赖阶段的 21 个根节点尝试多输出共享和三节点窗口的两级 LUT4 分解。考察 228 对候选、2 个满足限制的窗口，未再节省 LUT。C、D 输入 F2.v 的 SHA256 相同。
5. E 将状态改为 EX 有效、MEM 或串行阶段、5 位计数。计数最低位在 MEM 保存重定向。F 单独保存重定向，计数最低位在非迭代时可保持旧值。物理更改在 Gowin 原语级完成，对直接使用状态的 46 个 LUT 按允许状态重新拟合，其他数据输入保持独立。E 需要 3 个控制 LUT 和 3 个共享转换 LUT，F 分别需要 4 个和 4 个。结果只适用于这套局部重编码，不能推出所有重新编写的 Scala 状态机成本相同。

| 阶段 | ID | EX 首拍 | EX 迭代 | MEM | 重定向 MEM | 空闲取指 |
|---|---:|---:|---:|---:|---:|---:|
| A 可同时放开的输出数 | 31 | 14 | 10 | 47 | 27 | 60 |
| B 可同时放开的输出数 | 31 | 14 | 27 | 47 | 31 | 60 |

## C 分组复核

I 表示立即数选择，W 表示两个 wideMux 的公共输入，S 表示乘移状态判断。三组分别删除 1、1、2 个 LUT。六个子组合独立布线并通过同一布线后 SAT 检查，仅用于定位收益，未额外跑分或评估 GE。

| 子组合 | 扩展 LUT | LUT | CLS | RF 裕量 ns | 整机摘要 MHz | 建立 / 保持违例端点 |
|---|---:|---:|---:|---:|---:|---:|
| I | 167 | 413 / 643 | 265 / 412 | +0.157 | 18.042 | 0 / 0 |
| W | 167 | 413 / 643 | 268 / 404 | +0.942 | 18.270 | 0 / 0 |
| S | 165 | 412 / 642 | 268 / 414 | +0.009 | 18.117 | 0 / 0 |
| IW | 166 | 412 / 642 | 263 / 410 | −0.286 | 19.824 | 4 / 0 |
| IS | 164 | 411 / 641 | 265 / 404 | −0.024 | 18.534 | 1 / 0 |
| WS | 164 | 411 / 641 | 273 / 409 | +0.075 | 16.570 | 0 / 0 |

## Yosys ASIC 面积

同一份 FPGA 中间 Verilog 通过 `--source d6` 读入，Yosys 0.71+50 重新映射三套标准单元库。单位为整数 GE，CPU / 整机。排除 SP、PLLVR、GW_JTAG，第一张表同时排除寄存器堆。输入完全相同的组复用一次结果。正式 ASIC 的 C2-GE 流程未修改，其基线分别为 1644 / 3113、1825 / 3443、1882 / 3519，不能与中间网表的数值直接计算优化比例。

| 逻辑 | SAED32 RVT | Nangate45 | Sky130 HD |
|---|---:|---:|---:|
| V6.1.7、A、B | 1891 / 3445 | 2013 / 3683 | 2157 / 3746 |
| C、D | 1914 / 3460 | 2061 / 3724 | 2087 / 3689 |
| E | 2002 / 3541 | 2097 / 3758 | 2161 / 3770 |
| F | 1993 / 3534 | 2109 / 3768 | 2131 / 3742 |

| 含 32×32 寄存器堆 | SAED32 RVT | Nangate45 | Sky130 HD |
|---|---:|---:|---:|
| V6.1.7、A、B | 11858 / 13412 | 15478 / 17149 | 16034 / 17622 |
| C、D | 11840 / 13386 | 15487 / 17150 | 16068 / 17669 |
| E | 12040 / 13578 | 15555 / 17216 | 16036 / 17644 |
| F | 12124 / 13665 | 15594 / 17252 | 16107 / 17718 |

## 功能与跑分

初版 C 仅在 MEM 检查 RF 写使能，漏掉 EX 首拍错误写入，真实 IRAM 回归在 845 ns 检出 x28 提前写入 0x18。加强后的 SAT 检查在旧候选上找到 phase=4、rsp=1 的反例。最终模型同时检查使能及其有效数据，覆盖上升沿的 ID / EX 与下降沿的取指 / EX，空闲取指也检查 RF 写入。原有纯译码流程保持默认行为。

A/B、C/D 两对布线 VO 分别去掉 Created Time 行后字节一致。C、D 使用实际布线输出重建整组差分，检查边界外单元和 SAT。E、F 对 D 做组合及状态转移穷举复查，按允许的物理编码、36 种合法后继和两种使能取值分别检查 3,456 和 8,064 种情况，含关闭计数使能时的保留值。没有对任意非法指令或异常处理作等价承诺。

每种独立布线 VO 都通过 IRAM 启动 100 次取指、x28 写入 48 次、RVC 27 次跨字及 PC+2、PC+4、乘移测试。A～F 的 CoreMark Zmmul -O3 为 700,598 周期，1.427352 / MHz，Dhrystone -O3 100 次为 73,826 周期，0.770937 DMIPS / MHz。功能仿真使用快速原语模型，未做 SDF 仿真、全量第三方指令套件或实板测试。

## 复现与归档

在新的隔离工作树中执行，使用本机已有 V6.1.7 构建及同一批基准镜像。目录须为空，避免覆盖既有结果。A、B 的入口合并了建模、求掩码及重跑工程三个操作，已有 A/B 工程可单独复核报表。

```powershell
$env:PATH="$env:LOCALAPPDATA/oss-cad-suite/bin;$env:LOCALAPPDATA/oss-cad-suite/lib;$env:PATH"
$ref='../../asic_worktree/build/asic_v617_rvc_f2_soc_work/f2_guide'
$prior='../asic616-f2dc/build'
New-Item -ItemType Directory -Force build/D2/runs,build/isa/rtl/rvc,build/asic_v614_rvc_d6_soc
Copy-Item -Recurse $ref build/ref
Copy-Item "$prior/prim_fast.v" build/prim_fast.v
Copy-Item "$prior/isa/rtl/rvc/images.hex" build/isa/rtl/rvc/images.hex
Copy-Item -Recurse "$prior/asic_v614_rvc_d6_soc/bench" build/asic_v614_rvc_d6_soc/bench
python -Bu script/asic/phase617.py A B
foreach ($n in 'C','D') {
    python -Bu script/asic/phase617_opt.py $n
    python -Bu script/asic/phase617_check.py $n --route
}
python -Bu script/asic/phase617_state.py E
python -Bu script/asic/phase617_state.py F
python -Bu script/asic/phase617_ablate.py WS IS IW S W I
python -B script/asic/phase617.py report A B C D E F I W S IW IS WS
python -Bu tests/asic/unified_sim.py --mapped --stages D2_A --fast build/prim_fast.v --bench-all --out build/reg617A
python -Bu tests/asic/unified_sim.py --mapped --stages D2_C --fast build/prim_fast.v --bench-all --out build/reg617C2
python -Bu tests/asic/unified_sim.py --mapped --stages D2_E D2_F --fast build/prim_fast.v --bench-all --out build/reg617EF
foreach ($n in 'A','C','E','F') {
    Copy-Item "build/D2/runs/$n/F2.v" "build/D2/runs/$n/D6.v"
    foreach ($tech in 'saed32','nangate45','sky130') {
        python -B script/asic/nangate45.py "build/D2/runs/$n" --source d6 --tech $tech --out "build/ge/$n"
    }
}
```

本地 `build/phase617` 保留掩码、归纳证明和 `metrics.csv`，`build/D2/runs` 保存各组工程、网表、时序及布线审计，`build/reg617*` 和 `build/ge` 保存功能与面积报告。失败初版保留在 `build/D2/runs/C_rejected` 和 `build/reg617C`。实验仅归档代码及报告，未修改正式分支、标签或远端。
