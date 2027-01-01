# AsicNano V6.1.4 通用 F、G 接入 D3～D6

2026-12-31，实验分支 `exp/asic614-lut`，基于 [BDD + SAT 通用 RTL](asic_v6.1.4_bdd.md) 的 `09c49e28`，正式对照为 `8e2236f1`。本轮只测 FPGA。两路分别接入现有 LUT4 专用搜索，均未突破 170 个完整译码 LUT。**建议继续使用正式 D6。**

## 独立测量

PC13、RVC 开、IRQ 关。两路起点均为上轮通过验证的通用 Verilog。本轮对 F、G 重新跑 Gowin，对正式 D6 从同一份 Scala C2 生成物重新跑 D2、D3～D6 和最终布线。C2 的 SHA-256 为 `1476c9ecb6a48a64bde8ba5cbd8a5e4897cf7d2db5cfb67eee31163583dd0577`。采用 Gowin Education 1.9.11.03、GW1NSR-LV4CQN48PC6/I5、系统时钟 16 MHz、RF 地址预算 20 ns、place 2、route 1。全程未调整物理布局、布线参数、种子、板级 PLL 或时序例外。

双数值按 CPU / 整机排列。完整译码包含交换和门控，统计所有仅依赖两组指令 RAM 输出及 PC[1] 的 LUT，跨越 CPU 层级。扩展译码还计入混合阶段状态或响应有效信号的 LUT。RF 是寄存器堆读地址路径按半周期折算的频率。Fmax 为整机报告值。[完整数据](asic_v6.1.4_bdd_lut.csv) 包含两种口径、CPU 和整机各项资源、原语网表摘要、跑分对应关系及按 Fmax 折算的 CoreMark。

| 方案 | 完整 / 扩展 LUT | 本步 Δ完整 | 对正式 Δ完整 | LUT | CLS | LUT+ALU+MUX | RF MHz | Fmax MHz |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 正式 D6 | 170 / 195 | — | 0 | 441 / 671 | 275 / 425 | 572 / 861 | 25.610 | 18.420 |
| F 通用 | 211 / 232 | — | +41 | 480 / 716 | 314 / 448 | 611 / 906 | 27.758 | 16.018 |
| F 回放 | 211 / 232 | 0 | +41 | 480 / 716 | 302 / 446 | 611 / 906 | 26.685 | 16.823 |
| F D3 | 197 / 218 | −14 | +27 | 467 / 702 | 294 / 439 | 598 / 892 | 26.149 | 16.861 |
| F D4 | 197 / 218 | 0 | +27 | 467 / 702 | 294 / 439 | 598 / 892 | 26.149 | 16.861 |
| F D5 | 196 / 217 | −1 | +26 | 466 / 701 | 299 / 436 | 597 / 891 | 25.179 | 17.182 |
| F D6 局部 SAT | 196 / 217 | 0 | +26 | 466 / 701 | 299 / 436 | 597 / 891 | 25.179 | 17.182 |
| F D6 扩窗 | 194 / 215 | −2 | +24 | 464 / 699 | 297 / 438 | 595 / 889 | 25.031 | 16.057 |
| **F D6 最终** | **188 / 209** | **−6** | **+18** | **458 / 693** | **294 / 432** | **589 / 883** | **25.418** | **16.237** |
| G 通用 | 211 / 235 | — | +41 | 476 / 720 | 309 / 450 | 607 / 910 | 25.432 | 16.102 |
| G 回放 | 211 / 235 | 0 | +41 | 476 / 720 | 300 / 450 | 607 / 910 | 25.049 | 16.842 |
| G D3 | 190 / 214 | −21 | +20 | 460 / 699 | 294 / 433 | 591 / 889 | 25.028 | 16.003 |
| G D4 | 185 / 209 | −5 | +15 | 456 / 694 | 301 / 437 | 587 / 884 | 25.015 | 16.026 |
| G D5 | 185 / 209 | 0 | +15 | 456 / 694 | 301 / 437 | 587 / 884 | 25.015 | 16.026 |
| G D6 局部 SAT | 185 / 209 | 0 | +15 | 456 / 694 | 301 / 437 | 587 / 884 | 25.015 | 16.026 |
| G D6 扩窗 | 184 / 208 | −1 | +14 | 455 / 693 | 292 / 438 | 586 / 883 | 25.521 | 16.477 |
| **G D6 最终** | **183 / 207** | **−1** | **+13** | **454 / 692** | **296 / 432** | **585 / 882** | **25.151** | **16.080** |

各行 FF 50 / 178、ALU 32 / 67、专用 MUX 99 / 123、BSRAM 2 / 8、DSP 0 / 0。CPU CLS 含与其他模块共享的单元。所有行通过 RF25 及系统 16 MHz 验收。板级 PLL 保持 27 MHz，所有方案的整机 Fmax 都低于 25 MHz，未上板。

## 收益从哪里来

- 通用 RTL 重新映射后的起点均为 211 LUT。正式版由针对 LUT4 的 C4 字段网络和 D1/D2 进入后端，起点为 181 LUT。G 的后端省 28 个，正式版的后端省 11 个。G 多省的 17 个 LUT 只弥补了初始 30 个差距的一部分。目标若为 169，G 还需减少 14 个。
- 原样回放保持逻辑不变，CPU CLS 分别少 12、9 个。D3 以后以回放为对照。最终 F 的 CPU / 整机 CLS 净少 8 / 14，G 净少 4 / 18。G 扩窗的 CPU CLS 最低，最后一步又少 1 个 LUT，同时 CPU CLS 增加 4 个。
- D3 在全部输出逐位严格相等的条件下做替代，F 和 G 分别省 14 和 21 个。D4 引入联合掩码之后，G 额外省 5 个。D5 使用互不重叠的输入集合做局部分解，F 检查 33 个窗口和 26 组候选，省 1 个。G 检查 19 个窗口，支持集预筛后没有候选。
- D6 局部搜索分别检查 22、19 个窗口，均未产生需送 SAT 的候选。每窗最多加入 24 个可复用信号后，F 在 828 个窗口中求解 11 个 SAT 实例，省 2 个。G 在 461 个窗口中求解 19 个，省 1 个。最后扩大跨节点替代范围，按逻辑深度与扇出选择读地址驱动。搜索有边界，结果不代表数学下限。

## 逐层核对整机 LUT

| 方案 | CPU 内纯译码 | CPU 外纯译码 | CPU 内其他 | CPU 外其他 | PNR 与 VO 差额 | 整机 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 正式 D6 | 169 | 1 | 272 | 225 | 4 | 671 |
| F D6 | 183 | 5 | 275 | 226 | 4 | 693 |
| G D6 | 175 | 8 | 279 | 226 | 4 | 692 |
| G 相对正式 | +6 | +7 | +7 | +1 | 0 | +21 |

以布线原语的驱动层级与完整译码锥求交集。三组整机 PNR 报告都比 VO 中可见的 LUT1～LUT4 多 4 个，无法从 VO 确定这 4 个的归属，单列差额。G 比正式版多 13 个纯译码 LUT，另多 8 个其他 LUT。CPU 层级共多 13 个，里面只有 6 个计入纯译码。CPU 外的纯译码 LUT 仍属于本次优化范围。层级变化本身无法证明具体功能增加。

## 接口和证明

原 D6 对 D2 的 32 位标准化指令做绑定，保留 34 个交换与门控 LUT。F、G 的反相、半字选择、字段门控已经部分融合，无法套用这一边界。[新入口](../../script/fpga/bdd_lut.py) 将两个物理半字和 PC[1] 放入同一 BDD。按同一逻辑指令检查两种半字位置。完整输出中 F 有 80 路、275 处外部连接，G 有 69 路、284 处。各含 10 根寄存器堆读地址线。正式 D6 的 57 路逻辑输出最后共用 56 个物理驱动。没有为了对齐路数删掉消费端。

- 分别提取六种阶段的单路和联合掩码。EX 同时覆盖两种响应状态，迭代保留任意计数。两份网表的 `execute_FazySrc_pcAdd_7` 在单路投影达到 48 个反例后仍未收敛，均将该输出全域保留。其余输出完成投影。这个保守处理可能损失优化机会。没有按操作码排除异常值。
- 本机搜索使用实验目录内的临时 C++ BDD 加速器（MinGW-w64 GCC 16.2.0，x64，`-std=c++17 -O3 -shared -static`）计算投影与替代候选。初次尝试达到临时节点上限。改为回收临时节点，并对兼容性判断做短路遍历。最终脚本保留 Python 实现，可从头计算，无需加载本地 DLL。对完整候选重新用 Python BDD 回放。没有对纯 Python 版从头搜索单独计时。
- Z3 与独立 Yosys SAT 复核两套单路和联合掩码。故意加入半字位置依赖以及翻转 RF 驱动的四个负对照均被拒绝。14 个替换或回放网表逐项检查外部单元、连接、逻辑函数、导出模块及下游消费端。每次重新综合布线，复核 SDC、CST 和 TCL。
- 17 组 VO 分别执行取指与混合 RVC 测试，覆盖 100 次取指、48 次 x28 写入和 27 次跨字取指。跑分采用 Verilator 与索引式 LUT 模型，不含 SDF 延迟。按去掉创建时间并统一换行的 VO 及 JTAG 包装文件核对 SHA-256。F D4 与 F D3 相同，F 局部 SAT 与 F D5 相同，G D5 和 G 局部 SAT 与 G D4 相同。13 份不同网表分别执行两项固件，4 份完全相同的网表复用对应计分结果。

## 跑分

| 固件 | 计分周期 | 含启动周期 | 每 MHz |
| --- | ---: | ---: | ---: |
| CoreMark RV32IC Zmmul `-O3` | 700,598 | 730,287 | 1.427352 CoreMark |
| Dhrystone 100 次 | 73,826 | 77,449 | 0.770937 DMIPS |

按整机 Fmax 折算，正式 D6 为 26.292 CoreMark，F D6 为 23.176，G D6 为 22.952。实际板级 27 MHz 未通过时序，不提供该频点成绩。

## 复现

从空构建目录按[上轮命令](asic_v6.1.4_bdd.md)生成 `$raw`、`$u` 和 F、G，执行到 `bdd_test.py`。若使用已有 F、G，复制各自的 `MuraxJtag.v`、`stats.json`、`phase.log`、`decoder.v`，并保留同一轮 `B/boundary.json` 和 `fields/functions.json`。本轮使用该方式，基准重新从同源 C2 构建。

```powershell
$u = 'build/unified'
$gw = 'C:/Gowin/Gowin_V1.9.11.03_Education_x64/IDE/bin/gw_sh.exe'
New-Item -ItemType Directory build/d6ref | Out-Null
Copy-Item $raw build/d6ref/raw -Recurse
python -B script/fpga/rvc_d6.py build/d6ref build/reference --gowin $gw
python -B script/fpga/unified_measure.py $u $raw F G --target fpga
foreach ($k in 'F','G') {
    foreach ($action in 'care','start','finish','route') {
        python -B script/fpga/bdd_lut.py "$u/$k" "build/$k" $action
    }
}
python -B tests/asic/bdd_lut_test.py --masks
python -B tests/asic/bdd_lut_test.py
```

使用上轮同一组 `build/isa/rtl/rvc/images.hex` 和 `build/asic_v614_rvc_d6_soc/bench` 下的两份固件。以下按相同分组复现短测与计分，分组之间可独立运行。

```powershell
$fast = '../asic612-rtl-d/build/tester/prim_fast.v'
$groups = [ordered]@{
    early  = 'F F_control F_d3 G G_control G_d3'
    finalF = 'F_d6 D6'
    finalG = 'G_d6'
    extraF = 'F_d5 F_d6wide'
    extraG = 'G_d4 G_d6wide'
}
foreach ($name in $groups.Keys) {
    $cases = $groups[$name].Split(' ')
    python -B tests/asic/unified_sim.py --mapped --out "build/$name" --stages @cases --fast $fast --bench-all
}
foreach ($k in 'F','G') {
    python -B tests/asic/unified_sim.py --mapped --out "build/short$k" --stages "${k}_d4" "${k}_d5" "${k}_d6sat" "${k}_d6wide"
}
python -B script/fpga/bdd_lut_report.py build docs/asic_reports/asic_v6.1.4_bdd_lut.csv build/early build/finalF build/finalG build/shortF build/shortG build/extraF build/extraG
```

输出包为 `build/AsicNano-V6.1.4-FG-LUT.zip`，含 F、G 通用 RTL、逐步原语 Verilog、独立译码模块、掩码、证明日志、正式 D6 对照和测量记录。实验产物留在本地。
