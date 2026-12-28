# Fazy V5.0.33 实验三　DSP 输入编码与第二读口 x0

## 目标与结论

2026-12-27，独立工作树 `D:/2026work/Vex/experiments/fazy-v5033-alu3`，从[实验二](fazy_v5033_alu2.md)提交 `af52b6ce` 开始。正式对照为 `fazy-v5.0.33`（`fb7c1732`）。希望减少 DSP 复用版本的操作数选择成本，保持完整的 32 位计时器、一个 DSP Block 和相同的执行周期。

本轮整机面积最小的是 `packed`，保留原有 RF 读口。相对实验二，整机减少 22 LUT、38 CLS，ALU 和 FF 不变。相对正式版，整机减少 34 ALU、4 Logic 和 9 CLS，增加 30 LUT、15 FF，单次布线 Fmax 降低 1.083 MHz。若优先追求 LUT、FF 或频率，正式版仍有优势。

## x0 的作用

[FazyRegFile](../src/fazy/scala/FazyRegFile.scala) 在初始化时清零 x0，流水控制禁止写 x0。原有第一读口在 U 型指令和跳转时读 x0，JALR 通过第二读口取基地址。新增 x0 对照只改变第二读口和移位量生成。

| 指令 | 第一读口 | x0 对照的第二读口 | 数据用途 |
|---|---|---|---|
| LUI、AUIPC、JAL | x0 | x0 | 常量或 PC |
| JALR | x0 | rs1 | PC 链接值与间接跳转基地址 |
| OP-IMM、Load | rs1 | x0 | 立即数或偏移来自指令 |
| OP、MUL、寄存器移位 | rs1 | rs2 | 两个源操作数 |
| Branch、Store | rs1 | rs2 | 比较或基址及写数据 |

第二读口分别计算 Decode 和停顿时 EX 的地址，原有停顿选择保留。立即数移位时可把第二读口的零与移位量按位或，寄存器移位仍读取 rs2。原来的 5 位二选一和新的按位或加控制都可装入每位一个 LUT4，读地址生成还需要操作码判定。MUL、Store 和寄存器逻辑运算均占用两个读口，无法额外提供 32 位零源。

为单独衡量 x0 的影响，本次构建两组配对对照。基础编码增加 x0 后，整机多 3 LUT 和 5 CLS。共用移位与写数据逻辑后，增加 x0 使整机多 5 LUT 和 12 CLS。CPU 综合统计分别少 1 LUT 和持平。两次均未观察到整机面积收益。Fmax 变化方向不同，不能推断 x0 会提高或降低频率。

## 操作数编码

[下半宏](../src/fazy/scala/ExMulShift.scala)固定使用 SRC1 作为被乘数。[译码与因子生成](../src/fazy/scala/FazyDatapath.scala)用现有逻辑 LUT 的第四种编码生成反码，原 XOR、OR 和 AND 三种编码不变。下表省略实验二为注入进位而保留的最低位。

| 操作 | 下半宏乘数 | C 口有效数据 | 其他处理 |
|---|---|---|---|
| 加法、Load、Store、链接地址 | 1 | 操作数 B | Store 写数据低半字走独立通路 |
| 减法、SLT、关系分支 | 1 | B 的按位反码 | 两个输入的最低位均置 1，右移还原后相当于加 1 |
| XOR、OR、AND 及对应立即数指令 | 0 | 对应逻辑结果 | 乘积为零，直接得到 C |
| MUL、移位 | 原乘数或移位因子低半字 | 0 | 在 SRC2 生成处清零，单独保留移位量 |

BEQ 和 BNE 沿用 XOR 后判零。Store 的地址需要乘数 1，写数据仍来自 rs2。与实验二相比，下半宏 A 口原有的 16 个选择 LUT 和 32 个独立加数处理 LUT 不再以原结构存在。新增的 Store 数据通路、移位量、译码和 C 口选择占用部分资源，净收益以整机报告为准。

`plain` 和 `x0` 使用基础编码。最初把 Store 低字节从 RF 直接接到装载器的 MUX2_LUT5 时，Gowin 在 `murax/wideMux_10` 报 CK3001，两个输入都没有 LUT 驱动。基础编码加了 8 个低字节直通 LUT。失败工程留在 `build/fail_direct`，未计入结果。

`packed` 和 `packedx0` 进一步把移位因子按 8 组、每组 4 位译码。组内译码只用移位下标最低两位，另两个 LUT4 输入接移位使能与 rs2 数据。该组 LUT 在非移位时直接提供 Store 低字节。同时把 PC[10:2] 的选择移到 C 口，用成对 MUX2_LUT5 和 MUX2_LUT6 处理原有的 9 位选择。保留了实验二的 15 个低位 FF 和上半宏 CREG，MEM 停顿时同时保持。

## 综合与布线

GW1NSR-LV4CQN48PC6/I5，Gowin Education 1.9.11.03。采用默认的 DspOutputReg=1、SocDsp=0、IRQ=0、BoundsCheck=0、ExplicitMux2=1，布局和布线选项均为 2。四套结果均与正式版核对顶层、CST、SDC、初始化文件及构建 Tcl。全部占用 8 BSRAM 和 2 个 MULTALU36X18，约束在 DSP_R19[3] 的 A/B 两半。CPU 来自综合 XML，整机来自布线报告，MUX 来自布线后网表。

| 配置 | CPU LUT / ALU / FF | 整机 LUT / ALU / FF | Logic | CLS | MUX5 / MUX6 | Fmax MHz | 27 MHz Setup / Hold ns |
|---|---:|---:|---:|---:|---:|---:|---:|
| 正式 V5.0.33 | 280 / 43 / 66 | 477 / 79 / 196 | 556 | 419 | 162 / 24 | 30.407 | 4.150 / 0.411 |
| 实验二 | 334 / 11 / 81 | 529 / 45 / 211 | 574 | 448 | 162 / 24 | 28.082 | 1.428 / 0.411 |
| plain | 322 / 11 / 81 | 519 / 45 / 211 | 564 | 417 | 153 / 24 | 29.624 | 3.281 / 0.709 |
| x0 | 321 / 11 / 81 | 522 / 45 / 211 | 567 | 422 | 153 / 24 | 30.540 | 4.293 / 0.411 |
| packed | 310 / 11 / 81 | 507 / 45 / 211 | 552 | 410 | 154 / 33 | 29.324 | 2.936 / 0.567 |
| packedx0 | 310 / 11 / 81 | 512 / 45 / 211 | 557 | 422 | 154 / 33 | 28.674 | 2.162 / 0.565 |

四套均满足 27 MHz。基础编码的最紧建立路径从 FazyPipeline_saved 到指令 RAM。共用移位与写数据逻辑后，两套的最紧建立路径均从 RF 到指令 RAM。时序来自单次实际布线，未做多种子统计。

## 验证

Icarus 四套各通过 20 项定向回归，退出码均为 0。最终源码重新生成的 plain 和 x0 两份 MuraxJtag.v 与首次综合使用的 RTL 分别逐字节一致。

[新增 RF 测试](../tests/fazy/encoded_rf_tb.v)写入非零寄存器值，实际驱动同步读口。测试令 Decode 改为另一对寄存器，EX 留在原指令，核对 3584 组立即数移位、算术逻辑、乘法及寄存器移位结果。另有 20480 组 RF 地址选择检查、18496 组 EX/MEM 和访存检查、107520 次 DSP 时钟与使能检查、2048 次乘法边界与停顿检查。Store 测试按新编码检查乘数 1，同时逐位检查写数据。

四套 Verilator 仿真的 results.json 与 V5.0.33 默认版逐字节相同。CoreMark 用 345058 周期，退休 250881 条指令，RAW 停顿 62563 周期。Dhrystone 100 次用 47816 周期，退休 36213 条指令，RAW 停顿 6501 周期。以下为仿真短测折算，CoreMark 未达到正式计分要求的 10 秒。

| 配置 | CoreMark/MHz | 27 MHz CoreMark | Fmax CoreMark | DMIPS/MHz | 27 MHz DMIPS | Fmax DMIPS |
|---|---:|---:|---:|---:|---:|---:|
| plain | 2.898064 | 78.25 | 85.85 | 1.190296 | 32.14 | 35.26 |
| x0 | 2.898064 | 78.25 | 88.51 | 1.190296 | 32.14 | 36.35 |
| packed | 2.898064 | 78.25 | 84.98 | 1.190296 | 32.14 | 34.90 |
| packedx0 | 2.898064 | 78.25 | 83.10 | 1.190296 | 32.14 | 34.13 |

## 复现

在本实验提交的空构建目录下运行。工具链见[环境记录](environment.md)。不设置 FAZY_MAC_ENCODE 时沿用实验二的路径。构建脚本按配置写入独立目录。单独测试时务必指定对应的生成 RTL。

```powershell
$env:OSS_CAD_SUITE="$env:LOCALAPPDATA/oss-cad-suite"
$env:GOWIN_IDE='C:/Gowin/Gowin_V1.9.11.03_Education_x64/IDE'

$env:JAVA_TOOL_OPTIONS='-XX:ActiveProcessorCount=2'
$env:FAZY_TIMER_LOW=$null
$env:FAZY_DSP_ADD='1'
foreach ($name in 'x0','plain','packedx0','packed') {
    $env:FAZY_MAC_ENCODE=$name
    ./script/release_fazy/build.ps1 -Version 5.0.33
    $dir="build/v5033_socdsp0_dspadd_${name}_soc"
    python -B script/release_fazy/test_dsp.py --version 5.0.33 --rtl "$dir/MuraxJtag.v"
    python -B script/release_fazy/benchmark.py $dir
}
```

## 归档

本地标签 `exp/fazy-v5033-alu3` 标识实验提交。实验工作树保留 build/ 下的工程、位流、报告与测试日志。未测试 IRQ 和外部写回，未上板，未合入正式分支或推送。

| 配置 | 位流 SHA-256 |
|---|---|
| plain | `921987821b39eec80b99ce2ba98e491645b70d08aad2c964d8e54377465bac3e` |
| x0 | `cdd3922b8a77f8d188a3bfd729870bfeffa3867ca6921cce617013476f0c8731` |
| packed | `4cbe168d232d6571cdc668e655788e48742316611978ba16adffa14f0cd5817e` |
| packedx0 | `65e9fe972d1390cd996cd830c2071a9cef915fd690ee7e0823cbb1d4d0aec02e` |
