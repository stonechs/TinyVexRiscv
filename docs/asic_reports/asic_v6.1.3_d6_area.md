# AsicNano V6.1.3 · D6 真值表化简后的 ASIC 面积

2026-12-31，基于 `c06daf36` 的 PC13、RV32IC + Zmmul、无中断版本。构建入口 `./script/fpga/build.ps1 -CompressedEnable` 现在将最终 `D6.v` 交给 Yosys，默认映射 Nangate45。`-SkipArea` 可跳过评估。RVI、旧 E 和中断配置仍使用各自的分层 RTL。本次复用了 [V6.1.3](asic_v6.1.3.md) 已验证的 FPGA 输入和固件，未重新生成 FPGA 位流。

## 结果

每格为 CPU / 整机的整数 GE，整机已包含 CPU。RF 指 32×32 位双读单写寄存器堆。三种输入使用相同的工艺库、ABC 参数和面积核算规则。

| 工艺 | RF | Scala C2 | 映射后对照 | D6 | D6 相对映射后对照 |
|---|---|---:|---:|---:|---:|
| Nangate45 | 单列 | 1988 / 3662 | 2039 / 3693 | **2074 / 3732** | +35 / +39 |
| SAED32/28 RVT SS | 单列 | 1868 / 3399 | 1898 / 3451 | **1943 / 3509** | +45 / +58 |
| SkyWater 130 HD | 单列 | 2077 / 3723 | 2071 / 3678 | **2098 / 3691** | +27 / +13 |
| Nangate45 | 展开 | 15449 / 17123 | 15492 / 17146 | **15453 / 17111** | −39 / −35 |
| SAED32/28 RVT SS | 展开 | 11654 / 13185 | 11895 / 13448 | **11869 / 13434** | −26 / −14 |
| SkyWater 130 HD | 展开 | 16086 / 17732 | 16126 / 17733 | **16095 / 17688** | −31 / −45 |

C2 是原报告采用的分层 RTL。映射后对照取自 D2 之后、D3 之前的 `opt/runs/control.v`，译码器为 181 LUT。D6 取最终交付的 170 LUT 译码器所在的整机网表。对照与 D6 经过相同的层次恢复和寄存器堆处理。最后一列按显示的整数作差。

从同一映射阶段比较，D6 在 RF 单列时增加 27 至 45 个 CPU GE，在 RF 展开时减少 26 至 39 个 CPU GE。RF 展开会重新映射整个逻辑网络，其中包含读口选择器和写译码。两种统计方式下的差值不能直接归因于寄存器本身。对照 C2 时还包含 Gowin 对整个板级设计的映射影响。若目标是评估实际交付的 FPGA 逻辑，使用 D6。若目标是比较直接从 Scala 生成的 ASIC 实现，保留 C2 对照。

## 输入与核查

- 最终输入为 `D6.v`、`gw_jtag.v`。本次 `D6.v` 的 SHA-256 为 `b71cb103a982ac7384ffcb0d8043c28c01f8b17e0cf9cfbadb50a6051098872a`。
- [适配脚本](../../script/asic/d6_area.py)在临时副本中检查两块 SDPB 的端口、参数、写地址、写数据、读写使能和时钟。两块 RAM 复制同一写口，各提供一个读口。适配后用一份 32×32 存储器，上升沿同步读、下降沿写，地址为原端口的位 9 至 5。常量禁用的全局复位原语被移除，INV 改用行为模型。保留原始 LUT 真值表与数据通路。
- Yosys 0.71+50 按实例前缀 `murax__H__system_cpu__H__` 重建 `VexRiscv`，再展开原语行为模型。沿用 [标准单元映射](../../script/asic/nangate45.ys)的两种 RF 统计方式。单列时核对唯一的 32×32、2 读 1 写存储器。展开时把存储和端口逻辑一起映射。六块 SP、PLLVR 和 GW_JTAG 均不计入 GE。按各库最小 NAND2 归一化，未做 ASIC 物理布局或时序签核。
- 使用现有 Verilator 板级台架仿真适配后的设计。仿真环境补回原厂库引用的常量 GSR 并复用库中的 INV，双态 LUT 采用 INIT 索引。CoreMark Zmmul `-O3` 为 700,598 周期、1.427352 分/MHz，Dhrystone 100 为 73,826 周期、0.770937 DMIPS/MHz，均与基线相同。这是映射前的功能仿真，未上板。

## 复现

已有 D6 构建目录或解压的 V6.1.3 交付包时，以下命令无需再运行 Gowin。输出写入指定目录下的各工艺子目录，省略 `--out` 时写入输入目录。

```powershell
$d = 'build/asic_v613_rvc_d6_soc'
foreach ($tech in 'nangate45','saed32','sky130') {
    python -B script/asic/nangate45.py $d --tech $tech --out build/area_d6
    python -B script/asic/nangate45.py $d --tech $tech --source rtl --out build/area_c2
}
```

默认自动识别 D6，亦可显式传入 `--source d6`。D6 模式缺少网表或 RF 形状不匹配时会报错。C2 对照需要完整构建目录中的分层 RTL、寄存器堆初始化和板级源文件。每个 D6 工艺目录保留 `d6_asic.v`、`yosys.log`、`logic.json`、`with_rf.json` 和 `area.json`。最后一项记录来源、输入哈希、适配文件哈希及面积核算。

完整回归使用同版本 RVI 和 D6 构建目录及其 `_work` 下的对照网表。

```powershell
python -B tests/asic/d6_area_test.py --all-tech
```
