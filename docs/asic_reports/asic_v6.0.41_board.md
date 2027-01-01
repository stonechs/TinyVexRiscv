# AsicNano V6.0.41 实板跑分与中断自检

2026-12-30，Tang Nano 4K，GW1NSR-4C，IDCODE `0x0100981B`。测试基于 `asic-v6.0.41`（`3276edf9`）。使用 Gowin Programmer 1.9.11.03 Education 的 SRAM Program and Verify，FT2CH 通道 0，2.5 MHz。全程未写 Flash，结束时重新写入并校验了默认关闭中断的正式位流。

## 正式位流跑分

默认版、开启 IRQ 但外部未触发版各交替运行五轮。每次重新下载固件，逐字比对 RAM 后释放 CPU，等待 150 ms，再用 USER1 暂停并读取 0x2000 起的八个字。20 次状态均为 `0x80000000`，错误详情均为 0。两份配置的结果均与 RTL 一致。

| 测试 | IRQ 关闭，5 次 | IRQ 开启，5 次 | 每 MHz | 按标称 27 MHz 折算 |
|---|---:|---:|---:|---:|
| CoreMark Zmmul -O3，单次迭代 | 700598 拍 | 700598 拍 | 1.427352 | 38.54 CoreMark |
| Dhrystone 100 次 | 73826 拍 | 73826 拍 | 0.770937 | 20.82 DMIPS |

时钟未独立测量。CoreMark 短测不满足正式计分时长。实板功能通过不代表 27 MHz 静态时序收敛。[正式版 STA](asic_v6.0.41.md) 分别通过 25.62 MHz 和 21.75 MHz。

## 中断自检

[固件](../../src/firmware/asic/irq_selftest.S) 从 0x0000 跳至 0x1040，保留 0x0020 作为入口。主程序对 GPIO 写使能寄存器 0xF0000008 写 1 后执行 SLLI 或 MULH。服务程序读取 GPIO 输入，撤销请求，检查计数与低电平，再执行 MRET。主程序确认返回位置、运算结果和计数。t3 至 t6 专供服务程序及终止代码使用。

| 运行环境 | 实际观测 |
|---|---|
| 正式 IRQ 位流，输入无外部激励 | 第一个请求后返回 `0x80000001`，进入次数为 0，符合负对照预期 |
| 板内回环位流 | 5 次均为 1024 次请求、1024 次进入、1024 次主程序续执行，合计 5120 次 |
| SoC RTL 回环仿真 | 1024 次 MRET，恢复至 0x1084、0x10B0 各 512 次。正负对照 RAM 八个字分别与实板一致 |

回环使用独立诊断位流，把顶层的 `io_gpioA_writeEnable` 接回 `io_gpioA_read` 并移除该副本的外部 IRQ 引脚。CPU 和 SoC 的 MuraxJtag.v 与正式 IRQ 版逐字节相同。该测试覆盖 GPIO、同步器和 CPU 的中断路径，未验证物理 23 号引脚或外部异步信号。临时工程使用原始 27 MHz 约束，160 个建立违例、0 个保持违例，仅用于功能测试。

实板回环的八字读回依次为状态、请求数、错误码、服务程序进入数、主程序续执行数、服务程序读高次数、返回后读低次数、校验和。主机通用工具显示的 `CYCLES` 在本自检中代表请求数。

~~~text
80000000 00000400 00000000 00000400 00000400 00000400 00000400 00FFFE00
~~~

错误码 1 至 6 分别代表漏中断、来源错误、进入顺序错误、请求未清除、返回错误和运算错误。状态低位携带错误码，状态最后写入。

## 复测

先按[构建说明](../../README.zh.md)准备 PC13 IRQ 工程。以下命令只编译固件和运行仿真，不会访问板卡。

~~~powershell
./script/fpga/test_irq_firmware.ps1 -Design build/asic_v6041_irq_soc
~~~

实板回环工具保存在本地实验分支 `exp/asic6041-irq-board`。在独立工作树中执行 `./script/asic/build_irq_loopback.ps1 -Reference <正式 IRQ 的 asic_v6041_irq_soc_guide 目录>`。用程序器向 SRAM 写入 `build/irq_loopback/impl/pnr/MuraxV4.fs` 并校验。回到固件工作树执行下列命令，每轮均需重新下载。读取结果后 CPU 保持复位。

~~~powershell
python -B script/jtag_port/host/murax_jtag_load.py build/asic_v6041_irq_selftest/irq_selftest.bin --memory-bytes 12288
Start-Sleep -Milliseconds 150
python -B script/jtag_port/host/murax_read_results.py
~~~

## 校验值

| 文件 | SHA256 |
|---|---|
| 默认 MuraxV4.fs | `c14eae223aa6763b3adfeb5776274efeb5f27c922ed05669b3470ca487ffb307` |
| 正式 IRQ MuraxV4.fs | `3ee03b3ff8673cf979d9c27613e546a67849b48cae0a46f52677cb35b9108e3b` |
| 诊断回环 MuraxV4.fs | `09a8080be08192c82a33386028add52218cf531f36376ad805957d1e6033620a` |
| irq_selftest.bin | `4b8012a18e20202bd5b0a737b88d199a667e05238374b85f9e82e40735179028` |
| coremark.bin | `0f1be84459c3a51739b5cb4f05d274b4c6a14e39c23453402beb3e2c479d1132` |
| dhrystone_100.bin | `cc3ee4002ce57641b5e7ac394f3238ec72d7707876519ba177261468a24400c8` |
