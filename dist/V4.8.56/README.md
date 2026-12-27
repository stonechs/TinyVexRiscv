# Murax Tang Nano 4K V4.8.56

V4.8.56 使用三个 MUX2_LUT5 进行取指低位选择，将 JALR 进位使能合入位 2 的和与进位 LUT。
相对 V4.8.55，CPU 和整机均少 4 LUT，整机多 7 CLS。CPU 为 518 LUT、102 FF、42 ALU。
整机使用 725 LUT、231 FF、77 ALU、553 CLS、8 BSRAM 和 2 DSP。
全局 Fmax 为 27.054 MHz，Setup 与 Hold 违规端点均为零，最小余量分别为 0.074 和 0.558 ns。尚未上板验证。
CoreMark 单次 RTL 仿真 260113 拍，3.8445 CoreMark/MHz，按 27 MHz 折算 103.80 分。单次仿真未满足正式 10 秒计分要求。
Dhrystone 100 次 38215 拍，1.4893 DMIPS/MHz，按 27 MHz 折算 40.21 DMIPS。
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
Gowin 工程为 MuraxV4.8.56.gprj，位流为 MuraxV4.8.56.fs。
工程需要同目录的 MuraxJtag.v_*.bin 初始化文件。
firmware/ 包含 CoreMark 和 Dhrystone 镜像。
SHA256SUMS.txt 包含交付件校验值。
