# AsicNano V6.0.23 指令 RAM 下降沿取指实验

2026-12-28，实验分支 `exp/asic6023-iram`，基线 `1fe3c3eb916374b7446a0f19c24d36e8625ec3cd`。本轮按要求只测量 Fmax，未做时序优化。正式版本保持不变。

## 指令寿命

用四块 SP 的 DO 保存当前指令，取消 EX 指令暂存。默认关闭 IRQ 和越界检查，13 位 PC、32 位计时器，RV32I + Zmmul。独立 CPU 接入的指令存储器必须在下降沿接收命令，CE 无效时保持输出。在 [FazyFetch](../../src/fazy/scala/FazyFetch.scala) 和 [FazyPipeline](../../src/fazy/scala/FazyPipeline.scala) 中按以下时序工作。

| 时刻 | 数据与控制 |
|---|---|
| 上升沿进入 EX | 用当前 DO 读取两个同步寄存器堆端口，PC 和指令保持 |
| EX 各下降沿 | 指令 RAM 禁止读取。移位、乘法、数据请求等待期间保持同一条指令 |
| 上升沿进入 MEM | 保存结果，释放加法器计算 PC+4 或重定向地址。JALR 沿用旧 rs1 |
| MEM 下降沿 | 等待 Load 时不写回、不换指令。就绪时提交旧指令，同时对被接受的取指请求采样地址和更新 PC |
| 接下来的上升沿 | 取指成功标志使新指令发射，阻止其 Load 译码干扰旧 MEM。取指未被接受则等待重试，保留重定向目标所需的输入 |

外部观测寄存器写回和退休指令字段应在下降沿采样。换指令之后，MEM 有效位到下一个上升沿才撤销，组合指令字段此时已指向新指令。可选 IRQ 配置单独保存待重定向地址，默认版未综合这组寄存器。

旧版 29 位中有 12 位与写回字复用，5 位与乘移计数复用。其余 12 个 FF 含 1 个串行进位或填充位。新版保留该位，净减 11 FF。最终网表的 CPU 由 32 位写回与反馈、11 位 PC、5 位计数和 7 位单独的状态或反馈组成。取消写回字的 24 个立即数选择器和计数器的 15 个选择器。立即数字段选择改成组合逻辑。

## FPGA

Gowin Education 1.9.11.03，GW1NSR-LV4CQN48PC6/I5，布局 2、布线 1。CPU LUT、FF、ALU、BSRAM 取综合层级 system_cpu，整机取 PNR。专用 MUX 按布线网表实例统计。整机包含 CPU。

| 资源 | CPU 基线 | CPU 实验 | 变化 | 整机基线 | 整机实验 | 变化 |
|---|---:|---:|---:|---:|---:|---:|
| LUT | 252 | 261 | +9 | 480 | 494 | +14 |
| FF | 66 | 55 | −11 | 193 | 182 | −11 |
| ALU | 32 | 32 | 0 | 67 | 67 | 0 |
| MUX | 239 | 200 | −39 | 263 | 224 | −39 |
| **LUT+ALU+MUX** | **523** | **493** | **−30** | **810** | **785** | **−25** |
| BSRAM | 2 | 2 | 0 | 8 | 8 | 0 |
| DSP | 0 | 0 | 0 | 0 | 0 | 0 |
| CLS | 264* | 255* | −9 | 406 | 402 | −4 |
| Fmax（MHz） | — | — | — | 27.300 | 14.272 | −13.028 |

CPU 的 MUX2_LUT5/6/7/8 从 172/52/13/2 变为 150/35/13/2。LUT+ALU+MUX 是实例数合计，不能折算成面积。带星号的 CPU CLS 由本机 .db 和 .vo 逐位置去重，基线 224 独占加 40 共用，本轮 213 独占加 42 共用。分别还有 4 和 5 个整机 CLS 无法归属。用时序报告核对本轮 150 个位置，包括 81 个 CPU 实例。Gowin 仅直接报告整机 CLS 和整机 Fmax。

27 MHz 约束保持原样。建立余量由 +0.407 ns 降至 −16.514 ns，165 个建立违例端点。最小保持余量 +0.558 ns，保持违例为零。最紧路径由指令 RAM bank 0 DO[6] 经 Load 选择、乘法选位、操作数选择、加法链、计时器启动逻辑至 counter[0] 复位端。下降沿至上升沿预算 18.518 ns，数据延迟 34.970 ns。这是 Gowin 报告的静态路径，尚未证明所有组合条件能同时成立。没有新增时序例外或改布局。位流仅供实验，未在 27 MHz 收敛，未上板。

## 同固件仿真短测

| 指标 | 基线 | 实验 |
|---|---:|---:|
| CoreMark Zmmul -O3 -flto 周期 | 972,637 | 916,607 |
| EX / MEM / 补取 | 665,726 / 250,881 / 56,030 | 665,726 / 250,881 / 0 |
| 退休 / 乘法 | 250,881 / 9,468 | 250,881 / 9,468 |
| CoreMark/MHz | 1.028133 | 1.090980 |
| CoreMark @ 各自 Fmax | 28.07 | 15.57 |
| Dhrystone 100 次周期 | 81,629 | 73,827 |
| EX / MEM / 补取 | 37,614 / 36,213 / 7,802 | 37,614 / 36,213 / 0 |
| 退休指令 | 36,213 | 36,213 |
| DMIPS/MHz | 0.697242 | 0.770927 |
| DMIPS @ 各自 Fmax | 19.03 | 11.00 |

两份固件与基线 SHA-256 一致。差异全部来自补取空拍消失，单位频率性能提高 6.11% 和 10.57%。按 Fmax 折算的总分下降。基线 27 MHz 折算为 27.76 CoreMark 和 18.83 DMIPS，实验版不满足 27 MHz 时序。CoreMark 仅一次迭代，不满足正式计分时长。

## ASIC 等效门数

同一份 RTL，Yosys 0.71+50 和 ABC。按 NAND2_X1 或 NAND2X0_RVT 归一化后四舍五入至整数。两种口径都排除 6 块 SP、GW_JTAG 和 PLLVR。单列时另排除 32×32 寄存器堆，展开时映射为标准单元。未做 ASIC STA 或物理设计。

| 库 | 寄存器堆 | CPU 基线 → 实验 | 整机基线 → 实验 |
|---|---|---:|---:|
| Nangate45 | 单列 | 1,885 → 1,842 | 3,485 → 3,442 |
| Nangate45 | 展开 | 15,486 → 15,421 | 17,093 → 17,030 |
| SAED32/28 RVT SS | 单列 | 1,785 → 1,632 | 3,262 → 3,081 |
| SAED32/28 RVT SS | 展开 | 12,229 → 12,577 | 13,685 → 14,032 |

两套库在寄存器堆单列时均有收益。SAED32 展开时 CPU 和整机总 GE 增加，不能将单列结果外推至全部实现。

## 回归与复现

初版低半 MUL 把 rs2 低 5 位当作首拍结束条件，专项测试在第 1 拍检出。已改用乘法位置判断，保留 8/16/32/33 拍。旧布线测试注入时遗漏了被 Gowin 命名为 APB PWRITE 的指令位 5，已改为驱动四个 SP 的 DO。另增加不强制 DO 的启动测试。

在空实验工作树构建，以下命令使用相同基线固件。修正版原始报告位于 `build/second`，默认目录 `build/asic_v6023_soc` 保存相同构建产物。首轮错误结果隔离在 `build/rejected_first_mul`，不参与比较。修正版 MuraxJtag.v 的 SHA-256 为 `df2e23d62e1b5b3c7626287718d2905e3cedd23f0b414b341adb4e759f010f48`。

```powershell
./script/asic/build.ps1 -SkipArea
$b = 'build/asic_v6023_soc'
Copy-Item -LiteralPath ../../asic_worktree/build/asic_v6023_soc/firmware_o3 -Destination $b -Recurse
$env:MAKEFLAGS='VM_PARALLEL_BUILDS=0'
python -B script/asic/benchmark.py $b --coremark-o3
./script/asic/test_shift.ps1
python -B script/asic/ff_inventory.py "$b/impl/pnr/MuraxV4.vo"
python -B script/asic/nangate45.py $b --tech nangate45
python -B script/asic/nangate45.py $b --tech saed32
```

- Verilator 定向移位通过。Icarus 覆盖 198 次移位时长、916 次乘法、10,240 次分支、28,672 次比较和逻辑、4,096 次 AUIPC、4,096 次立即数、加载延迟、取指拒绝、互连、装载器及 JTAG。
- 无 SDF 的布线网表通过 902 次反馈、6 次跳转写回、35 次访存、2,048 次立即数检查。额外从四块 SP 的实际初始化内容启动，检查 99 次取指和 47 次 x28 写回。
- [随机对照测试](../../tests/asic/iram_trace_tb.v) 分别运行基线和实验 CPU，同种子生成指令，随机插入取指和数据等待。两版分别运行 112,632 和 108,978 拍，按顺序比较 18,000 条退休指令的 PC 和指令字、6,487 次加载、1,219 次存储、15,010 次写回，40,716 条记录完全一致。
- 另在 `build/irqcheck` 对可选 IRQ 生成 RTL，用适配下降沿取指的临时测试台检查中断中复位、重新进入、MRET 和取指等待下的 100 次中断。均通过，IRQ 配置未布线。

使用实验目录运行额外随机对照，参考 CPU 取自保持不变的正式构建。

```powershell
$suite="$env:LOCALAPPDATA/oss-cad-suite"; $env:PATH="$suite/bin;$suite/lib;$env:PATH"; $ide='C:/Gowin/Gowin_V1.9.11.03_Education_x64/IDE'
$tb="$PWD/tests/asic/iram_trace_tb.v"; $orig="$PWD/../../asic_worktree/build/asic_v6023_soc/MuraxJtag.v"
Push-Location $b
foreach ($mode in "test","ref") {
  [array]$files=if($mode -eq 'ref') { @('-DOLD_FETCH',$orig) } else { @('MuraxJtag.v') }
  & "$suite/bin/iverilog.exe" -g2012 -DSYNTHESIS -s iram_trace_tb -o "$mode.vvp" @files "$ide/simlib/gw1n/prim_sim.v" $tb
  if ($LASTEXITCODE){exit 1}
  & "$suite/bin/vvp.exe" "$mode.vvp" > "$mode.trace"; Get-Content "$mode.trace" -Tail 3
}
Pop-Location
```

比较两个 trace 中以 R、W、L、S 开头的记录，忽略末尾的周期汇总和仿真结束消息。
