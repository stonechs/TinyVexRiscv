# AsicNano V6.0.41 指令一致性首轮验证

2026-12-30，在 AsicNano 工作树 `67643c1e` 使用 V6.0.41 默认 PC13、外部中断关闭的 MuraxJtag。未改 CPU 和 SoC RTL。四个项目均使用[固定版本](../../tests/asic/isa/upstream.json)，生成物保存在 `build/isa`。

## 结论

默认 PC13 配置的项目验收结果为 **109 项通过、2 项豁免、0 项未豁免失败**。两项豁免均来自 riscv-tests。下表保留各测试集的原始通过数。CPU 层的形式化检查独立统计。

整机仿真和 Tang Nano 4K 各运行 111 个固件，各通过 109 个。逐个比对固件 SHA-256、最终状态及详细编号，111 项全部一致。每次下载均在恢复 CPU 前通过 JTAG 逐字节回读。两项失败在原始结果和[逐项对照 CSV](asic_v6.0.41_isa.csv)中保留。不同类型的测试不可相加计算 ISA 覆盖率。

| 上游 | 运行内容 | 整机 RTL | 实板 |
|---|---|---:|---:|
| [riscv-tests](https://github.com/riscv-software-src/riscv-tests/tree/7cd98fb4c6c96ef2b9c98f232a3538d444eb089e) | RV32UI 全部 43 个源文件 | 41/43 | 41/43 |
| 同上 | RV32UM 中的 MUL、MULH、MULHSU、MULHU | 4/4 | 4/4 |
| [riscv-arch-test](https://github.com/riscv/riscv-arch-test/tree/88f032c7bb5cb7c519414e8dcc4c347067aed5de) | 25 条指令的 8,396 个 ACT4 向量 | 48/48 分片 | 48/48 分片 |
| [riscv-dv](https://github.com/chipsalliance/riscv-dv/tree/29bc7a389e21bd8b4abdf9ad072b9e51e6a0311f) | 23 条指令，种子 0–15，每个 256 次运算 | 16/16 分片 | 16/16 分片 |

CPU 层使用 [riscv-formal](https://github.com/YosysHQ/riscv-formal/tree/c992aa61fdfe0846c5ed90324c596202a1c69b76) 的原始指令模型和 Yosys SAT。15/15 条指令通过两步 EX → MEM 检查。每条指令先分别确认写回和禁止写回两类情况均存在可满足的输入，再证明结果。[逐指令形式化结果](asic_v6.0.41_formal.csv)记录了模型 SHA-256、两类可达性和证明结果。

**范围限制**　本轮没有完成 RISC-V 官方架构认证、完整 UVM 随机验证或全核 RVFI 证明。没有测试除法、余数、异常处理、CSR、中断或多核内存排序。板卡使用原版 PLL 27 MHz，先前 25.62 MHz 静态时序结果不变。实板功能通过不代表 27 MHz 时序收敛。

## PC13 项目豁免清单

| 用例 | 原始结果（RTL 与实板） | 豁免条件 | 重新评审条件 |
|---|---|---|---|
| `rv32ui-ma_data` | FAIL，状态 `80000001`、编号 1，RTL 第 91 拍结束 | 固件保证半字按 2 字节、字按 4 字节对齐。当前实现可能静默读错或写错，未提供可靠的非对齐异常处理 | 增加非对齐访存或异常处理，或固件需要非对齐访问 |
| `rv32ui-fence_i` | FAIL，两端状态和编号均为 0，RTL 50,000 拍超时 | 指令和数据 RAM 分离，数据 RAM 不可执行，未声明 Zifencei | 实现 Zifencei 或允许执行数据 RAM 中的指令 |

两项仅在项目验收时标记为 `WAIVED`，不计入 `PASS`，不改变硬件能力或原始测试结论。普通 `rv32ui-fence` 以及自然对齐访存仍须通过。后续配置、固件或失败特征发生变化时须重新核对。编译 C/C++ 时可使用 `-mstrict-align`，汇编和指针访问也须满足对齐要求。

### 非对齐半字读取 ma_data

第 1 项将 s0 置为 `0x2030`，地址 `0x2031` 起的两个字节为 `01 02`。PC `0x14` 的 `lh t2,1(s0)` 应返回 `0x0201`。实板与仿真均返回状态 `0x80000001`、编号 1。以下内部信号来自默认整机 RTL 复测。

| 拍 | 实测 | 结论 |
|---|---|---|
| 76，EX | 地址 `0x2031`，读掩码 `0110` | 地址和访问宽度正确 |
| 77，MEM | RAM 输出和 CPU 的 raw 都是 `0x03020100`，lane 为 1 | 两个目标字节都在本次返回数据内 |
| 77，写回 | bottom 和 second 均为 `0x01`，x7 为 `0x00000101` | 高字节重复选了低字节 |
| 78，EX | `bne t1,t2` 成立 | 转到失败处理 |

根因在 [FazyDatapath.scala 的 FazyDBus](../../src/fazy/scala/FazyDatapath.scala#L77)。低字节按地址低两位选取。高字节 second 只在 lane 为 2 时取 raw[31:24]，其余情况取 raw[15:8]。偏移 1 的高字节需要 raw[23:16]。符号扩展也取自 second，因此 LH 和 LHU 都受影响。这里的 second 还被低字节奇数通道复用，直接修改 second 会同时改变原本正确的低字节。

另用连续两个字 `0x03828100`、`0x07060504` 做诊断，不计入 111 个固件。LH 偏移 0 和 2 分别返回 `0xffff8100`、`0x00000382`，均正确。偏移 1 返回 `0xffff8181`，正确值为 `0xffff8281`。偏移 3 返回 `0xffff8103`，正确值为跨字拼接的 `0x00000403`。LHU 偏移 1 返回 `0x8181`。LW 偏移 1 仅访问了首字。

写入也受影响。[FazySoC.scala](../../src/fazy/scala/FazySoC.scala#L183) 将半字复制到上下两半。向偏移 1 写入 `0xbbaa` 时，掩码为 `0110`，总线数据为 `0xbbaabbaa`，首字读回 `0x03aabb00`，应为 `0x03bbaa00`。SH 偏移 3 和 SW 偏移 1 均没有写第二个字。只修复 LH 首例无法通过上游的跨字读写测试。

当前固件应保证半字和字自然对齐。若要支持非对齐访问，需要处理字内读写重排、跨字的第二次访问以及外设地址限制。若不支持，应考虑在产生写副作用前拦截访问并报告异常。[RISC-V RV32I 访存规则](https://docs.riscv.org/reference/isa/v20240411/unpriv/rv32.html)允许执行环境选择正确完成或报告相应异常，静默返回错误数据仍是待解决问题。

### 自修改代码 fence_i

[RISC-V 规范](https://docs.riscv.org/reference/isa/v20240411/unpriv/colophon.html)将 FENCE.I 列在独立的 Zifencei 扩展中。当前配置未声明该扩展，且数据 RAM 不可执行，故可在本项目验收中豁免此用例。如果后续声明支持 Zifencei 或允许从数据区执行代码，应重新评审豁免。

普通 `fence` 用例通过。上游 `fence_i` 先向数据区写入指令，再执行 `fence.i` 并跳到该数据地址。RTL 第 111 拍 x15 为 `0x2034`，第 112 拍 PC `0x5c` 执行 `jalr t1,a5`，第 114 拍 PC 回到指令 RAM 的 `0x0034`，第 134、156、178 拍再次执行同一跳转。PC13 和分离的指令、数据 RAM 无法执行此处的数据区代码。RTL 50,000 拍超时，实板等待 150 ms 后状态仍为 0。即使单独处理 FENCE.I 译码，也不能消除这个地址空间限制。

## 测试方法和边界

- **定向测试**　保留上游汇编与 scalar 宏，替换启动和退出环境。程序从地址 0 进入，数据从 `0x2020` 开始。先写 `0x2008` 详细编号，最后写 `0x2000` 状态。通过标志为 `0x80000000`。编号为上游 TESTNUM 或该分片的检查数，不能将其当作退休指令数。CSV 的 rtl_ticks 含复位释放后的启动开销。
- **ACT4**　从 I 和 Zmmul 源文件提取加载顺序、数据段常量、操作指令和源/目的寄存器，核对常量与注释、操作总数与 SIGUPD 数。每片最多 175 项，按分片后的 PC 计算 AUIPC，逐项和本地 Python 32 位参考运算比较。覆盖下述 15 条及 SLL/SRL/SRA、SLLI/SRLI/SRAI 和四种乘法。未运行 UDB 和 Sail，未沿用原 ACT4 启动及签名环境。
- **随机测试**　从 PyGen 的 RV32I/M 定义取 23 个操作，单独加载原版 `get_rand_instr` 方法选指令。按上游排除上界的索引行为附加一个不参与抽样的尾项。寄存器、立即数、相关性和逐条检查由本地脚本生成，使用与 ACT4 分片相同的参考函数。x31 用作检查临时寄存器。未运行完整 PyVSC/UVM、Spike 或独立 ISS 日志差分。
- **形式化测试**　ADD、SUB、AND、OR、XOR、SLT、SLTU、ADDI、ANDI、ORI、XORI、SLTI、SLTIU、LUI、AUIPC。仅在验证副本中将寄存器读口替换为符号操作数，保留生成 RTL 的译码、状态转换、运算、写使能和写回数据逻辑。假定 EX 起始状态为 4、无复位或调试断点、指令保持到 MEM、x0 和同源寄存器的读值合法。检查源寄存器地址、无数据总线请求、MEM 有效提交、写回地址和数据、x0 抑制。未证明取指、寄存器 RAM 本身、整条 PC 序列、时钟边沿物理时序或多拍运行。
- **复核**　独立回归重建 47 个定向固件，哈希均与两端记录一致。重新运行 15 个 SAT 证明和 ADD 整机仿真。另将两项已知失败单独列为探针，剩下的 45 项作为常规回归集重新运行整机 RTL，45/45 通过。测试后通过 SRAM Program and Verify 恢复默认位流，没有写 Flash。

## 复现

在工作树根目录执行。依赖见[环境记录](../environment.md)。上游源码快照位于 `third_party`，包含 riscv-tests 固定的 env 子模块。归档缓存在 `build/isa`。提取程序核对 SHA-256 和已有文件，发现本地改动会停止。其他项目的可选子模块及外部工具链不在快照内。

~~~powershell
$isa = 'tests/asic/isa'
$design = '../experiments/asic6040-irqabc/build/asic_v6041_soc'
python -B "$isa/fetch.py"
python -B "$isa/build_tests.py"
python -B "$isa/vectors.py"
python -B "$isa/dv.py"
python -B "$isa/formal.py" $design
python -B "$isa/run.py" baseline --rtl $design
python -B "$isa/run.py" directed --rtl $design
python -B "$isa/run.py" probes --rtl $design --trace
python -B "$isa/run.py" act --rtl $design
python -B "$isa/run.py" dv --rtl $design
~~~

`baseline` 仅列出 45 个通过的定向项目，`directed` 包含全部 47 项，`probes` 单独重放两项失败。后两个命令预期返回 1。实板运行前应核对板卡、设备 ID 和默认位流。以下操作会覆盖板上 RAM，每次回读后 CPU 保持复位。

~~~powershell
python -B "$isa/run.py" directed --board
python -B "$isa/run.py" act --board
python -B "$isa/run.py" dv --board
python -B "$isa/compare.py"
python -B "$isa/compare.py" --profile asicnano-pc13
~~~

默认严格模式保留两项 FAIL，输出 `build/isa/comparison.csv`，本次返回 1。`--profile asicnano-pc13` 另存 `build/isa/comparison-asicnano-pc13.csv`，本次返回 0。两种模式均核对完整列表、固件哈希、实板回读、两端状态和用例编号。项目模式还要求上述两项的固件 SHA-256、状态、编号和仿真拍数与[豁免记录](../../tests/asic/isa/compare.py)完全一致。不同失败仍返回非零。`baseline` 的 45 项快速回归不用于计算豁免后结果。

原始文件在 `build/isa/{rtl,board}/<suite>/results.jsonl`。完整形式化检查通过后，`formal.py` 在 `build/isa/formal` 生成逐指令日志和 `results.csv`。测试轨迹见 `build/isa/probes.log`。复测结束后按原板卡流程重新加载默认 SRAM 位流。

| 输入 | SHA-256 |
|---|---|
| MuraxJtag.v | `d690266e9346898a1fb6eca819d5bf93021c0c2790f0416af3c670e579952e46` |
| MuraxV4.fs | `c14eae223aa6763b3adfeb5776274efeb5f27c922ed05669b3470ca487ffb307` |
