# AsicNano V6.0.41 可选外部中断

2026-12-30，基于 [V6.0.40](asic_v6.0.40.md) 的 `fe371a13`，在 `exp/asic6040-irqabc` 依次验证 A、B、C。保留原有构建开关。默认不生成中断硬件。PC13 打开中断时使用 A+B+C，其他 PC 宽度保持原来的实现。

## 正式配置

下表为 CPU / 整机。Gowin Education 1.9.11.03 在 GW1NSR-4C 上分别完成布线，CPU CLS 是含共享位置的估算，整机 CLS 来自 PNR。两份布局的约束不同。对照中断优化本身的开销，请看后面的原始约束表。

| 指标 | V6.0.40 和 V6.0.41 默认关闭 | V6.0.41 开启 |
|---|---:|---:|
| LUT | 303 / 516 | 324 / 551 |
| FF | 49 / 177 | 64 / 192 |
| ALU | 32 / 67 | 32 / 67 |
| MUX | 98 / 122 | 98 / 122 |
| LUT + ALU + MUX | 433 / 705 | 454 / 740 |
| CLS | 186 / 328 | 224 / 371 |
| DSP | 0 / 0 | 0 / 0 |
| BSRAM | 2 / 8 | 2 / 8 |
| 整机 STA 目标 | 25.62 MHz | 21.75 MHz |
| 报告 Fmax | 26.382 MHz | 21.990 MHz |
| sys_clk 最差余量 | +0.012 ns | +0.252 ns |
| 建立 / 保持违例 | 0 / 0 | 0 / 0 |

默认构建的二进制位流与 V6.0.40 一致。默认配置沿用上一版同一设计的跑分和三库 GE。中断配置复用下文同一份 RTL 的仿真与 ASIC 评估。板级 PLL 为 27 MHz，两个 STA 目标均不改变板上时钟。中断版未通过 25 MHz 和 27 MHz。

## 设计和结论

1. A 让 PC13 中断版选择六位流水状态。中断和 MRET 都会取消 Decode 发射，因此状态机会进入空闲态。仅用于 MEM 当拍完成的板级配置。
2. B 只在接受中断时写 EPC。跳转取指时，新 irqActive 为 1 就取固定入口 0x20，为 0 就取 EPC。MRET 保持 EPC 到取指完成。对齐后删除 11 个地址 FF。
3. C 将 CPU 的第二级同步结果接到 PMB GPIO 读口，去掉 GPIO 内重复的 2 FF。原始异步输入只进入 CPU 同步器。

未添加使能、事件锁存、嵌套或定时器中断。短脉冲仍可能丢失，持续高电平仍会重入。原 boot.hex 在 0x20 没有 ISR，中断测试使用加载器写入独立程序。板级 PLL 仍为 27 MHz。[后续实板跑分和中断回环测试](asic_v6.0.41_board.md)均通过，未外接中断源。

## 原始约束下的分步对照

Gowin Education 1.9.11.03，GW1NSR-4C，PC13，place 2、route 1，原始 27 MHz 板级 SDC，无紧凑布局。数值为 CPU / 整机。CPU 统计布线 VO 中 system_cpu 实例，CLS 用 cls_audit.py 估算并包含共用位置。整机采用 PNR 总数，MUX 由 VO 统计。所有配置 ALU 32 / 67、MUX 98 / 122、DSP 0 / 0、BSRAM 2 / 8。

| IRQ 版本 | LUT | FF | LUT+ALU+MUX | CLS | 原始 Fmax MHz |
|---|---:|---:|---:|---:|---:|
| 原 base | 320 / 547 | 78 / 208 | 450 / 736 | 235 / 384 | 13.598 |
| A | 325 / 552 | 75 / 205 | 455 / 741 | 243 / 384 | 13.220 |
| A+B | 329 / 557 | 64 / 194 | 459 / 746 | 224 / 374 | 13.822 |
| A+B+C | 324 / 551 | 64 / 192 | 454 / 740 | 236 / 375 | 12.804 |

ABC 整机有 191 个逻辑 FF 和 1 个 I/O FF。与原 IRQ 比，CPU / 整机 FF 减少 14 / 16，LUT 均增加 4，CLS 变化 +1 / −9。原始 SDC 四组均有 160 / 0 个建立 / 保持违例，不能据此判定可用频率。IRQ 关闭的 186 / 328 CLS 使用专用紧凑布局，不作为中断开销的对照。

## 分阶段时序

下表为版本定型前的独立布线对照。正式版中断构建采用 abc21.75 这一组参数。

IRQ 版本对状态位 2 的 D、CE 和 RF 读使能保留半周期检查。生成器按映射网表验证无请求、接受请求、MRET、逐位改变 MRET 编码时的发射条件，并核查其余五位在译码边沿清零。PC 至 EPC 和中断地址至 IRAM 均保留半周期。每次重新布线并校验实际激活约束。最差余量取高扇出表 sys_clk，Fmax 取 HTML，是否通过以全部端点为准。

| 目录 | 目标 MHz | CPU / 整机 CLS | Fmax MHz | 余量 ns | 建立 / 保持违例 |
|---|---:|---:|---:|---:|---:|
| a25 | 25 | 240 / 386 | 22.501 | −2.220 | 39 / 0 |
| ab25 | 25 | 233 / 375 | 21.852 | −3.347 | 53 / 0 |
| abc25 | 25 | 232 / 373 | 22.762 | −4.068 | 39 / 0 |
| abc27 | 27 | 229 / 374 | 21.557 | −5.615 | 55 / 0 |
| abc22 | 22 | 228 / 372 | 21.939 | −0.180 | 2 / 0 |
| abc22r2 | 22 | 228 / 372 | 21.816 | −0.241 | 3 / 0 |
| abc21.75 | 21.75 | 224 / 371 | 21.990 | +0.252 | 0 / 0 |
| abc21 | 21 | 223 / 366 | 22.124 | +1.177 | 0 / 0 |
| g25 | 25 | 223 / 368 | 23.187 | −1.686 | 22 / 0 |
| g25f6 | 25 | 223 / 368 | 22.856 | −1.879 | 30 / 0 |
| g23 | 23 | 223 / 368 | 23.736 | −0.343 | 2 / 0 |
| g22 | 22 | 223 / 369 | 22.557 | −0.465 | 2 / 0 |

g 组只复用 ff50.py 中仍能匹配的三处位置，固定 rs_s0、upperFill_s0、system_fetchRamEnable_s2。g25f6 另设 route_maxfan 6。abc22r2 单独改用 route 2。

abc25 的前 25 条建立路径里有 23 条从 state[5] 到 IRAM AD，另两条从数据 RAM DO[15] 到 PC[11:12]。后两条在 PC 槽固定 state[2]=state[5]=0 后，经 Net.trace 检查不再依赖数据 RAM，保留原检查。第一条详情是 −1.966 ns，不能代表未展开端点的最差余量。未放宽状态控制到取指的路径。21.75 MHz 为已测最高通过点，首条路径是 state[5] 至 IRAM 3 AD[13]。

## 中断版 ASIC 等效门数

同一份 ABC RTL 对照原 IRQ，Yosys 0.71+50 与 ABC。均排除 6 个 SP、GW_JTAG、PLLVR。单列时另排除 32×32 寄存器堆。每格为 CPU / 整机 GE。

| 工艺 | 原 IRQ 单列 | ABC 单列 | 原 IRQ 展开 | ABC 展开 |
|---|---:|---:|---:|---:|
| Nangate45 | 1950 / 3587 | 1809 / 3444 | 15526 / 17166 | 15318 / 16948 |
| SAED32 RVT SS | 1798 / 3272 | 1657 / 3142 | 12214 / 13686 | 11424 / 12914 |
| SKY130 HD | 2011 / 3632 | 1879 / 3488 | 15876 / 17496 | 15805 / 17413 |

## 功能验证

ABC 的 Verilog SHA256 为 `f4714265a795979bd758fd3b0dacb6dce2ea24e0c5ff9cca1fac68ac5c6dc9dc`。首轮编译期间编辑源码导致 AB、ABC 输出与 A 相同，已排除这两组测量并增加 RTL 生成检查。V6.0.41 中断入口生成的 RTL 和二进制位流与实验版 abc21.75 逐字节一致。去除生成信号名中的源码行号变化后，默认无中断、原 base IRQ 和 A 的 RTL 均与各自对照一致。

定向仿真在三档分别通过移位和 MULH 期间请求、短脉冲、GPIO 读回、两次进入和返回，EPC 为 0x1048、0x104c。IRQ 拉低时，ABC 的 CoreMark Zmmul -O3 为 700598 拍、1.427352/MHz，Dhrystone 100 次为 73826 拍、0.770937 DMIPS/MHz，与正式版一致。按 21.75 MHz 折算为 31.045 和 16.768，按该布线 Fmax 21.990 MHz 折算为 31.387 和 16.953。CPU、PMB、加载器、JTAG 和五项布线后功能回归通过，21.75 MHz 网表另跑五项均通过，无 SDF 延时。

## 验证与复现

在新工作树运行以下两组正式构建。脚本会先构建参考网表，再用网表确定时序例外，重新布线并验证目标时钟。省略 `-SkipArea` 时还会运行 Nangate45 映射。

~~~powershell
./script/asic/build.ps1 -SkipArea
./script/asic/build.ps1 -InterruptEnable -SkipArea
$plain = 'build/asic_v6041_soc'
$irq = 'build/asic_v6041_irq_soc'
python -B script/asic/state6_timing.py check $plain --mhz 25.62
python -B tests/asic/state6_timing_test.py $plain
python -B script/asic/state6_timing.py check $irq --mhz 21.75
python -B script/asic/cls_audit.py "$irq/impl/pnr" "$irq/cls.csv"
./script/asic/firmware.ps1 -CoreMarkO3
Copy-Item "$plain/firmware_o3" $irq -Recurse
$env:MAKEFLAGS='VM_PARALLEL_BUILDS=0'
python -B script/asic/benchmark.py $irq --coremark-o3
foreach ($lib in 'nangate45','saed32','sky130') {
  python -B script/asic/nangate45.py $irq --tech $lib
}
~~~

使用 [本机工具链](../environment.md) 的 Icarus Verilog 和 Gowin 仿真库测试中断。独立 CPU 或板级回归测试不注入中断时，须分别把 `areaInterrupt` 或 `irq_pin` 接低。中断专项测试通过 SoC 加载接口写入测试程序。

~~~powershell
$ide = 'C:/Gowin/Gowin_V1.9.11.03_Education_x64/IDE'
$suite = "$env:LOCALAPPDATA/oss-cad-suite"
$env:PATH = "$suite/bin;$suite/lib;$env:PATH"
Push-Location $irq
try {
  iverilog -g2012 -DSYNTHESIS -s irq_state6_tb -o irq_state6.vvp MuraxJtag.v "$ide/simlib/gw1n/prim_sim.v" ../../tests/asic/irq_state6_tb.v
  if ($LASTEXITCODE) { throw 'IRQ test compilation failed' }
  vvp irq_state6.vvp
  if ($LASTEXITCODE) { throw 'IRQ test failed' }
} finally { Pop-Location }
~~~

显式设置 `-IrqStage base`、`a`、`ab`、`abc` 时只做原始约束对照，输出到对应的独立目录。以下 25 MHz 检查为负向测试，预期因建立违例返回非零。

~~~powershell
./script/asic/build.ps1 -InterruptEnable -IrqStage base -SkipArea
foreach ($s in 'a','ab','abc') {
  ./script/asic/build.ps1 -InterruptEnable -IrqStage $s -SkipArea
  $d = "build/asic_v6041_irq_${s}_soc"
  python -B script/asic/route_state6.py $d "build/${s}25" --irq --mhz 25
}
~~~
