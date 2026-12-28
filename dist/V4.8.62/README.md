# Murax Tang Nano 4K V4.8.62

共享 PC 高位加法器保留，增加单个 ALU 单元引入低位进位。逻辑运算第 11 位直接使用旁路后的 RS1。
两个 MULTALU36X18 共用乘法、移位、加减、比较和数据地址计算。布局 2，布线 2，DSP_R19[3]。
CPU 使用 487 LUT、102 FF、11 ALU。整机使用 693 LUT、231 FF、44 ALU、549 CLS、8 BSRAM 和 2 DSP。
板载 PLL 为 27 MHz，布线 Fmax 27.007 MHz，建立和保持违规均为 0。**最差建立余量仅 +0.010 ns，保持余量 +0.708 ns，未上板验证。**
CoreMark 单次 RTL 仿真 260113 拍，3.8445 CoreMark/MHz，按 27 MHz 折算 103.80 分。
Dhrystone 100 次 38215 拍，1.4893 DMIPS/MHz，按 27 MHz 折算 40.21 DMIPS。
在此目录执行 gw_sh.exe build_gowin.tcl 可使用相同配置重新布线，需重新核对时序报告。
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
Gowin 工程为 MuraxV4.8.62.gprj，位流为 MuraxV4.8.62.fs。
工程需要同目录的 MuraxJtag.v_*.bin 初始化文件。
firmware/ 包含 CoreMark 和 Dhrystone 镜像。
SHA256SUMS.txt 包含交付件校验值。
