# Murax Tang Nano 4K V4.8.61

**时序提示**：板载 PLL 仍为 27 MHz。本版在 27 MHz 下有建立时间违规，未上板验证。位流用于复现与评估，不能保证在该时钟下稳定工作。
取指 PC 高 10 位复用专用选择器。布局 2，布线 1。
两个 MULTALU36X18 共同完成乘法、移位、加减、关系比较和数据访存地址计算。上半 DSP 的 CREG 和 PIPE_REG 同步保存 EX→MEM 数据。
CPU 使用 487 LUT、102 FF、10 ALU。整机使用 693 LUT、231 FF、43 ALU、540 CLS、8 BSRAM 和 2 DSP。
布线 Fmax 为 25.608 MHz，最差建立余量 −2.013 ns，45 个建立违规端点，0 个保持违规端点。
CoreMark 单次 RTL 仿真 260113 拍，3.8445 CoreMark/MHz，按 Fmax 折算 98.45 分。
Dhrystone 100 次 38215 拍，1.4893 DMIPS/MHz，按 Fmax 折算 38.14 DMIPS。
板级应答仅适用于当前固定延迟 RAM。定时器计数值在复位后的首个时钟上升沿清零。JTAG 接管 RAM 依赖现有 APB 桥的单拍响应，采样裕量仍需上板验证。

## 使用

```powershell
./program_fpga_sram.ps1 -CheckOnly
./program_fpga_sram.ps1
./download_dhrystone.ps1
./read_debug.ps1 -Count 3
```

编程脚本写入配置 SRAM。脚本默认使用当前用户目录下的 Gowin Education 1.9.11.03。
其他安装位置可用 -Programmer 或 -Ftd2xx 指定。
Gowin 工程为 MuraxV4.8.61.gprj，位流为 MuraxV4.8.61.fs。
工程需要同目录的 MuraxJtag.v_*.bin 初始化文件。
firmware/ 包含 CoreMark 和 Dhrystone 镜像。
SHA256SUMS.txt 包含交付件校验值。
