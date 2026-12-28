# ASIC V6.0.9 固定 EX、MEM 交替

2026-12-27，基于 [V6.0.8](asic_v6.0.8.md) 的正式分支 `5c9c897d`。普通顺序指令在 EX 运算一拍，随后在 MEM 写回并计算下一次取指地址。没有数据依赖的相邻指令也遵循同一时序。相比 V6.0.8，CPU 减少 18 LUT，整机减少 27 LUT 和 9 CLS，FF 数量不变。

## 逐拍验证

下表来自相同 Dhrystone 固件的整机 RTL 仿真。计时窗口内每个上升沿采样 EX、MEM 的 `isFiring` 和取指握手。0x360 和 0x364 两条 ADDI 均读 x3，分别写 x22 和 x21。前面的指令执行节奏已改变，所以两版同一条指令出现的绝对拍号不同。

| 拍号 | V6.0.8 EX / MEM | V6.0.9 EX / MEM | V6.0.9 加法器输出 |
|---:|---|---|---|
| 12 | 0x360 / — | — / 0x35C | 取指 0x364 |
| 13 | 0x364 / 0x360 | 0x360 / — | ADDI 得到 0x20B8 |
| 14 | — / 0x364 | — / 0x360 | 取指 0x368 |
| 15 | — / — | 0x364 / — | ADDI 得到 0x2540 |
| 16 | 0x368 / — | — / 0x364 | 取指 0x36C |

两版的附加跟踪记录分别在本机 `build/asic_v608_soc/edge_check/o3_dhrystone_100.log` 和 `build/asic_v609_soc/edge_check/o3_dhrystone_100.log`。无效级中残留的 PC 不计为执行。

## 数据依赖与停顿

- [FazyPipeline](../../src/fazy/scala/FazyPipeline.scala) 用 EX 有效位阻止 Decode 发射，指令和 PC 只在 Decode 真正推进时更新。全程复用已有有效位。删除两组 5 位寄存器号比较、源操作数使用判断和 RAW 停顿逻辑。
- [FazyRegFile](../../src/fazy/scala/FazyRegFile.scala) 在 MEM 下降沿写回。下一上升沿，两份同步寄存器堆直接读取 Decode 地址。两个读口仅在发射时使能，省去选择 Decode 或 EX 地址的重读逻辑。乘移期间保持操作数，JALR 即使 rd 与 rs1 相同也保留旧基址。
- [FazyFetch](../../src/fazy/scala/FazyFetch.scala) 在 EX 无效时使用加法器。顺序执行时，MEM 发射已缓冲的下一条，同时请求再下一条。跳转成立时冲刷 Decode，MEM 计算目标并发出请求，随后补一拍将目标指令送入 EX。
- 移位、乘法占用 EX 直至最后一步。无外部等待时，移位、MUL、高半乘法含 MEM 分别为 N+2、9/17/33、34 拍。数据总线命令未被接受时保持 EX，加载响应未返回时保持 MEM。后继指令等到 MEM 能完成时才读寄存器。

## 资源与时序

Tang Nano 4K，GW1NSR-LV4CQN48PC6/I5，Gowin Education 1.9.11.03。默认关闭 IRQ 和越界检查，保留 32 位定时器。三版均为布局 2、布线 1、27 MHz 约束。CPU 取 `impl/gwsynthesis/MuraxV4_syn_rsc.xml` 的 system_cpu，整机取 `impl/pnr/MuraxV4.rpt.txt`，时序取布线后静态报告。

| 指标 | [V6.0.7](asic_v6.0.7.md) | V6.0.8 | V6.0.9 |
|---|---:|---:|---:|
| CPU LUT / FF / ALU | 360 / 103 / 43 | 371 / 104 / 32 | 353 / 104 / 32 |
| CPU BSRAM / DSP | 2 / 0 | 2 / 0 | 2 / 0 |
| 整机 LUT / FF / ALU | 617 / 233 / 79 | 630 / 234 / 67 | 603 / 234 / 67 |
| 整机 BSRAM / DSP | 8 / 0 | 8 / 0 | 8 / 0 |
| 整机 CLS | 454 | 444 | 435 |
| 全局 Fmax（MHz） | 27.059 | 28.949 | 30.896 |
| setup 最小余量（ns） | 0.081 | 2.494 | 2.335 |
| hold 最小余量（ns） | 0.558 | 0.558 | 0.414 |

V6.0.9 的 setup、hold 违例端点均为零。最小 setup 余量对应数据 RAM DO[15] 到寄存器堆 DI[28] 的上升沿至下降沿路径，需在半周期内完成。布线网表清点 CPU 仍为 104 FF。资源及频率只反映本次 FPGA 实现。

## 同固件整机 RTL 跑分

两份二进制固件均与 V6.0.8 核对 SHA-256 一致。CoreMark 用 RV32I + Zmmul、ILP32、Clang 23.1.5、`-O3 -flto` 和一次迭代。Dhrystone 用 GCC 15.2.0、`-O3 -fno-inline` 和 100 次。Verilator 5.055 检查结果及 APB 计时回读。频率总分按周期折算，CoreMark 短测未达到正式计分要求的 10 秒。

| 指标 | V6.0.7 | V6.0.8 | V6.0.9 |
|---|---:|---:|---:|
| CoreMark 周期 / 退休指令 | 759,902 / 250,881 | 931,969 / 250,881 | 948,220 / 250,881 |
| CoreMark 乘法次数 | 9,468 | 9,468 | 9,468 |
| CoreMark/MHz | 1.315959 | 1.072997 | 1.054608 |
| CoreMark @27 MHz | 35.53 | 28.97 | 28.47 |
| CoreMark @各版 Fmax | 35.61 | 31.06 | 32.58 |
| Dhrystone 周期 / 退休指令 | 49,216 / 36,213 | 76,425 / 36,213 | 78,928 / 36,213 |
| DMIPS/MHz | 1.156437 | 0.744720 | 0.721103 |
| DMIPS @27 MHz | 31.22 | 20.11 | 19.47 |
| DMIPS @各版 Fmax | 31.29 | 21.56 | 22.28 |

相对 V6.0.8，同频 CoreMark 和 Dhrystone 分别下降 1.71% 和 3.17%。按各自 Fmax 折算分别提高 4.90% 和 3.34%。板上时钟仍配置为 27 MHz。

| V6.0.9 逐拍统计 | EX 有效 | MEM 有效 | 两级均空 | 总周期 |
|---|---:|---:|---:|---:|
| CoreMark | 665,726 | 250,881 | 31,613 | 948,220 |
| Dhrystone | 37,614 | 36,213 | 5,101 | 78,928 |

[跑分测试台](../../tests/fazy/benchmark_ram_tb.v) 检查 EX 有效期间 MEM、Decode 发射和取指请求均不活跃。两项跑分均通过。V6.0.9 的 RAW 停顿字段为零，表示已删除动态互锁，程序本身仍有数据依赖。两级均空的拍数在这两个程序中与跳转重定向次数一致。

## 复现与验证

按 [README](../../README.md) 运行。此次直接复用 V6.0.8 的 `firmware_o3`，并在当前进程设置 `MAKEFLAGS=VM_PARALLEL_BUILDS=0`。默认输出 `build/asic_v609_soc`，跑分见 `bench/o3_results.json`。

- [固定时序测试](../../tests/asic/fixed_phase_tb.v) 使用真实取指接口，检查 11 条指令、10 次写回、2 拍总线命令等待和 3 拍加载响应等待，覆盖连续依赖、独立逻辑指令、加载后存储、移位和乘法。
- 汇编移位、96 个反馈中间步骤、916 次乘法、10,240 次分支判断、17 条取指测试通过。取指测试含 6 次重定向和 12 拍取指等待。
- 无 SDF 的布线网表功能仿真通过 902 次运算和寄存器堆读写使能检查，以及 JALR 同寄存器读写测试。未上板，未构建 IRQ 版。
- 默认位流 `impl/pnr/MuraxV4.fs` 的 SHA-256 为 `e5dbdbd2b511aefda72b04539a442eba2b45ae0e10082737318e69bf026d0370`。
