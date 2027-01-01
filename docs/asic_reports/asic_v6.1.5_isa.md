# AsicNano V6.1.5 压缩指令一致性回归

2027-01-01，正式标签 `asic-v6.1.5`，硬件提交 `a1b8a3f2`。PC13、8 KiB 指令 RAM、4 KiB 数据 RAM、RV32C 和 Zmmul 开启，IRQ 关闭。使用[固定版本的四套测试源码](../../tests/asic/isa/upstream.json)，重新编译固件。C2 测试对象为分层 SoC RTL，F2 测试对象为 Gowin 布线后、恢复层次名称的整机网表。未改动 CPU 或位流。

[逐固件 SHA-256、结果、编号和周期](asic_v6.1.5_isa.csv) · [逐指令形式化结果](asic_v6.1.5_formal.csv) · [构建与时序报告](asic_v6.1.5.md)

## 实测范围

| 来源 | 检查内容 | C2 | F2 |
|---|---|---:|---:|
| riscv-tests | 43 份 RV32UI、4 份乘法 | 45/47 | 45/47 |
| riscv-tests RV32UC | 使用 RV32 包装宏，跨边界长指令放在 0x0FFE，写数据放入 DMEM | 1/1 | 1/1 |
| 本地混合指令 | 跨字 AUIPC、乘移、奇数 JALR、链接地址、分支 | 1/1 | 1/1 |
| riscv-arch-test | 8396 个 ACT4 整数运算向量，原编码与允许 C 编码各 48 份 | 96/96 | 96/96 |
| riscv-dv | PyGen 抽样 16 个种子，4096 次运算，两种编码各 16 份 | 32/32 | 32/32 |
| 新增 Zca 专项 | 3030 个 ACT4 数据向量及 97 个本地控制流、NOP 用例，分别从低、高半字执行 | 60/60 | 60/60 |
| **总计** | 同一组固件分别执行 | **235/237** | **235/237** |

两边的 237 组固件哈希、状态、结果编号和周期逐项一致。前 177 份还与 [V6.1.0 记录](asic_v6.1.0_isa.csv) 一致。RV32UC 返回编号 42，耗时 463 拍。混合固件返回编号 4，耗时 167 拍。两个编号是固件的最终报告值。64 对重编固件的哈希不同，执行拍数和结果编号相同。

### 压缩专项

[生成器](../../tests/asic/isa/zca.py)独立计算期望值，逐项检查反汇编的助记符、16 位编码长度及目标 PC 的低两位。每个位置 3127 个用例，共 6254 次目标指令检查。地址为 `4n` 和 `4n+2` 的两组程序包括不同的对齐填充，比较周期时仅比较同一份固件在两个实现上的结果。

| 每个位置的用例来源 | 指令 | 数量 |
|---|---|---:|
| ACT4 算术、立即数、逻辑、移位 | C.ADD、C.ADDI、C.ADDI16SP、C.ADDI4SPN、C.AND、C.ANDI、C.LI、C.LUI、C.MV、C.OR、C.SLLI、C.SRAI、C.SRLI、C.SUB、C.XOR | 2701 |
| ACT4 访存 | C.LW、C.LWSP、C.SW、C.SWSP | 329 |
| 本地分支 | C.BEQZ、C.BNEZ，各 8 个寄存器，覆盖成立和不成立 | 32 |
| 本地跳转 | C.J、C.JAL，C.JR 和 C.JALR 各遍历 x1～x31，检查奇数地址及链接值 | 64 |
| 本地空操作 | C.NOP | 1 |

ACT4 保留目标操作数和寄存器，访存测试将目标字放在数据 RAM 的 0x2200，保留指令偏移量并据此计算基址。测试使用项目的轻量自检环境。按助记符统计共 26 种，其中 C.NOP 即 C.ADDI x0,0（0x0001）。本轮未覆盖 C.EBREAK 异常行为，未验证特权架构、非法编码陷阱或中断。

### 形式化与豁免

riscv-formal 对 C2 的 EX 至 MEM 做两步有界验证，15 个原生模型和 12 个压缩模型均通过。压缩模型对应上表第一行中除三个移位外的 12 种运算。检查源操作数、写回地址、写使能和结果，其中 7 个固定非零目的寄存器的模型还验证禁止写回不可达。模型哈希和结果与 V6.1.0 一致。F2 本次运行整机功能仿真，其译码消费端 SAT 见正式版构建报告。没有运行完整 Sail、UVM、全核 RVFI 或官方认证流程。

保留两项旧失败，在两份实现中均验证了原始签名。没有新增豁免。

- `rv32ui-ma_data` 在第 91 拍返回 `80000001`，用例 1。非对齐访问超出设计支持范围，半字和字需要自然对齐。
- `rv32ui-fence_i` 在第 50000 拍超时，状态与编号均为零。哈佛架构不支持从数据 RAM 执行自修改代码，未实现 Zifencei。普通 FENCE 测试通过。

### 测试台校正

首次网表测试沿用跑分台，强制释放内部 `resetCtrl_systemReset`。176 份有完成状态的原始固件都比 C2 少 65 拍，唯一超时用例触发相同上限。ISA 模式改从 SoC 输入端驱动复位，保留同步和复位延迟链，重新执行全部固件。未在结果中加减固定补偿。C2 使用 Icarus 和加载口写入 RAM。F2 使用 Verilator、固定哈希的 Gowin 快速模型及 RAM 预装，未回标 SDF，未测试物理 JTAG、板卡或运行频率。

## 复现

在具备[本地工具链](../environment.md)的工作树准备已锁定的 third_party 源码、`build/isa/dvdeps` 和上轮同版的 `prim_fast.v`。下例在新的输出目录运行，子目录中 `third_party`、`script/release_v46`、`docs/asic_reports` 和 `build/isa/dvdeps` 可用只读输入副本。本次使用 `build/isa615`，保留先前的 `build/isa`。

```powershell
$src = (Resolve-Path tests/asic/isa).Path
$design = (Resolve-Path build/asic_v615_rvc_f2_soc).Path
$fast = (Resolve-Path build/area_d6_check/tester/prim_fast.v).Path
Push-Location build/isa615
foreach ($g in 'build_tests','vectors','dv','rvc','zca') {
    python -B "$src/$g.py"
}
python -B "$src/formal.py" $design
# directed 预期返回 1。后面的检查器逐项核对两项旧失败。
foreach ($g in 'directed','act','dv','rvc','c-act','c-dv','zca') {
    python -B "$src/run.py" $g --rtl $design
}
python -B "$src/check_rvc.py"
python -B "$src/routed.py" $design --fast $fast --zca
python -B "$src/check_routed.py"
Pop-Location
```

最终结果位于测试目录内的 `build/isa/paired.csv` 与 `build/isa/formal/results.csv`。
