# AsicNano V6.1.8 独立 qcore 的 RVC 优化

2027-01-02，实验提交 `4322ff56`，已合入本地 AsicNano。验证压缩指令的联合化简能否在相同独立 CPU 接口下将 Gowin 综合用量从 528 降至 430 LUT 以内。PC13、RV32IC + Zmmul、关闭 IRQ，所有组使用相同的 [qcore](../../script/fpga/qcore/fixture/top.v)、[工程](../../script/fpga/qcore/fixture/cpu.gprj)和[综合命令](../../script/fpga/qcore/fixture/cpu.tcl)。

## 实测结果

Gowin Education 1.9.11.03，GW1NSR-LV4CQN48PC6/I5。取各组 `impl/gwsynthesis/cpu_syn_rsc.xml` 中的 cpu 子层次，沿用[原处理器对比](../AsicNano_cpu_comparison.md)口径。顶层读数据的 32 个恒等 LUT1 在每组都保留，不计入 CPU。面积只取独立综合，辅助引脚封装的布线报告不用于计面积。

| 步骤 | 输入 | CPU LUT | 本步变化 | 相对 A | 相对整机内 S36 CPU | 顶层 LUT | RF 最大深度 |
|---|---|---:|---:|---:|---:|---:|---:|
| A | C2 直接综合 | 528 | — | 0 | +128 | 560 | 7 |
| B | D2 无关项联合化简 | 476 | −52 | −52 | +76 | 508 | 7 |
| C | F2-E 独立接口 | 438 | −38 | −90 | +38 | 470 | 8 |
| D | S36 独立接口 | **424** | **−14** | **−104** | **+24** | **456** | **8** |

D 比原始 C2 节省 19.7%，比 430 的目标少 6。四组 CPU 均为 50 FF、32 ALU、2 BSRAM、0 DSP。相对同版独立 RVI 的 331 LUT、49 FF，开启压缩后增加 93 LUT 和 1 FF。[正式 S36](asic_v6.1.8.md) 的 CPU / 整机为 400 / 630 LUT、50 / 178 FF、32 / 67 ALU、2 / 8 BSRAM、0 / 0 DSP、257 / 401 CLS。整机时序按 23.75 MHz 验收，不能当作独立核 Fmax。

### 计数复核

| 独立 CPU | LUT2 | LUT3 | LUT4 | INV | XML 合计 |
|---|---:|---:|---:|---:|---:|
| A | 32 | 121 | 374 | 1 | 528 |
| B | 29 | 103 | 343 | 1 | 476 |
| B 同路径对照 | 27 | 102 | 346 | 1 | 476 |
| C | 14 | 100 | 323 | 1 | 438 |
| D | 12 | 74 | 337 | 1 | 424 |

[独立化脚本](../../script/fpga/qcore/adapt.py)保留 32 位取指地址、32 位数据地址与写数据、4 位掩码和全部指令与数据握手端口。D2、F2-E、S36 的映射参考均来自同一轮正式构建，按去时间戳哈希锁定。在独立模块中恢复被整机吸收的总线逻辑，替换读数据外设选择，去掉调试加载器的状态使能。把 D2 也按此方式转换得到 476，证明本轮接口转换在 B 处的净计数为零。

D 相对整机内部 400 LUT 的差额可以从图结构复核。恢复 24 个写数据 LUT、4 个掩码 LUT、2 个请求有效 LUT 和 2 个共享控制 LUT，去掉 8 个外设读选择 LUT 及 1 个加载器使能 LUT，得到 423 个实际 LUT。Gowin 独立综合 XML 还计入 1 个时钟反相器，合计 424。两种统计边界不同。

## 验证和限制

- [辅助引脚封装](../../script/fpga/qcore/route.py)使用移位输入和采样输出将 4 组设计分别布线，便于取得可检查网表。C、D 的 RF 两个读地址端口深度为 7/7/8/8/8 和 8/7/5/5/5。封装改变 A、B 的映射，深度来自封装后的布线网表。未对独立接口签核时序，未做板测。
- [SAT](../../script/fpga/qcore/proof.py)以共享状态和输入比较 A 与 B、B 与 D2 同路径对照、B 与 C、B 与 D，再比较 C、D 与各自封装布线网表。六项通过。检查启动取指、状态转换、执行结果、RF 写入、有效取指地址和数据总线请求，包含读写标志、有效地址、掩码及写数据。读地址有变化时允许独立 RF 数据，检查其实际影响。仅覆盖支持指令、可达流水阶段和有效边沿，沿用 F2-E 的 28,460 个正常压缩编码及 C.NOP 规则，排除 362 个 HINT、0x0000 和 C.EBREAK。未要求无效事务的载荷逐位相同。
- [短测](../../script/fpga/qcore/qbench.v)供四核共享同一份零等待哈佛存储器，逐拍对比有效总线事务。CoreMark Zmmul `-O3` 一次迭代均为 700,598 周期、1.427352 分/MHz。Dhrystone 100 次均为 73,826 周期、0.770937 DMIPS/MHz。两项状态与结果检查均通过。使用 Verilator、OSS CAD Suite Gowin 单元仿真库和本实验专用同步读 RF 模型。直接使用厂家完整仿真库时 Verilator 内存分配失败。没有重跑全部 ISA 固件。
- C、D 是针对固定 qcore 连接生成的实验实现。顶层原有的调试禁用、总线 ready 恒高、无总线错误和 MEM 固定完成约定不变。Gowin 对顶层未连接的内部调试、storeSource、size 等输出报无驱动告警。不能将此模块直接替换到其他顶层或中断配置。

## 复现

默认从仓库根目录下的 `build/asic_v618_rvc_f2_soc` 读取原 C2、D2、全零 RF 初始化和固件，读取对应 `_work` 中的 D2、E、S36 布线参考。需要保留正式构建的工作目录，可在独立构建目录通过 `script/fpga/build.ps1 -CompressedEnable` 生成，使用 `SOC_BUILD` 覆盖路径。跑分另需该构建的 `firmware_o3` 固件。四组用独立目录重新综合，未重新运行无关项搜索。参考哈希不符时停止。

只需 D 组时执行 `python -B script/fpga/qcore/adapt.py`。完整回归按以下顺序运行。

```powershell
python -B script/fpga/qcore/qrun.py
python -B script/fpga/qcore/adapt.py d2 E D
python -B script/fpga/qcore/route.py A B C D
python -B script/fpga/qcore/proof.py A-B B-d2 B-E B-D E-RC D-RD
python -B script/fpga/qcore/bench.py
python -B script/fpga/qcore/verify.py
```

输出均在 `build/qcore618/` 下，包括 `comparison.csv`、各组综合报告、辅助布线、证明日志和仿真结果。生成物不入库。
