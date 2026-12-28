# V6.0.21 CPU 资源研究与 248 LUT 实验

2026-12-28 09:41（本机时间）开始。以 `stonechs/VexRiscv` 的 `asic-v6.0.21`（`0fd028c2fd03d590cdba4da0a7761ce93fda34ae`）为基线，实验分支 `exp/asic6021-lut`，工作树 `experiments/asic6021-lut`。保留基线版本号，实验分支提交与正式版分开。

**研究目标**为保持 RV32I + Zmmul、32 位加减法器、原指令周期和 27 MHz 约束，测试能否通过改变计数含义和乘数选择方式，将 CPU 从 252 LUT 降至 250 以内。实验达到 248 LUT，时序改善，但整机多用 5 CLS。以 CPU LUT 为目标时推荐本候选，若以整机 CLS 为目标则保留 V6.0.21。

## FPGA 实测

| 层级 | 版本 | LUT | FF | ALU | BSRAM | DSP | CLS | 全局 Fmax (MHz) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| CPU | V6.0.20 | 254 | 66 | 32 | 2 | 0 | — | — |
| CPU | V6.0.21 | 252 | 66 | 32 | 2 | 0 | — | — |
| CPU | 实验 | **248** | 66 | 32 | 2 | 0 | — | — |
| 整机 | V6.0.20 | 485 | 193 | 67 | 8 | 0 | 408 | 27.089 |
| 整机 | V6.0.21 | 480 | 193 | 67 | 8 | 0 | 406 | 27.300 |
| 整机 | 实验 | **475** | 193 | 67 | 8 | 0 | **411** | **27.676** |

Gowin Education 1.9.11.03，GW1NSR-LV4CQN48PC6/I5，布局选项 2、布线选项 1，默认关闭 IRQ 和越界检查。保留 13 位 PC、32 位计时器、8 KiB 指令 RAM、4 KiB 数据 RAM、USER1 和 USER2。CPU 取综合 `system_cpu` 和布线后网表，整机取 PnR，包含 CPU。

- CPU 少 4 LUT（1.59%），整机少 5 LUT（1.04%）。外围源码未变，Murax 连接逻辑由 107 增至 108 LUT，加载器 RAM 控制器由 37 降至 35 LUT，外围净少 1 LUT。
- CPU 的 LUT4/3/2/1/INV 从 204/30/16/1/1 变成 208/22/16/1/1。专用 MUX2_LUT5/6/7/8 从 172/52/13/2 变成 176/54/14/3。新增 8 个专用选择器不计入 LUT 指标，但要求配对放置。本次整机 CLS 增加 1.23%，不能按 LUT 降幅推算实际占用。
- 控制文件、时钟约束和管脚约束不变。27 MHz 下最小建立余量 0.407 → 0.905 ns，保持余量 0.708 → 0.709 ns。最紧建立路径改为 CPU 的 `FazyPipeline_saved_1_s0/Q` 至 `FazyFetch_pending_s1/CE`。两版建立和保持违例端点均为 0。

## CPU 逐实例归属

[基线清单](asic6021-lut.csv)和[实验清单](asic6021-lut-fast.csv)共 500 项，列出各自 `impl/pnr/MuraxV4.vo` 的行号、实例、INIT 和引脚。按主要用途归类，每个 LUT1–4 和 INV 只算一次。跨功能共享逻辑的归属存在判断空间，差值还包含综合器重新映射。

| 主要功能 | V6.0.21 | 实验 | 变化 |
|---|---:|---:|---:|
| B 端选择 | 40 | 41 | +1 |
| 逻辑运算与比较 | 40 | 40 | 0 |
| A 端与反馈 | 37 | 37 | 0 |
| 加载与写回 | 32 | 32 | 0 |
| 乘移计数与推进 | 32 | 29 | -3 |
| 乘法选位 | 15 | 13 | -2 |
| 分支与乘法归约 | 13 | 11 | -2 |
| 共享译码 | 11 | 11 | 0 |
| 指令与写回暂存 | 8 | 9 | +1 |
| 流水控制 | 8 | 9 | +1 |
| PC 与右移选择 | 6 | 6 | 0 |
| 加减控制 | 6 | 6 | 0 |
| 寄存器堆接口 | 4 | 4 | 0 |
| **合计** | **252** | **248** | **-4** |

逐位实例化的 A、B、逻辑和加载写回仍为 32 + 32 + 32 + 24 = 120 LUT，其余由 132 降至 128。66 个 FF 仍为写回与立即数共用 32、PC 11、保留指令字段 11、计数 5、取指/流水与串行状态 7。没有新增或移除存储。

## [FazyShift 改动](../src/fazy/scala/FazyDatapath.scala)

### 计数器保存剩余步数

旧版首拍把寄存器移位量减一后装入，后续拍再用另一条递减路径。新版首拍直接装 rs2 低五位。立即数移位首拍保留发射时装入的量。后续统一使用 `nextCount = count - 1`，移位和低半乘法在 count 为 1 时完成。仍由原有使能保护发射与暂停。

| 指令 | 旧计数 | 新计数 | EX 拍数 |
|---|---|---|---|
| 移位 0 | 首拍完成 | 首拍完成 | 1 |
| 移位 N > 0 | N−1 至 0 | N 至 1 | N+1 |
| MUL | 首拍后 6/14/30 至 0 | 首拍后 7/15/31 至 1 | 8/16/32 |
| MULH、MULHSU、MULHU | 首拍后 30 至 0，再以 31 排空 | 首拍后 31 至 1，再以 0 排空 | 33 |

乘数选位在运行时使用递减后的值，保持低半乘法从高位向下扫描、高半乘法从低位向上扫描。符号修正由旧 count=0 改为新 count=1。排空拍屏蔽乘数位，避免再次加数。

### 高 16 位分四组选择

基线高 16 位入口使用 8 个 LUT3。实验固定 index[2:1] 分组，组内起点 k 为 16、18、20、22。由 index[0] 和 index[3] 在 k、k+8、k+1、k+9 间选择。前三项用一个 LUT3 和一个 MUX2_LUT5，第四项复用索引 LUT 的连接位置，固定选取原始 rs1 位。四组共享一个 LUT2 判断第四项。入口由 8 个 LUT3 变为 4 个 LUT3 加 1 个 LUT2。综合后其他节点也改变，因此这 3 个局部节省不能与表中净节省相加。

## 方案筛选

下列候选共用一份基线生成文件和同一套约束，目录为 `build/asic_v6021_<代号>`。筛选版直接改生成的 Verilog，在各自目录调用 `gw_sh.exe build_gowin.tcl`。最后两项从 Scala 重新生成。完整仿真和标准单元评估仅针对 genFast。

| 代号 | 方案 | CPU LUT | 整机 LUT | CLS | Fmax (MHz) |
|---|---|---:|---:|---:|---:|
| base | 原样重跑 | 252 | 480 | 406 | 27.300 |
| scan2 | 高半全部用专用选择树并接控制信号 | 256 | 493 | 419 | 27.096 |
| tri0 | 只改变高半选位，按相邻位分组 | 252 | 483 | 420 | 27.011 |
| ctoq | 只改变计数含义 | 252 | 483 | 412 | 27.171 |
| cp3 | 两项合用，组内先用索引高两位 | 248 | 475 | 412 | 27.108 |
| p3210a3210 | 同上，反向配对索引 LUT | 248 | 475 | 408 | 27.076 |
| genTri | 两项合用，按相邻位分组 | 250 | 479 | 416 | 27.030 |
| **genFast** | **两项合用，组内先用索引最高与最低位** | **248** | **475** | **411** | **27.676** |

p3210a3210 的 CLS 比 genFast 少 3 个，时序余量更小，仍比正式版多 2 CLS。另有两种首拍保持写法 ctw、ctgw 因 `wideMux_191` 的 MUX2_LUT5 两端均无 LUT 驱动而报 CK3001，没有计入结果。未放宽约束。

## 跑分

两版的 Gowin Tcl、时序约束、两份 ILP32 固件及 Verilator 5.055 的 `bench/o3_results.json` 逐字节相同。CoreMark 采用 Zmmul，Clang 23.1.5 `-O3 -flto`，仅一次迭代，未达到正式计分时长。Dhrystone 使用 GCC 15.2.0 `-O3 -fno-inline`。总分按仿真周期和给定频率折算，未在板上测量。

| 指标 | V6.0.21 | 实验 |
|---|---:|---:|
| CoreMark 周期 / 退休指令 / 乘法 | 972,637 / 250,881 / 9,468 | 972,637 / 250,881 / 9,468 |
| CoreMark/MHz | 1.028133 | 1.028133 |
| CoreMark @27 MHz / 各自 Fmax | 27.76 / 28.07 | 27.76 / 28.45 |
| Dhrystone 100 周期 / 退休指令 | 81,629 / 36,213 | 81,629 / 36,213 |
| DMIPS/MHz | 0.697242 | 0.697242 |
| DMIPS @27 MHz / 各自 Fmax | 18.83 / 19.03 | 18.83 / 19.30 |

## ASIC 等效门数

FPGA 回归通过后，用 Yosys 0.71+50 和 ABC 映射同一组默认 RTL。按 [Nangate45](asic_nangate45.md) 的 NAND2_X1 和 [SAED32 RVT SS](asic_saed32.md) 的 NAND2X0_RVT 分别折算。RF 单列时不计 32 × 32 寄存器堆及同步读端口，展开时用标准单元实现。整机包括一份 CPU，均排除 6 个 SP、PLLVR 和 GW_JTAG 硬宏。

| 单元库 | RF | 层级 | 组合 GE 旧 → 新 | 时序 GE 旧 → 新 | 总 GE 旧 → 新 | 变化 GE |
|---|---|---|---:|---:|---:|---:|
| Nangate45 | 单列 | CPU | 1,493.67 → 1,516.67 | 391.00 → 391.00 | 1,884.67 → 1,907.67 | +23.00 |
| Nangate45 | 单列 | 整机 | 2,379.67 → 2,402.67 | 1,105.33 → 1,105.33 | 3,485.00 → 3,508.00 | +23.00 |
| Nangate45 | 展开 | CPU | 8,929.67 → 9,006.33 | 6,556.33 → 6,556.33 | 15,486.00 → 15,562.67 | +76.67 |
| Nangate45 | 展开 | 整机 | 9,822.33 → 9,899.00 | 7,270.67 → 7,270.67 | 17,093.00 → 17,169.67 | +76.67 |
| SAED32 | 单列 | CPU | 1,492.83 → 1,504.50 | 291.67 → 291.67 | 1,784.50 → 1,796.17 | +11.67 |
| SAED32 | 单列 | 整机 | 2,426.17 → 2,437.83 | 835.33 → 835.33 | 3,261.50 → 3,273.17 | +11.67 |
| SAED32 | 展开 | CPU | 7,223.00 → 6,673.00 | 5,006.33 → 5,006.33 | 12,229.33 → 11,679.33 | -550.00 |
| SAED32 | 展开 | 整机 | 8,135.17 → 7,585.17 | 5,550.00 → 5,550.00 | 13,685.17 → 13,135.17 | -550.00 |

按原始 Liberty 和网表单元数独立复算通过。两版使用相同的两份库文件，六项输入中仅 MuraxJtag.v 改变。时序 GE 均不变。RF 单列时，两库的 CPU 和整机均增加组合 GE。RF 展开后，SAED32 的 CPU 和整机均减少 550 GE。CPU 的 OA21X1_RVT 减少 332 个、OR2X1_RVT 减少 183 个、MUX41X1_RVT 增加 155 个。展开后的寄存器堆与运算逻辑共同参与 ABC 映射，不能把这 550 GE 解释为计数器本身的节省。未进行 ASIC 布局布线或时序分析。

## 下一轮建议

优先继续研究乘数高半选位的布局。固定当前计数和选位真值表，调换四组与索引 LUT 的配对，再同时检查整机 CLS 和 27 MHz 余量。当前更低 CLS 的候选已接近时序边界。若目标改为 RF 单列的 ASIC 面积，建议先在 V6.0.21 上对比直接按位索引与分组选择的映射，隔离寄存器堆读端口的影响。

## 回归和复现

基线与实验的默认版 Tcl、SDC、CST、板级顶层和两份固件一致。实验 `MuraxJtag.v` SHA-256 为 `c337c5d9347e7ef21c610677e962ee203cd2e8a635a7a6059a2767e275dffea2`。以下从一份新实验检出开始，使用同一版本号，以便运行原有回归脚本。在已有实验工作树中已保留输出，不能直接覆盖历史目录。

```powershell
$base='../../asic_worktree/build/asic_v6021_soc'
$out='build/asic_v6021_genFast'
New-Item -ItemType Directory $out
foreach ($f in 'rtl','gw_jtag.v','MuraxV4.8.44.gprj','build_gowin.tcl','firmware') {
  Copy-Item -LiteralPath "$base/$f" -Destination $out -Recurse
}
./script/release_v4844/generate.ps1 -Java (Get-Command java.exe).Source -Launcher 'C:/Program Files (x86)/sbt/bin/sbt-launch.jar' -OutputDirectory (Resolve-Path $out).Path
Push-Location $out
& 'C:/Gowin/Gowin_V1.9.11.03_Education_x64/IDE/bin/gw_sh.exe' build_gowin.tcl
Pop-Location
$design='build/asic_v6021_soc'
Copy-Item -LiteralPath $out -Destination $design -Recurse
Copy-Item -LiteralPath "$base/firmware_o3" -Destination $design -Recurse
$env:MAKEFLAGS='VM_PARALLEL_BUILDS=0'
python -B script/asic/benchmark.py $design --coremark-o3
./script/asic/test_shift.ps1
python -B script/asic/ff_inventory.py "$design/impl/pnr/MuraxV4.vo"
python -B script/asic/nangate45.py $design --tech nangate45
python -B script/asic/nangate45.py $design --tech saed32
```

- Python 单独枚举四组选择公式的全部 65,536 个高半字和 16 个索引，共 1,048,576 个结果均与直接选位相同。该检查只覆盖选位公式。
- 额外将正式版 `VexRiscv` 重命名为 `RefCpu`，用 Icarus Verilog 与实验 CPU 同时运行，检查随机取指、数据请求、寄存器写回和退休。100,000 拍对照一致，退休 15,843 条，5,749 次加载、1,065 次存储、13,244 次写回。临时对照文件和日志留在实验输出目录的 `ref.v`、`compare_tb.v`、`compare.log`。
- 移位时长 198 次，乘法 916 次（8/16/32/33 拍分别 32/10/190/684 次），分支 10,240 次，比较与逻辑 28,672 次。共享 PC、立即数、固定 EX/MEM、互连、加载器和 JTAG 回归通过。布线后功能仿真通过 902 次反馈与写回、6 次跳转、35 次访存写回及 2,048 次 LUI/AUIPC 写回。未上板。
- 实验保留在本地分支 `exp/asic6021-lut`，提交可用 `git log -1 -- docs/asic6021-lut.md` 查询。未合入正式分支，未推送。
