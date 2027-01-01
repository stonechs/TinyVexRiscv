# AsicNano V6.1.2 将 C2 乘法译码移到 Scala

2026-12-31，`exp/asic612-scala-c2` 基于 [自动 C 阶段](asic_v6.1.2_auto_c.md) 的 `87eb6f5e`。C2 改变乘法译码取用的指令字段，因此在生成原始 CPU 时确定。关闭后续真值表仍保留 C2。

## 两个独立的选择

- 在 [FazyPipeline.scala](../../src/fazy/scala/FazyPipeline.scala) 中，C2 复用展开指令 `di` 和整数译码的 `op`。OP 类且第 25 位为 1 时，由第 31 至 26 位及第 14 位筛掉不支持的运算，保留 MUL、MULH、MULHSU 和 MULHU。乘移状态机、整数加法器、流水和周期数不变。
- [FazyFetch.scala](../../src/fazy/scala/FazyFetch.scala) 给解压器的首半字和门控原生指令命名。C2 不再直接使用原先的 `execute_NATIVE`，因此 SpinalHDL 会消除这个别名。新增的两个名字只标识已有组合信号。
- [build.ps1](../../script/fpga/build.ps1) 的独立实验参数 `-CompressedEnable -RvcStep m` 可单独构建 C2。默认压缩配置仍保留并行原生译码及原有布局入口，复建的默认 RVC RTL 与上轮无表基线逐字节相同。非压缩路径继续使用原来的整数译码。
- [extract_decode.ps1](../../script/fpga/extract_decode.ps1) 默认生成上述 C2 设计。其 raw 目录的 RTL 与独立构建的 Verilog 逐字节相同。[auto_c.py](../../script/fpga/auto_c.py) 只执行 plain、C4、D1 和 D2 四组。删除了原有 Python 的 mul 改写和 mul_c4 分支。禁止在候选比较器中切换乘法控制，只有展开指令、短指令标志和低立即数可改。回归中即便只给乘法判定多加一层括号也会被拒绝。

## 构建和验证

在新的工作树根目录运行，使用互不覆盖的输出目录。前两条命令可独立使用，完全跳过真值表。

```powershell
./script/fpga/build.ps1 -CompressedEnable -RvcStep m -SkipArea
python -B tests/asic/scala_c2_test.py build/asic_v612_rvc_d_m_soc/MuraxJtag.v
```

独立入口沿用单项实验默认的 27 MHz 板级约束，生成位流，建立违例 186 个、保持违例 0 个。未对该配置放宽约束。下列四组统一采用前一轮 RF25 实验配置，使用 16 MHz 系统时钟与 20 ns 读地址预算，普通布线，未指定物理位置。

```powershell
./script/fpga/extract_decode.ps1 -OutputDirectory build/scala
python -B tests/asic/auto_decode_test.py build/scala
python -B script/fpga/auto_c.py build/scala --out build/scala/final --measure
python -B tests/asic/auto_c_test.py build/scala build/scala/final
```

独立复建原生参考与架构比较使用以下命令，在新的 PowerShell 进程运行。

```powershell
$env:VEX_FF50='state6'
$env:VEX_COMPRESSED='1'
$env:VEX_RVC_STEP=''
$env:VEX_RVC_RF25='0'
$env:VEX_IRQ_STAGE=''
./script/release_v4844/generate.ps1 -Java (Get-Command java.exe).Source -Launcher 'C:/Program Files (x86)/sbt/bin/sbt-launch.jar' -OutputDirectory build/reference -PcWidth 13 -InterruptEnable 0
python -B tests/asic/scala_c2_test.py build/scala/raw/MuraxJtag.v build/reference/MuraxJtag.v
```

独立 SAT 检查覆盖两个半字位置、所有原生编码和所有压缩输入，另以旧设计作参考比较各阶段的架构行为。A/B 提取 728 个组合单元、72 路输出、68 个不同函数和 252 处连接。接回后 2,811 个等价点全部通过。

## 同配置实测

每组独立运行 Gowin 综合及常规布线。完整译码含半字交换和门控。原生参考为本次复建的旧版，不经过真值表。四组新设计始终使用 Scala C2。两列频率分别为寄存器堆读地址等效频率和整机报告值。

| 方案 | 译码 LUT | CPU / 整机 LUT | CPU / 整机 CLS | CPU / 整机 MUX | CPU / 整机 LUT+ALU+MUX | 读地址 / 整机 MHz |
|---|---:|---:|---:|---:|---:|---:|
| 旧原生参考 | 206 | 476 / 715 | 310 / 452 | 99 / 123 | 607 / 905 | 25.069 / 18.214 |
| Scala C2，无表 | 233 | 511 / 746 | 319 / 466 | 98 / 122 | 641 / 935 | 25.328 / 16.000 |
| Scala C2 + C4 | 182 | 453 / 683 | 287 / 436 | 99 / 123 | 584 / 873 | 27.293 / 16.804 |
| Scala C2 + D1 | 181 | 452 / 682 | 286 / 432 | 99 / 123 | 583 / 872 | 25.102 / 17.637 |
| Scala C2 + D2 | 181 | 452 / 682 | 286 / 432 | 99 / 123 | 583 / 872 | 25.102 / 17.637 |

各组 CPU / 整机 FF 50 / 178、ALU 32 / 67、DSP 0 / 0、BSRAM 2 / 8。五组的布线统计和时序均与上次相应记录一致。固定 C2 后，真值表优化节省 52 个完整译码 LUT，CPU / 整机分别省 59 / 64 LUT。与未改 C2 的旧原生参考比较，最终节省 25 个完整译码 LUT。C2 单独增加 27 个译码 LUT，所以保留原生参考入口。D1 和 D2 的 RTL 哈希相同，读地址裕量均为 +0.081 ns。整机仅按 16 MHz 验收。

两种 Scala 路径分别做了 65,536 个原生编码组合和 98,304 个压缩输入的仿真检查，覆盖两个半字位置。原生枚举扫描所有低两位为 11 的主操作码、funct7、funct3，寄存器字段取样。RV32 下有效的乘法编码使用 0x33。原有精简译码将 RV64 的 0x1b 也识别成同一组，迁移保持这个范围外的别名。仅检查本设计的 RV32I + Zmmul + RVC 范围。仿真先切换半字位置和长短指令，令 Icarus 触发两路组合门控。

四组 RTL 均通过回绕、指令 RAM 和混合指令测试，67 个读写事件与旧基线逐条一致。四组布线网表均通过 IRAM 与 RVC 功能仿真。单路、联合掩码、乘法控制越界修改负例及各阶段架构比较均通过。未做实板测试、ASIC GE 评估或物理优化。

Verilator 跑分与旧基线一致。Zmmul CoreMark `-O3` 用 700,598 周期，退休 250,881 条，乘法 9,468 次，1.427352 CoreMark/MHz。Dhrystone 100 次用 73,826 周期，退休 36,213 条，0.770937 DMIPS/MHz。按整机 Fmax 折算，旧原生参考、Scala C2 无表、C4、D1、D2 的 CoreMark 依次为 25.998、22.838、23.985、25.174、25.174。D1 和 D2 共享编译，分别执行两项固件。

[跑分记录](asic_v6.1.2_scala_c2/bench.csv) · [布线数据](asic_v6.1.2_scala_c2/routed.csv) · [生成 RTL 摘要](asic_v6.1.2_scala_c2/manifest.json) · [上轮对照](asic_v6.1.2_auto_c/routed.csv)
