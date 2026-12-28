# ASIC V6.0.9 资源优化实验

2026-12-27，基线为 [V6.0.9](asic_v6.0.9.md) 的 `97900b3838c36b6ebf1c1e53c126fa4d442fbe39`。在独立工作树 `D:/CodexWork/Vex/experiments/asic-v609-compact` 中连续构建五种配置。保留 RV32I + Zmmul、逐位移位、乘法提前结束和固定 EX、MEM 交替，考察保持相同指令周期时能省多少资源。推荐最后一组，归档标签 `exp/asic-v609-compact`。实验阶段未修改正式工作树，最终方案随后合入 [ASIC V6.0.10](asic_v6.0.10.md)。

## 综合和布线

Tang Nano 4K，GW1NSR-LV4CQN48PC6/I5，Gowin Education 1.9.11.03，默认关闭 IRQ 和越界检查，定时器 32 位，布局 2、布线 1，约束 27 MHz。CPU 取综合 `impl/gwsynthesis/MuraxV4_syn_rsc.xml` 的 system_cpu，整机取布线 `impl/pnr/MuraxV4.rpt.txt`，时序取 `impl/pnr/MuraxV4_tr_content.html`。

| 累计改动及 build 子目录 | CPU LUT / FF / ALU | CPU BSRAM / DSP | 整机 LUT / FF / ALU | 整机 BSRAM / DSP | CLS | 全局 Fmax (MHz) |
|---|---:|---:|---:|---:|---:|---:|
| 正式 V6.0.9 | 353 / 104 / 32 | 2 / 0 | 603 / 234 / 67 | 8 / 0 | 435 | 30.896 |
| 复用 EX 指令，hold | 351 / 95 / 32 | 2 / 0 | 603 / 225 / 67 | 8 / 0 | 425 | 32.170 |
| 改写加载选择，upper | 344 / 95 / 32 | 2 / 0 | 597 / 225 / 67 | 8 / 0 | 422 | 32.319 |
| 合并低字节选择，wide | 332 / 95 / 32 | 2 / 0 | 584 / 225 / 67 | 8 / 0 | 428 | 29.541 |
| 共享符号位，sign | 325 / 95 / 32 | 2 / 0 | 579 / 225 / 67 | 8 / 0 | 428 | 28.735 |
| 简化 PC 选择，asic_v609_soc | **323 / 95 / 32** | 2 / 0 | **575 / 225 / 67** | 8 / 0 | 423 | 31.526 |

最后一组相对基线 CPU 少 30 LUT（8.50%）及 9 FF（8.65%），整机少 28 LUT（4.64%）、9 FF 和 12 CLS。最小 setup / hold 余量为 2.659 / 0.709 ns，违例端点均为零。最紧 setup 路径从数据 RAM DO[7] 到寄存器堆 DI[19]，只有半个周期。第二组比最终组少 1 CLS、全局 Fmax 高 0.793 MHz，但多用 21 个 CPU LUT。中间四组只用于比较映射及布线结果，完整回归只针对最终组。

## 资源去向

- [FazyPipeline](../../src/fazy/scala/FazyPipeline.scala) 在 EX 有效或 MEM 被阻塞时不允许 Decode 发射。MEM 下降沿写回后，下一上升沿才能更换指令。直接使用 EX 指令的 rd、funct3 和译码结果，去掉 5 + 3 + 1 个写使能 + 1 个加载标志共 10 FF。原 funct3[2] 在乘移中间拍还承担右移补位，改用独立的 1 FF，净省 9 FF。如果恢复 EX、MEM 重叠，必须重新隔离这两级的控制信息。
- 加载本来就选加法器的地址结果，复用已有 32 位反馈和写回寄存器的低两位定位字节。低 8 位用两个 MUX2_LUT5 接一个 MUX2_LUT6，合并四个字节与普通结果的选择。位 15 至 8 单独选择地址偏移 2 的高半字，字节和半字扩展共享符号判断。见 [FazyDatapath](../../src/fazy/scala/FazyDatapath.scala)。
- 顺序 PC 的低两位恒为 0，并入现有清零条件。JALR 保留基址低位参与进位。PC 位 11、12 用空闲的五输入级选择器。最后一步的变化包含综合映射波动。
- 布线网表 CPU 的 MUX2_LUT5 从 80 增至 107，MUX2_LUT6 从 4 增至 12。这些专用选择器有布局限制，减少的 LUT 不能直接折算为 CLS 或 ASIC 标准单元面积。CPU 的 95 FF 包括反馈兼写回 32、指令 29、两份 PC 各 11、计数 5、其余状态 7。

## 同固件整机 RTL 短测

Verilator 5.055，ILP32。CoreMark 用 RV32I + Zmmul、Clang 23.1.5、`-O3 -flto`、一次迭代。Dhrystone 用 GCC 15.2.0、`-O3 -fno-inline`、100 次。固件目录内 9 个文件 SHA-256 一致。按计时周期折算总分，未进行 CoreMark 正式 10 秒测试或实板测量。

| 指标 | V6.0.9 | 最终实验 |
|---|---:|---:|
| CoreMark 周期 / 退休指令 / 乘法 | 948,220 / 250,881 / 9,468 | 948,220 / 250,881 / 9,468 |
| CoreMark/MHz | 1.054608 | 1.054608 |
| CoreMark @27 MHz / 各自 Fmax | 28.47 / 32.58 | 28.47 / 33.25 |
| Dhrystone 周期 / 退休指令 | 78,928 / 36,213 | 78,928 / 36,213 |
| DMIPS/MHz | 0.721103 | 0.721103 |
| DMIPS @27 MHz / 各自 Fmax | 19.47 / 22.28 | 19.47 / 22.73 |

## 复现与验证

在新的实验工作树中按以下步骤运行。每轮用相同构建入口，将前一轮的输出保留在表中所列目录。最终组仍沿用基线版本号，构建路径相对于本实验工作树。

```powershell
./script/asic/build.ps1
Copy-Item D:/2026work/Vex/asic_worktree/build/asic_v609_soc/firmware_o3 build/asic_v609_soc/ -Recurse
$env:MAKEFLAGS='VM_PARALLEL_BUILDS=0'
python -B script/asic/benchmark.py build/asic_v609_soc --coremark-o3
./script/asic/test_shift.ps1
python -B script/asic/ff_inventory.py build/asic_v609_soc/impl/pnr/MuraxV4.vo
```

- 汇编移位、96 个反馈步骤、916 次乘法、10,240 次分支判断、17 条取指和 11 条固定时序测试均通过，包含命令和加载响应等待。两版 `bench/o3_results.json` 的各项数值相同。
- 无 SDF 布线网表功能仿真通过 902 次反馈检查及 JALR 同寄存器读写检查。[新增加载测试](../../tests/asic/routed_load_tb.v) 通过真实数据 RAM 存入两组互补数据，检查 LB、LBU、LH、LHU、LW 的全部自然对齐位置、x0 写保护和 29 次有效写回。
- 另在本机 `build/asic_v609_soc` 保留临时对照台 `compare_tb.v`、从基线提取并改名的 `ref.v` 和 `compare.log`。两版接受相同的随机指令、取指等待、数据命令等待与加载响应，30,000 拍对照通过，退休 4,868 条，加载 1,716 次、存储 337 次、写回 4,029 次。此项为抽样验证。
- 已生成默认位流 `impl/pnr/MuraxV4.fs`，SHA-256 为 `5032cb9fc39b0c80b2d5eebcc52fa5256593d39e5273b35d5a9c5608fbb14256`。未上板，未验证 IRQ 配置。
