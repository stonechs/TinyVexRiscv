# AsicNano V6.0.23 下降沿取指版组合优化

2026-12-28，基线 `3216541a`，默认关闭 IRQ，32 位计时器。选择标准为 FPGA 布线占用下降、25 MHz 检查通过、相同固件跑分不退。组合方案满足这三项，只用于 `exp/asic6023-iram`。未修改正式 AsicNano、板级公共约束或 PLL。

## Scala 实现

[FazyDatapath.scala](../../src/fazy/scala/FazyDatapath.scala) 中的三处变化共同构成本次对照。

- Load 低字节原来逐位先做 4 次普通结果与 RAM 数据选择，再做 3 次地址选择。现在先用 3 个专用 MUX 按地址选字节，最后用普通逻辑选择 Load 或普通结果。8 位的显式专用 MUX 从 56 降为 24。窄计时器路径和高 24 位未改。
- 移位首拍直接装入 N，后续递减，计数为 1 时执行最后一步。移 0 位在首拍完成。沿用原来的 5 个计数 FF。
- 高半乘法运行时 `index = ~count`，用 `index == 0` 检测最后的排空拍。首拍也选位 0，必须保留 `running` 限定。乘法计数初值、提前结束和 RS1 自动映射保持不变。

## FPGA 布线对照

Gowin Education 1.9.11.03，GW1NSR-LV4CQN48PC6/I5。两版使用同一个 [25 MHz 分阶段 SDC](../../script/asic/iram_yrx_25.sdc)，布局 0、布线 1。下表从各自生成的 Verilog 重新布线。

| CPU / 整机 | 基线 | 组合方案 | 变化 |
|---|---:|---:|---:|
| LUT | 266 / 495 | 271 / 504 | +5 / +9 |
| FF | 55 / 182 | 55 / 182 | 0 / 0 |
| ALU | 32 / 67 | 32 / 67 | 0 / 0 |
| 专用 MUX | 178 / 202 | 146 / 170 | −32 / −32 |
| **LUT+ALU+MUX** | **476 / 764** | **449 / 741** | **−27 / −23** |
| **CLS** | **247 / 394** | **240 / 383** | **−7 / −11** |
| DSP | 0 / 0 | 0 / 0 | 0 / 0 |
| BSRAM | 2 / 8 | 2 / 8 | 0 / 0 |

CPU LUT、FF、ALU、BSRAM 取综合层级 `system_cpu`，整机取布线报告，专用 MUX 按 `.vo` 实例统计。合计用于比较实例数。整机 CLS 以 Gowin 报告为准。CPU CLS 按 `.db` 与 `.vo` 位置去重估算，基线独占 208、共用 39，新版独占 209、共用 31。整机分别有 3 和 1 个位置未归属，不能将 CPU 变化解释成独占位置减少 7 个。

## 25 MHz 验收和限制

| 分阶段约束下的整机结果 | 基线 | 组合方案 |
|---|---:|---:|
| Gowin HTML Fmax，MHz | 23.657 | 29.170 |
| 建立路径表最小余量，ns | −1.135 | +2.860 |
| 保持路径表最小余量，ns | +0.709 | +0.594 |
| 建立 / 保持违例端点 | 19 / 0 | 0 / 0 |
| 建立 / 保持 TNS，ns | −11.908 / 0 | 0 / 0 |

初次沿用布局 2、布线 1，25 MHz 下整机从 394 降至 380 CLS，但新版 Fmax 27.079 MHz 的同时仍有 1 个建立违例，TNS 为 −0.632 ns，未采用。保留所有时序检查，改用布局 0、布线 1。布局 0、布线 2 交叉验证同样得到 383 CLS、27.559 MHz 和零违例。不同布局会改变基线频率，不能把单次 Fmax 差值视作架构提速。

时序文件只用于 40 ns 目标评估。板级输入和 PLL 定义仍为 27 MHz，Gowin 给出 TA1123。公共 SDC 原样构建时两版分别为 390 / 383 CLS、16.832 / 16.772 MHz。若采用分阶段约束、27 MHz、布局 2 和布线 1，两版分别为 386 / 384 CLS、26.828 / 27.164 MHz，建立违例端点为 6 / 4。**未通过 27 MHz 签核，也未进行实板测试。**

- 指令 RAM DO 到执行和访存，寄存器堆 DO 到取指地址均使用建立 2、保持 1。报告中相应关系为 60 ns 和 −20 ns。按 SDF 追踪，指令 RAM 的 221 个上升沿端点中 179 个落入第一组，10 个寄存器堆地址和 32 个加载器端点仍按半周期检查。第二组为 64 个寄存器堆输出可达的 55 个地址和 PC 引脚。
- 唯一新增的建立假路径限定为乘移状态 Q 经 `execute_FazySrc_rs*/F` 到取指地址。新版 `rs_s8` 在 EX 无效时输出 0，令 `rs_s0` 的 I3 为 0，关闭该选择。EX 有效位到指令 RAM 地址仍检查。此结论限当前网表的稳态门控，未验证切换毛刺。
- 在随机仿真中，取指成功后强制首个上升沿的 `FazyPipeline_di` 为 X，保留寄存器堆译码路径。18,001 次取指包含 3,192 次重定向取指，另有 5,831 次请求被拒和 1,058 次目标重试。与常规仿真的事件逐行一致。

## 两套标准单元库

对同一份新生成的 `MuraxJtag.v` 做 Yosys + ABC 映射。取整后相减，基准门分别为 NAND2_X1 和 NAND2X0_RVT。排除 6 个 SP、PLLVR 和 GW_JTAG。单列时另排除 32×32 寄存器堆，展开时映射为标准单元。未做 ASIC 物理实现。

| GE，CPU / 整机 | 基线 | 手改 Verilog 初筛 | Scala 重建 | 重建相对基线 |
|---|---:|---:|---:|---:|
| Nangate45 单列 | 1834 / 3435 | 1749 / 3350 | 1879 / 3479 | +45 / +44 |
| Nangate45 展开 | 15473 / 17082 | 15390 / 16999 | 15483 / 17092 | +10 / +10 |
| SAED32/28 RVT SS 单列 | 1613 / 3061 | 1662 / 3111 | 1662 / 3111 | +49 / +50 |
| SAED32/28 RVT SS 展开 | 12555 / 14010 | 12581 / 14036 | 12257 / 13712 | −298 / −298 |

初筛的 Nangate45 单列 CPU 节省 85 GE 没有复现。生成 RTL 中计数递减的中间线、低字节赋值结构和 MUX 编号与手改网表不同。两轮使用相同的 Liberty 文件，尚未单独归因各项变化。选择依据为 FPGA 实测。

## 功能和跑分

独立回归通过。Icarus 在 108,978 周期退休 18,000 条指令，6,487 次读、1,219 次写、15,010 次寄存器写回，共 40,716 条事件逐行一致。定向测试覆盖 916 次乘法、198 次移位、延迟 Load、共享加法器、访存和 JTAG。布线网表功能仿真覆盖 902 次反馈、6 次 JALR、35 次访存写回、2,048 次立即数和 99 次真实指令 RAM 取指。常规构建与 25 MHz 布线网表去掉文件头后逻辑一致。独立重建 25 MHz 工程复现了相同网表、383 CLS、29.170 MHz 和零违例，11 条约束均已激活。

Verilator 使用同一份固件，两版 `o3_results.json` 逐字节一致。CoreMark Zmmul -O3 退休 250,881 条，其中乘法 9,468 次。Dhrystone 100 次退休 36,213 条。以下为周期仿真折算，基线 25 MHz 仅用于同频比较。各自 Fmax 折算不代表实板频率。

| 指标 | 基线 | 组合方案 |
|---|---:|---:|
| CoreMark -O3 周期 | 916607 | 916607 |
| CoreMark/MHz | 1.090980 | 1.090980 |
| Dhrystone 100 周期 | 73827 | 73827 |
| DMIPS/MHz | 0.770927 | 0.770927 |
| 25 MHz 的 CoreMark / DMIPS | 27.27 / 19.27 | 27.27 / 19.27 |
| 各自报告 Fmax 的 CoreMark / DMIPS | 25.81 / 18.24 | 31.82 / 22.49 |

## 复现

在干净的实验工作树按项目环境运行。基线和新版分开构建，25 MHz 只在副本中加载本次 SDC。默认板级工程保持不变。若缺少本机的基线固件目录，将复制固件的一行换成 `./script/asic/firmware.ps1 -CoreMarkO3`，并在两版使用同一组二进制文件。基线需使用新版提供的 SDC。

~~~powershell
./script/asic/build.ps1 -SkipArea
$b = 'build/asic_v6023_soc'
Copy-Item -LiteralPath ../asic6023-auto-mux/build/asic_v6023_soc/firmware_o3 -Destination "$b/" -Recurse
$env:MAKEFLAGS = 'VM_PARALLEL_BUILDS=0'
python -B script/asic/benchmark.py $b --coremark-o3
./script/asic/test_shift.ps1
$d = 'build/verify_yrx25'
New-Item -ItemType Directory -Path $d -ErrorAction Stop
Copy-Item -Path "$b/MuraxJtag.v*","$b/gw_jtag.v","$b/MuraxV4.8.44.gprj","$b/rtl" -Destination $d -Recurse
Copy-Item script/asic/iram_yrx_25.sdc "$d/rtl/murax_tangnano4k_jtag.sdc" -Force
$t = [IO.File]::ReadAllText("$pwd/$b/build_gowin.tcl").Replace('place_option 2','place_option 0')
[IO.File]::WriteAllText("$pwd/$d/sta.tcl",$t.Replace('run all',"set_option -gen_text_timing_rpt 1`nset_option -gen_sdf 1`nrun all"))
Push-Location $d
try {
  & 'C:/Gowin/Gowin_V1.9.11.03_Education_x64/IDE/bin/gw_sh.exe' sta.tcl
} finally { Pop-Location }
python -B script/asic/nangate45.py $b --tech nangate45
python -B script/asic/nangate45.py $b --tech saed32
~~~

新版 `MuraxJtag.v` 的 SHA256 为 `90421fd58ecf8453fe95d9586cc056d8d4b20fb9cb20cd0ad5da255e23834192`。布线 `.vo` 从第一个 `module ` 后开始、按 LF 规范化的 SHA256 为 `7306108f05c285380be9f053d9669bb494607fb5df581c20df25ed45a665ce33`。
