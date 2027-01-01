# AsicNano V6.1.8 压缩版 S36

2027-01-01。正式分支从 V6.1.7（`1484b1d3`）合入 `exp/asic617-phase`（`bc04ab47`）。PC13、RV32C、Zmmul、无中断的 Gowin 构建默认使用 S36。压缩指令仍须显式开启，未修改非压缩版、中断版、流水周期或 6 位状态编码。

## FPGA 实测

Gowin Education 1.9.11.03，GW1NSR-LV4CQN48PC6/I5。资源按 CPU / 整机列出，CPU CLS 包含共享位置。两版均按 23.75 MHz 验收，使用 20 ns 寄存器堆读地址限制。

| 指标 | [V6.1.7 F2-E](asic_v6.1.7.md) | V6.1.8 S36 |
|---|---:|---:|
| 纯译码 LUT | 143 | 141 |
| 扩展译码 LUT | 168 | 159 |
| LUT | 414 / 644 | 400 / 630 |
| CLS | 263 / 410 | 257 / 401 |
| FF | 50 / 178 | 50 / 178 |
| ALU | 32 / 67 | 32 / 67 |
| MUX | 99 / 123 | 99 / 123 |
| LUT + ALU + MUX | 545 / 834 | 531 / 820 |
| BSRAM | 2 / 8 | 2 / 8 |
| DSP | 0 / 0 | 0 / 0 |
| 整机摘要 Fmax MHz | 23.883 | 23.757 |
| RF 读地址裕量 ns | +0.027 | +0.002 |
| 建立 / 保持违例 | 0 / 0 | 0 / 0 |

[分步实验](asic_v6.1.7_exact.md)使用 16 MHz 初始工程。正式构建先复现这份 257 / 401 CLS 布局，再按原有 feedback 流程固定位置并使用 route 2。SAT 从 439 个候选中联合证明 19 个经过引脚，保留独立的下一次取指建立豁免。原有 JALR 真实依赖反例和实例改名测试通过。两个读端口深度为 [7,7,8,8,8] 和 [8,7,5,5,5]。**RF 裕量仅 2 ps**，任何重布线都需复验。板载 PLL 标称 27 MHz，25 和 27 MHz 的整机时序均未通过验收。发布后进行了 [Tang Nano 4K 实板验证](asic_v6.1.8_board.md)，两项跑分各 5 次均与 RTL 周期相同，237 份固件的状态及结果编号均与网表一致，含两项已知豁免。

## 构建与等价性

从 Scala 生成 C2，经 C4、D2 后重建并验证 E。对新 E 网表核对去时间戳后的散列，按 [S36 编辑表](../../script/fpga/rvc_s36_seed.json)重写 47 个 LUT、删除 14 个 LUT，再核对目标散列。正式构建不读取实验工作树。S36 提取的纯译码有 55 路输出，扩展译码有 67 路。交付的独立译码器只覆盖纯译码，跨阶段和写回逻辑包含在 F2.v 中。

Load 指令判定及总线控制保留。原来的 `memory_FazyDBus_pick_4` 被删除，`memory_FazyDBus_pick` 复用写回 bit15 并结合指令和阶段控制生成。布线前后分别以 E 为参考，在有效时钟边沿比较寄存器及存储器输入，另验证导出的译码器。反例测试在内存中将 pick 的 INIT 从 0x5040 改为 0x5000，SAT 在 MEM 识别到 `LH x1,0(x0)` 的符号扩展错误。

沿用 E 的指令范围。65,536 个半字中纳入 28,460 个正常压缩编码，保留 C.NOP。相对原 F2 排除 362 个 HINT、0x0000 和 C.EBREAK。[E 参考版有 65 个排除编码存在内部观察差异](asic_v6.1.7.md)，不对 S36 的排除编码作等价保证。

## 正式 ASIC 评估

三套库均重新运行 Yosys 0.71+50 和 ABC。脚本检测到 F2 构建后选用 `c2-ge`，直接读取分层 C2 RTL。V6.1.8 与 V6.1.7 的 MuraxJtag.v SHA-256 同为 `1476c9ecb6a48a64bde8ba5cbd8a5e4897cf7d2db5cfb67eee31163583dd0577`。两版结果相同。单位为 CPU / 整机 GE，排除 6 个 SP、GW_JTAG 和 PLLVR，不计布线。

| 标准单元库 | 寄存器堆单列 | 含标准单元寄存器堆 |
|---|---:|---:|
| SAED32 RVT SS | 1644 / 3113 | 11430 / 12900 |
| Nangate45 | 1825 / 3443 | 15209 / 16827 |
| Sky130 HD | 1882 / 3519 | 15824 / 17460 |

实验报告中的另一组 GE 是将面向 FPGA 的 S36 中间网表再映射到标准单元库得到的。正式 ASIC 构建没有采用这条路径。

## 回归和交付

RTL 和布线后 IRAM、跨字取指、PC+2 / PC+4、移位和乘法测试通过。正式网表重放 237 份固件，235 通过，既有非对齐访问 ma_data 和自修改代码 fence_i 保持豁免。CSV 与 V6.1.7 逐字节相同，SHA-256 为 `1b9c8affe30cb7bc3b8cf0bd9261874df5233cdc00f62f020aa22f4d0fe519fa`。

下表为 C2 RTL 短测，周期与 V6.1.7 相同。总分按频率折算，未做带 SDF 的动态仿真。

| 项目 | 周期 | 退休指令 | 每 MHz | 23.75 MHz | 23.757 MHz |
|---|---:|---:|---:|---:|---:|
| CoreMark Zmmul -O3 | 700598 | 250881 | 1.427352 | 33.900 | 33.910 |
| Dhrystone 100 次 -O3（DMIPS） | 73826 | 36213 | 0.770937 | 18.310 | 18.315 |

[中间 Verilog、Gowin 工程及位流](../../dist/V6.1.8/)通过校验和与解压重建。去掉时间戳后，重建 VO 与正式 VO 相同，SHA-256 为 `93b5e2388c9386deafc36115b03f7acda1fb2a3c1d17c390dd5ed67e062991f6`。

### 复验命令

在工作树根目录使用 OSS CAD Suite 的 bin 和 lib 路径。构建与验证包输出目录需尚未创建。指令测试复用此前的固件及快速仿真库。

```powershell
./script/fpga/build.ps1 -CompressedEnable -SkipArea
$design = 'build/asic_v618_rvc_f2_soc'
foreach ($tech in 'saed32','nangate45','sky130') {
    python -B script/asic/nangate45.py $design --tech $tech
}
python -B tests/asic/rvc_s36_test.py
python -B tests/asic/phase617_exact_test.py
python -B tests/asic/rvc_e_domain_test.py
python -B tests/asic/f2_windows_check.py
./script/fpga/test_rvc.ps1 -SkipIrq
python -B tests/asic/rvc_sat_sta_test.py $design
./script/fpga/firmware.ps1 -CompressedEnable -CoreMarkO3
python -B script/fpga/benchmark.py $design --coremark-o3
python -B script/fpga/package_rvc.py --out build/verify_v618
python -B tests/asic/rvc_d6_test.py --dist build/verify_v618
New-Item -ItemType Directory build/isa618
Copy-Item -Path build/isa617/*.bin,build/isa617/zca.txt -Destination build/isa618/
python -B tests/asic/isa/routed.py $design --images build/isa618 --fast build/area_d6_check/tester/prim_fast.v --zca
```
