# V7.1.17 解压逻辑的 BDD 与 STA 实验记录

2026-12-31，正式分支基线 `5690c88d`。本目录只记录分析，正式 RTL 和时序约束不变。实验树为 `experiments/atto7117-bdd`。测试均为打开 RV32C 的同一套 13 位 PC、无中断配置，未上板。

## 边界和判定

1. 从生成的 VexRiscv 中采样交换后的 `iBus_rsp_payload_inst`，输出取 `FazyFetch_iBusRsp_output_payload_rsp_inst`。保留从原始窗口生成的 `execute_SHORT_INST`。穷举低半字 65,536 种取值，再用 SAT 符号化高半字。原生 32 位指令要求逐位透传。
2. [编码表](README.md)将 C.EBREAK、HINT 和基础 RV32C 保留槽共 2,771 个半字的 32 位输出置 X。全零非法码、RV32 自定义移位区和浮点槽仍保持原映射。Q0/100 与 Q1 算术组 bit12=1 的分类仅适用于这里的基本整数配置。扩展指令集后需重新判类。
3. [正常指令表](normal.md)另列允许使用的局部 X。先检查直接数据字段，再对生成 RTL 的指定控制和地址观察点做 SAT。每次比较允许掩码内任意多位同时改变。最后比较实际候选与参考展开器，要求所有非 X 输出位和全部长度判断一致。不能将仅有单翻位证据的无关项直接合并。
4. 对每个输出分别从 ON、OFF 两集合求最小输入集合。32 个输出所需的低半字输入位数之和依次为 411（保留全部原始行为）、370（仅整条 X）、347（再加入正常指令局部 X）。这是 32 个独立函数的输入依赖计数，不能按差额换算 LUT。给定变量序 0、1、15、14、13、12、11、10、6、5、9、8、7、4、3、2，前两档共享 ROBDD 的非终端节点分别为 480 和 410。
5. 用分组余因子提取可共享的输入位及常量。对五位主键枚举 243 个三值立方体，在不覆盖 OFF 的约束下依次最小化单个选择器的乘积项数和文字数。另一组实验按实际 STA 端点裁剪目标位。最差路径是 IRAM DO 到 RF 读地址 ADB，因而优先试验减少 J 型 Y[19:15] 的驱动。未追加时序例外。

## 实测比较

|方案|独立映射 LUT4 / 级数|CPU LUT / MUX / ALU / 合计|CPU CLS 估算|整机 LUT / MUX / ALU / 合计|整机 CLS|Fmax MHz|27 MHz 建立 / 保持 ns|建立违例端点|
|---|---|---|---:|---|---:|---:|---|---:|
|原版|143 / 5|492 / 80 / 12 / 584|314|690 / 138 / 46 / 874|430|26.827|−0.119 / +0.558|7|
|严格等价重组 strict|146 / 5|490 / 80 / 12 / 582|314|697 / 138 / 46 / 881|439|24.957|−1.516 / +0.709|60|
|整条 X 最小覆盖 safecube|147 / 4|485 / 80 / 12 / 577|310|691 / 138 / 46 / 875|432|27.069|+0.048 / +0.587|0|
|整条及局部 X 共同覆盖 safecpucube|137 / 4|501 / 80 / 12 / 593|318|701 / 138 / 46 / 885|432|25.977|−0.729 / +0.558|48|
|只去断点特判和零立即数例外 foldzero|143 / 5|472 / 80 / 12 / 564|297|671 / 138 / 46 / 855|422|23.623|−2.647 / +0.587|93|
|再去 J 型 Y[19:15] 符号复制 foldzerorf|141 / 5|480 / 80 / 12 / 572|301|678 / 138 / 46 / 862|421|25.571|−1.034 / +0.558|51|
|再去 J 型 Y31、Y[19:13] 符号复制 foldzerojump|141 / 5|464 / 80 / 12 / 556|300|673 / 138 / 46 / 857|425|24.505|−1.885 / +0.558|58|

独立映射取交换后窗口到 Y 和长度标志的 Yosys 0.71+50 / ABC `-lut 4` 结果。该边界不含交换器，独立逻辑级数不能代替整机 STA。整机使用 Gowin Education 1.9.11.03，布局/布线 2/2，原版 13 对时序约束不变。CPU 资源按综合层次、布线 MUX 网表及 cls_audit.py 估算，整机 CLS 按布线报告。各版 CPU 14 FF，整机 144 FF、8 BSRAM、两个 MULTALU36X18 宏。

- 本轮最少整机 CLS 为 421，比原版少 9，仍未达到 27 MHz。最低 CPU LUT 为 464。独立解压最少 137 LUT4 的方案反而令整机增加 2 CLS。
- safecube 是本轮符合指定无关范围并满足 27 MHz 的候选，余量只有 0.048 ns，整机增加 2 CLS。没有证据表明已找到全局最小解。
- foldzerorf 和 foldzerojump 各有 2,056 个半字改变，包含 2,048 个负偏移 C.J/C.JAL、7 个 C.ADDI4SPN 保留编码和 1 个 C.EBREAK。safecube 改动 2,048 个 Q0/100 保留编码及 1 个 C.EBREAK。已对上述候选验证相应掩码外全部位。例子为 0x9002 从 0x00100073 变为 0x000000E7，可能产生跳转和写回。实验映射不能直接用于依赖断点或 HINT 原行为的软件。

## 仿真与表格复查

foldzerorf 和 safecube 均通过 rv32uc-rvc、混合指令、地址回绕及 IRAM 全半字与 CE 保持检查。按本轮约定跳过 C.EBREAK 的展开值断言，保留到达该 PC 的检查。独立复核 26 类正常指令的 910,720 个标准位和 781,777 个 Atto 非 X 位，均与参考映射一致。全部 32 列的输入投影均未发现 ON/OFF 冲突。

## 可复核材料

参考 RTL SHA-256 为 `ff37c3b6e585b731a9e2c298f80c8dc71ca5d6c42f7dff9431c51703e7e59169`。逐码表覆盖原生窗口的全部 16,384 个低半字模式和 49,152 个压缩半字。CSV 中原生的 W 表示整个 32 位窗口，输入单翻掩码只适用于逐位单独尝试。设 m 为某行 Atto 输出 X 掩码，实际输出须满足 `((Y ^ 原始Y) & ~m) == 0`。

按实验树根目录执行。使用项目记录的 Java、Gowin、OSS CAD Suite 环境；原版构建在 STA 审计时返回非零，仍可继续分析生成的 RTL。候选的同名输出目录须为空。

```powershell
$b = 'build/v7117_socdsp0_rv32c_soc'
./script/release_fazy/build.ps1 -Version 7.1.17 -Compressed
python -B script/rvc/sample.py $b build/ref
python -B script/rvc/analyze.py build/ref/map.hex build/analysis
python -B script/rvc/consumer.py $b build/ref/map.hex build/consumer
python -B script/rvc/details.py build/ref/map.hex docs/atto_rvc_dc
./script/release_fazy/build.ps1 -Version 7.1.17 -Compressed -RvcMap safecube
$c = 'build/v7117_socdsp0_rv32c_safecube_soc'
python -B script/rvc/prove.py $b $c build/check_safecube
python -B tests/fazy/atto_rvc.py $c --ebreak-dc
```
