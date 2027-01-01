# AsicNano V6.1.4 选择性 keep 与 D6 联合优化

2026-12-31，实验分支 `exp/asic614-joint8`，基于 [2ea8692c 的 keep 实验](asic_v6.1.4_keep.md)。推荐 **c20**。译码从 170 降至 169 LUT，两组寄存器堆读地址的最深路径从 9 降至 8 级。CPU 和整机各省 1 LUT，CPU 多占 2 CLS，整机少占 3 CLS。正式分支和默认构建保持不变。

## 各步骤的布线结果

斜线两侧依次为 CPU 和整机。Δ 只相对于该行的直接输入，单位为译码 LUT。读地址裕量按 20 ns 的最大数据路径计算。全局时钟目标仍为 16 MHz，整机 Fmax 取 Gowin HTML 报告，与前几轮一致。

| 方案 | 直接输入 | 译码 LUT | Δ | 最深级数 | LUT | CLS | LUT+ALU+MUX | RF25 裕量 ns | RF 等效 MHz | 整机 Fmax MHz |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| V6.1.4 D6 | 基准 | 170 | — | 9 | 441 / 671 | 275 / 425 | 572 / 861 | +0.476 | 25.610 | 18.420 |
| guard 恢复局部独立逻辑 | D6 | 171 | +1 | 8 | 442 / 672 | 279 / 425 | 573 / 862 | +0.714 | 25.926 | 18.385 |
| fold 合并高半字选通 | guard | 169 | −2 | 8 | 440 / 670 | 283 / 423 | 571 / 860 | **−1.397** | 23.368 | 17.678 |
| fast 缩短读地址扇入 | fold | 169 | 0 | 8 | 440 / 670 | 278 / 418 | 571 / 860 | +0.036 | 25.045 | 18.856 |
| c14 引入 E09 | fast | 169 | 0 | 8 | 440 / 670 | 279 / 419 | 571 / 860 | +0.957 | 26.256 | 18.692 |
| **c20 引入 E25** | **fold** | **169** | **0** | **8** | **440 / 670** | **277 / 422** | **571 / 860** | **+1.290** | **26.724** | **18.684** |
| pool 合并 9 处替换 | fast | 169 | 0 | 8 | 440 / 670 | 281 / 423 | 571 / 860 | +0.643 | 25.830 | 17.788 |

所有行均为 FF 50 / 178、ALU 32 / 67、MUX 99 / 123、BSRAM 2 / 8、DSP 0 / 0。CPU CLS 包括与其他模块共用的 CLS。整机 CLS 取器件报告。纯译码按只由指令 RAM 和 PC[1] 驱动的完整组合网络计数，包含半字交换。D6 和 c20 均有 56 个实际输出，计入阶段信号后分别为 195 和 194 LUT，均为 69 个输出。

**深度和时序须分别通过。** 从两块指令 RAM 的 32 个 DO 位及 PC[1] 开始，逐级沿 LUT 连接计算两块寄存器堆 SDPB 的 ADB 地址。按布线端口高位到低位，D6 为 `77888 / 97558`，c20 为 `77888 / 67558`。D6 虽有正裕量，超过本轮深度限制。fold 满足深度却超时，作为负对照保留。RF 等效频率用 `500 / (20 − 裕量)` 计算，仅对应半周期读地址路径。c20 整机 HTML 为 18.684 MHz，文本报告为 18.685 MHz。没有验证整机 25 或 27 MHz。

## 收益来源

1. **限制共享深度。** 在 D6 的完整路径上定位超深的读地址位。恢复 `n206` 对局部 `n207` 的依赖，避免绕经已共享的 `o56`。从 D2 原始锥中选用满足 8 级的最小恢复方案。
2. **复用短指令标志。** 令高半字各位直接实现 `short ? 0 : (half ? bank[i-16] : bank[i])`，反相位使用对应的反相真值表。一个 LUT4 同时完成交换与屏蔽，删掉两路独立选通逻辑。两种半字顺序的完整输出向量与 guard 一致。**节省的两个 LUT 来自这里。**
3. **分开测量两条路线。** fast 用已有消费端无关项对读地址上游重新拟合，缩短部分路径。另一条路线从 fold 直接引入 E25 的 `n174`、`n180`、`o11` 三处等价实现，得到 c20，RF 裕量增加 2.687 ns。c14 从 fast 引入 E09 的 `n213`、`n174`、`n216`，RF 裕量增加 0.921 ns。两条路线都没有再降 LUT。固定设置下的布线延迟变化包含逻辑改变引起的自动布局差异。
4. **联合筛选。** 对 53 份带 `syn_keep` 的实际映射结果，先排除 18 份超过 8 级的结果，再排除两份阶段检查失败的结果。其余 33 份分别与 guard、fold、fast 组合。以 BDD 函数及其极性匹配 LUT 的输入与输出，使用公共 D6 消费端，优先比较总 LUT、读地址最大和累计深度，再比较其余节点深度及引脚数。每次替换均核对完整输出向量。E25 本身保护 90 个节点，译码为 216 LUT。c20 只借用它的三个局部实现。
5. **独立测量。** 99 组组合按逻辑描述去重后得到 31 组。10 组为 171 LUT，只做逻辑筛选。余下 21 组均独立综合布线，全部达到 169 LUT、8 级且通过原时序检查。另测了 pool、三个主步骤和两个直接接入 D6 的对照，共 27 次新布线。没有调整物理约束、布局参数或种子，也未添加假路径。未发现低于 169 LUT 的实现，搜索不构成最优性证明。

[逐组映射及筛选记录](asic_v6.1.4_joint8_choices.csv) 的 guard、fold、fast 列指向[全部布线数据](asic_v6.1.4_joint8.csv)中的 `D2_cNN`，去重后以首个来源标注。`accepted` 同时检查时序与深度。D6、A_d6、E10_d6 复核上轮布线和输入哈希。直接在 A_d6 上做 fast，译码 174 → 174 LUT，深度 8 → 8。E10_d6 加 guard，译码 172 → 173 LUT，深度 9 → 7。两者均未达到目标。

c18 的 CPU 占用最低，为 276 / 423 CLS，RF 裕量仅 +0.008 ns。c10 的 RF 裕量最大，为 +1.399 ns，整机 Fmax 为 17.806 MHz。c25 的整机 Fmax 最高，为 19.361 MHz，CLS 为 279 / 428。**c20 在 CPU 占用和读地址裕量之间较均衡**，相比 D6，RF 裕量增加 0.814 ns，整机 Fmax 增加 0.264 MHz。优先整机 CLS 时可考虑 fast，但仅余 0.036 ns。

## 功能与性能

Gowin Education V1.9.11.03，GW1NSR-LV4CQN48PC6/I5，PC13，RVC 开、IRQ 关。沿用原 SDC、CST 和 Gowin 脚本。对每个新网表核对译码以外的单元和连接、两种 PC 半字顺序的函数、导出 Verilog 和消费端 SAT。所有 27 份新布线网表均通过 IRAM 和 RVC 仿真，覆盖跨字取指、PC+2、PC+4、乘法及移位。独立复测重新综合 E25、E09，分别复现 c20、c14。

D6、guard、fold、fast、c14、c20、pool、A_fast 和 E10_guard 各自用相同镜像跑分。CoreMark Zmmul `-O3` 均为 700,598 周期，1.427352 CoreMark/MHz。Dhrystone 100 次均为 73,826 周期，0.770937 DMIPS/MHz。按整机 Fmax 折算 CoreMark，D6 为 26.292，c14 为 26.680，c20 为 26.669。没有上板，折算值仅供比较。

## 标准单元面积

Yosys 以各自 Gowin 工程输入 Verilog 进行标准单元映射。三套库逐一核对输入及 Liberty 的 SHA-256。单位均为整数 GE，按 CPU / 整机列示。单列时不含寄存器堆，映射时把 32×32 寄存器堆也映射为标准单元。两种口径均排除 6 个 SP、PLLVR 和 GW_JTAG。此处评估的是 FPGA 专用优化结果转标准单元后的面积。

| 库 | 寄存器堆 | D6 | c14 | c20 |
|---|---|---:|---:|---:|
| Nangate45 | 单列 | 2074 / 3732 | 2078 / 3736 | 2026 / 3684 |
| SAED32/28 RVT | 单列 | 1943 / 3509 | 1932 / 3498 | 1933 / 3499 |
| Sky130 HD | 单列 | 2098 / 3691 | 2091 / 3685 | 2174 / 3768 |
| Nangate45 | 映射 | 15453 / 17111 | 15536 / 17194 | 15534 / 17192 |
| SAED32/28 RVT | 映射 | 11869 / 13434 | 11929 / 13495 | 11781 / 13346 |
| Sky130 HD | 映射 | 16095 / 17688 | 16073 / 17666 | 16092 / 17685 |

## 复现

使用上轮同源构建快照。在本实验树的空 `build` 目录中，从 `../asic614-keep/build` 复制 `raw`、`prim_fast.v`、`isa`、`asic_v614_rvc_d6_soc`、`opt`、`A`、`E10` 及 `unified` 下的 D2、Bool、fields、manifest.json 和全部 53 个 keep 目录，保持目录关系。也可参考[上轮复现流程](asic_v6.1.4_keep.md)生成输入。脚本依赖该版本网表，重建后若 Gowin 在文件头写入不同时间，需先核对旧基准哈希。使用启用断言的 Python。

```powershell
$env:PYTHONPATH = 'script/asic'
foreach ($base in 'D2','A','E10') { python -B script/asic/joint8_search.py $base }
python -B script/asic/joint8_choices.py
python -B script/asic/joint8.py A fast
python -B script/asic/joint8.py E10 guard
$keys = Get-ChildItem build/D2/runs/c*_score.json | Where-Object {
    (Get-Content $_ -Raw | ConvertFrom-Json).luts -lt 170
} | Sort-Object Name | ForEach-Object { $_.Name.Split('_')[0] }
python -B script/asic/joint8.py D2 guard fold fast pool @keys
python -B tests/asic/joint8_test.py
$full = 'A_fast','E10_guard','D2_guard','D2_fold','D2_fast','D2_pool','D2_c14','D2_c20'
foreach ($k in ($full + @($keys | ForEach-Object { "D2_$_" }) | Sort-Object -Unique)) {
    $extra = @()
    if ($k -in $full) { $extra = @('--bench-all','--fast','build/prim_fast.v') }
    python -B tests/asic/unified_sim.py --mapped --stages $k --out "build/check_$k" @extra
}
python -B tests/asic/unified_sim.py --stages D6 --fast build/prim_fast.v --bench-all --out build/check_D6
foreach ($d in 'build/asic_v614_rvc_d6_soc','build/D2/runs/c14','build/D2/runs/c20') {
    if ($d -like '*/runs/*') { Copy-Item "$d/MuraxJtag.v" "$d/D6.v" }
    foreach ($tech in 'nangate45','saed32','sky130') {
        python -B script/asic/nangate45.py $d --source d6 --tech $tech
    }
}
python -B script/asic/joint8_report.py
```

本地 `build/AsicNano-V6.1.4-Joint8.zip` 包含汇总表、节点选择清单、主要方案中间 Verilog、跑分、面积结果及 c14 和 c20 的证明日志。
