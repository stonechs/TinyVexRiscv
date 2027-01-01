# AsicNano V6.1.6 F2 译码无关项实验

2027-01-01，实验分支 `exp/asic616-f2dc`，起点 `034c7647`。仅测 PC13、RVC、Zmmul、无中断的 F2 方案。目标是把从指令 RAM 两个半字及 PC[1] 到纯译码输出的逻辑压到 150 LUT，寄存器堆读地址不超过 8 级。保留 Scala、后端数据通路和正式构建入口。

**A 达到 150 LUT，建议保留为候选。** 在原 F2 条件下，A 对全部 362 个 HINT 仍能证明等价。A 和 B 对全零编码及 C.EBREAK 都不能保证原行为。B 的整机 CLS 最少，但没有进一步减少 LUT，另有 63 个 HINT 的观察点发生变化。

## 独立对照与 FPGA 结果

在同一份 D2 上重建四组。四组都使用相同 16 MHz 约束、20 ns RF 地址预算、place 2、route 1，未调整位置、种子、器件约束或时序例外。各自重新布线，布局可能不同。Gowin 摘要频率仅适合组内对照。[正式版 23.75 MHz](asic_v6.1.6.md) 使用单独的布局和 SAT 时序例外，本次没有重跑该流程。

| 方案 | 译码 LUT | CPU / 整机 LUT | CPU / 整机 CLS | CPU / 整机 LUT+ALU+MUX | RF 裕量 ns | 全局摘要 MHz |
|---|---:|---:|---:|---:|---:|---:|
| V6.1.6 F2 重建 | 158 | 429 / 659 | 268 / 414 | 560 / 849 | +0.094 | 20.136 |
| 原编码范围，同算法重搜 | 157 | 428 / 658 | 279 / 424 | 559 / 848 | +0.049 | 17.935 |
| A 放宽 364 个编码后重搜 | **150** | 421 / 651 | **267 / 414** | 552 / 841 | +0.001 | 18.403 |
| B 在 A 上做最小输入投影 | **150** | 421 / 651 | 270 / **408** | 552 / 841 | +0.899 | 16.006 |

四组 CPU / 整机分别使用 FF 50 / 178、ALU 32 / 67、MUX 99 / 123、BSRAM 2 / 8、DSP 0 / 0。CPU CLS 含共享单元。所有 10 个 RF 读地址端点均来自纯译码，最长 8 级。16 MHz 建立及保持违例均为 0。A 的 RF 裕量只有 1 ps，B 的整机摘要也仅略高于约束，不能推断 25 MHz 通过。

- 同算法对照与 A 从相同 F2 种子出发，均按正向 80、反向 160 的搜索上限做联合扇出替换。重新搜索本身减少 1 LUT，放宽编码再减少 7 LUT。以 F2 为基准，A 的纯译码减少 5.06%，CPU 和整机分别少 8 个 LUT，CLS 分别少 1 个和持平。
- B 用 A 的输出及同一组联合有效掩码重新求解。与 A 相比，B 的 LUT 持平，CPU CLS 增加 3 个，整机 CLS 减少 6 个。这个差额来自本轮布线统计，尚未证明可重复的布局收益。

## 输入与有效性

按固定提交 `4f255be2` 的 Atto 分类表和 `02c4889e` 的解析器生成压缩指令条件。Icarus 遍历 65,536 个低半字，证实没有新增编码，原来保留 28,824 个压缩编码，实验保留 28,460 个。32 位指令低两位为 11，其原生合法性条件不变。保留 C.NOP (0x0001)，启动时 PC 检查仍独立生效。

两组都在 F2 实际的 57 路逻辑输出上重算单独和联合无关项，其中一路共用驱动，物理输出为 56 路。按每个输出对每个逻辑指令窗口计一次，联合无关项由 163,583,195,980 增至 164,341,513,036。这个数包含上半字组合和多个输出，不代表指令条数。

B 将 Atto 的 ON/OFF 最小输入搜索从 16 位位图扩展到逻辑字的 32 位 ROBDD。投影一位后 ON/OFF 相交就必须保留该位，分支搜索得到全体最小解，再对其余输入做存在量化。分别分析混合、压缩和原生三组。实际替换使用混合投影和局部切口，保留半字选择网络，分别核实两个物理银行。局部切口在每次重写后重新计算可观察条件。最小集合搜索精确，LUT 网络替换为有界搜索。

[逐输出最小输入集合](asic_v6.1.6_f2dc_supports.csv) 中 before 是 A 的混合函数实际依赖数。混合域有 50 / 57 路的最小依赖数更少，合计由 714 降为 504。全局重写 2 次，局部重写 27 次，逻辑输出深度之和由 464 降到 422，LUT 输入引脚之和由 559 降到 546。共享节点仍需保留，未多删一颗 LUT。压缩域 57 路的最小集合和投影结果另用原版 Atto `inputs.py` 逐项交叉验证。独立穷举 1 到 3 输入的全部 6,651 张三值表，加上 4 到 6 输入各 400 张随机表，全部通过。

## 对放宽编码恢复原检查

布线后重新核对译码之外的逻辑、端点、两个半字选择、状态归纳、联合掩码与 D2 可观察行为。四组在各自约定下均通过 SAT。再把 A、B 的比较器切回原 F2 范围，逐个固定被放宽的半字，保留其余输入、对齐和环境为符号量。下表为可找到差异的编码数。

| 范围 | A | B | 出现差异的观察点 |
|---|---:|---:|---|
| 其余 299 个 HINT | 0 | 0 | 无 |
| 63 个 C.LUI x0 HINT | 0 | 63 | EX 累加器和 I/O 观察组，未见 MEM 写回、状态或 PC 差异 |
| 0x0000 | 1 | 1 | EX 累加器、I/O 及 MEM 写回 |
| 0x9002 C.EBREAK | 1 | 1 | EX 累加器、状态、I/O、MEM 写回和取指 PC |

这里的 I/O 组包含非 CPU 寄存器和数据 RAM 的使能、地址、写控制及写数据。可观察差异是组合检查的反例，不能直接推断实际发生了外设写入。若要求保留正式版全部编码行为，只有同算法重搜的 157 LUT 对照通过完整范围。没有把放宽后的条件写入正式构建。

## 布线后仿真和跑分

四组均通过实际 IRAM 取指、混合 RVC、PC+2/+4、跨字取指、乘法和移位测试。使用同一批固件和校验过的快速原语模型，未做 SDF 延时仿真，未上板。CoreMark Zmmul `-O3` 均为 700,598 周期，1.427352 / MHz。Dhrystone 100 次均为 73,826 周期，0.770937 DMIPS / MHz。对应的 250,881 和 36,213 条退休指令引用正式版 RTL 记录，本次布线仿真只核对程序状态和周期。

| 按全局摘要频率折算 | F2 | 原范围重搜 | A | B |
|---|---:|---:|---:|---:|
| CoreMark | 28.741 | 25.600 | 26.268 | 22.846 |
| DMIPS | 15.524 | 13.827 | 14.188 | 12.340 |

## ASIC 对照

将每组实际的 F2.v 复制为适配器识别的 D6.v，用 Yosys 将同一份 FPGA 逻辑直接映射到三套标准单元库。未改用旧 D6 网表。所有数字为 CPU / 整机 GE，排除 6 个 SP、GW_JTAG 和 PLLVR。

| RF 单列 | F2 | 原范围重搜 | A | B |
|---|---:|---:|---:|---:|
| SAED32 RVT SS | 1931 / 3497 | 1930 / 3495 | 1912 / 3478 | 1939 / 3505 |
| Nangate45 | 2058 / 3716 | 2071 / 3729 | 2025 / 3683 | 2022 / 3680 |
| Sky130 HD | 2151 / 3745 | 2084 / 3678 | 2076 / 3670 | 2085 / 3679 |

| 包含标准单元 RF | F2 | 原范围重搜 | A | B |
|---|---:|---:|---:|---:|
| SAED32 RVT SS | 11817 / 13383 | 11825 / 13390 | 11721 / 13286 | 11786 / 13352 |
| Nangate45 | 15485 / 17143 | 15400 / 17058 | 15465 / 17123 | 15484 / 17142 |
| Sky130 HD | 16110 / 17703 | 15990 / 17583 | 16093 / 17687 | 16005 / 17599 |

正式 ASIC 走独立 C2-GE 流程，本实验未修改或重测它。正式版 RF 单列的 SAED32、Nangate45、Sky130 HD 仍分别引用 1644 / 3113、1825 / 3443、1882 / 3519 GE。

## 本机复现与归档

在该实验分支的空 build 目录复现。需要正式版生成的 D2 参考及固件、固定提交的 Atto Git 对象、工程工具链及本地仿真原语库。脚本会校验 D2 清单、F2 种子散列以及 D2 消费端证明。下面将独立作业按顺序列出。

```powershell
$env:PATH="$env:LOCALAPPDATA/oss-cad-suite/bin;$env:LOCALAPPDATA/oss-cad-suite/lib;$env:PATH"
$src="../../asic_worktree/build"
$work="$src/asic_v616_rvc_f2_soc_work"
New-Item -ItemType Directory -Force build/unified,build/isa/rtl/rvc,build/asic_v614_rvc_d6_soc/bench
Copy-Item -Recurse "$work/d2" build/unified/D2
Copy-Item -Recurse "$work/fields" build/unified/fields
Copy-Item "$work/manifest.json" build/unified/
Copy-Item -Recurse "$work/raw" build/raw
Copy-Item "$src/isa/rtl/rvc/images.hex" build/isa/rtl/rvc/
Copy-Item ../asic614-dc8/build/prim_fast.v build/
foreach ($bench in 'o3_coremark','o3_dhrystone_100') {
    Copy-Item -Recurse "$src/asic_v616_rvc_f2_soc/bench/$bench" build/asic_v614_rvc_d6_soc/bench/
}
g++ -O3 -shared -static -o build/fast.dll script/fpga/dc8_engine.cpp
python -B script/fpga/f2_scope.py base relax A
python -B script/fpga/f2_scope.py full control
python -B script/fpga/f2_project.py
python -B tests/asic/f2_projection_check.py
python -B script/fpga/f2_excluded.py A B
python -B tests/asic/unified_sim.py --mapped --stages D2_base D2_control D2_A --fast build/prim_fast.v --bench-all --out build/regression
python -B tests/asic/unified_sim.py --mapped --stages D2_B --fast build/prim_fast.v --bench-all --out build/regression_B
foreach ($n in 'base','control','A','B') {
    Copy-Item "build/D2/runs/$n/F2.v" "build/D2/runs/$n/D6.v"
    foreach ($tech in 'saed32','nangate45','sky130') {
        python -B script/asic/nangate45.py "build/D2/runs/$n" --source d6 --tech $tech --out "build/ge/$n"
    }
}
```

保留 `build/D2/runs/<组名>/` 下的 F2.v、布线结果、SAT 日志和 result.json，`build/dc8fast/{full,relax}` 下的无关项证明，`build/excluded_{A,B}/result.csv` 的逐项差异，以及 `build/ge` 的三库结果。生成物仅留实验工作树。分支归档含复现脚本、交叉测试和输入集合表，未推送或合入正式版。
