# Murax Tang Nano 4K V4.8.57

V4.8.57 将 Store 半字复制与 JTAG 写入选择合并，重排 Load 低 4 位。
相对 V4.8.56，CPU 少 25 LUT，整机少 26 LUT、8 CLS。CPU 为 493 LUT、102 FF、42 ALU。
整机使用 699 LUT、231 FF、77 ALU、545 CLS、8 BSRAM 和 2 DSP。新增 20 个 MUX2_LUT6，MUX2_LUT5 仍为 168 个。
全局 Fmax 为 27.086 MHz，Setup 与 Hold 违规端点均为零，最小余量分别为 0.118 和 0.558 ns。SDC 中 36 ns 用于布局，实际按 27 MHz 验收。尚未上板验证。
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
Gowin 工程为 MuraxV4.8.57.gprj，位流为 MuraxV4.8.57.fs。
工程需要同目录的 MuraxJtag.v_*.bin 初始化文件。
firmware/ 包含 CoreMark 和 Dhrystone 镜像。
SHA256SUMS.txt 包含交付件校验值。
