# 已验证工具链

## 2027-01-01 Nangate45 自动修复和 SRAM 读通路

Windows x64、Python 3.12、Yosys 0.71+50、Z3 4.15.5。Nangate45 TT 库位置为 `$env:LOCALAPPDATA/Vex/nangate45/NangateOpenCellLibrary_typical.lib`，支持 `NANGATE45_LIB` 指定同哈希副本。常规构建读取仓库中的 [SRAM 输出 Liberty](../script/asic/sram45_dout.lib)，不依赖 ngspice。

- OpenSTA 2.0.17 由 QEMU 11.2.0 在内存中运行，不使用网络或修改系统安装。首次在仓库根目录执行 `python -B script/asic/sta_prepare.py --fetch`，已缓存时去掉 `--fetch`。本次从既有实验复用锁定包并重新核对 SHA-256，使用 7-Zip 26.04 解包。[依赖清单](../script/asic/sta_vm_lock.json)中的 Linux current 地址若已滚动，应使用已验证的同哈希缓存。新环境使用独立的 `build/vm`，不要混入其他版本的 pre.cpio。设置 `STA_VM_DIR` 可复用兼容的 VM 目录。原生 OpenSTA 可通过 `STA_NATIVE` 指定可执行文件，本轮实测为 VM 模式。
- 重新表征时在仓库根目录运行 `python -B script/asic/sram_dout.py --fetch`、`python -B script/asic/sram_array.py`。已缓存时可省略 `--fetch`。Windows ngspice 38 的本地副本位于 `build/ram45/ng/Library/bin/ngspice_con.exe`。脚本锁定 conda-forge 安装包及 OpenRAM 的感放、位单元、nominal NMOS/PMOS 模型哈希。输出在 `build/ram45/`。用 `python -B tests/asic/drive45_test.py --spice` 对比新结果与仓库内的表格，表征脚本不会自动替换默认数据。
- [评估入口和选项](asic_nangate45.md)及[本轮结果](asic_reports/asic_v6.1.8_ng45.md)。

## 2026-12-31 AsicNano V6.1.4 开源 FPGA 构建

Windows x64 实测 OSS CAD Suite 20261118，Yosys 0.71+50（583f380c6），nextpnr-himbaechel 0.11.1-103-ge811ba48，随包 gowin_pack。脚本优先读取 `OSS_CAD_SUITE`，Windows 默认 `%LOCALAPPDATA%\oss-cad-suite`，也可使用现有 PATH。仅子进程修改 PATH。Scala 生成沿用项目的 Java 17 和 sbt 1.6.0。综合和布线不调用 Gowin IDE，单独运行 Icarus 板级仿真需 Gowin Education 1.9.11.03 的 GW1N `prim_sim.v`。详见[验证命令](asic_reports/asic_v6.1.4.md)。

## 2026-12-31 AsicNano V6.1.2 Espresso

实验工作树内的 `build/esp/espresso.exe` 为 [Berkeley Espresso 2.3 移植源码](https://github.com/classabbyamp/espresso-logic/tree/85265139e9598852f9388d293658a1977a829a01) 的 Windows x64 构建。MinGW-w64 GCC 16.2.0，`-std=gnu89 -O2 -fcommon -I.`。用 `script/asic/espresso_build.py` 校验归档 SHA-256，局部适配资源计时和随机接口，使用系统 strdup。未安装至系统 PATH。验证包括 32 输入、73 输出 PLA 的 F/D/R 集合读回、Espresso 默认和 -efast 的逐位 BDD 检查、ABC CEC 与布线后 Yosys SAT。详见[命令和数据](asic_reports/asic_v6.1.2_espresso.md)。

## 2026-12-30 AsicNano V6.0.41 指令验证

四个测试集的提交与归档 SHA-256 见 [upstream.json](../tests/asic/isa/upstream.json)，由 `python -B tests/asic/isa/fetch.py` 放入本工作树的 `third_party`。使用 Python 3.12.10、xPack riscv-none-elf-gcc 15.2.0-1、OSS CAD Suite 20261118 的 Icarus 和 Yosys 0.71+50，以及 Gowin Education 1.9.11.03 的 GW1N prim_sim.v 和 Programmer。仿真与 SAT 子进程将 OSS CAD Suite 的 bin、lib 依次放到 PATH 首位，避免加载冲突的 DLL。未改变系统 PATH。

PyGen 选指令方法使用 `build/isa/dvdeps` 内的 bitstring 5.0.0 和 tibs 2.0.2。复现时在工作树根目录执行以下命令。

~~~powershell
python -m pip install --target build/isa/dvdeps --only-binary=:all: bitstring==5.0.0 tibs==2.0.2
~~~

上游要求的 pyboolector 3.2.4.20240823.1 没有匹配的本机二进制包，源码包元数据版本为 3.2.4。未安装完整 PyVSC 环境，未运行 UVM 或 Sail。[测试范围和命令](asic_reports/asic_v6.0.41_isa.md)。

## 2026-12-30 AsicNano SKY130 HD

使用下方 Nangate45 流程的 Python、Yosys 和 ABC。SkyWater 130 nm 选用 [高密度库](https://skywater-pdk.readthedocs.io/en/main/contents/libraries/sky130_fd_sc_hd/README.html) `sky130_fd_sc_hd`，TT、1.80 V、25 °C。Liberty 取自 [OpenROAD 的 sky130hd 平台](https://github.com/The-OpenROAD-Project/OpenROAD-flow-scripts/blob/e6d1da77a540ea5a06ab35155dd2dccda34c57bf/flow/platforms/sky130hd/config.mk)，文件大小 12,800,135 字节。以下命令首次下载并校验，库文件保存在仓库外。

~~~powershell
$rev = 'e6d1da77a540ea5a06ab35155dd2dccda34c57bf'
$file = 'sky130_fd_sc_hd__tt_025C_1v80.lib'
$dir = Join-Path $env:LOCALAPPDATA 'Vex/sky130'
$lib = Join-Path $dir $file
if (!(Test-Path -LiteralPath $lib)) {
  New-Item -ItemType Directory -Force -Path $dir | Out-Null
  Invoke-WebRequest -UseBasicParsing -Uri "https://raw.githubusercontent.com/The-OpenROAD-Project/OpenROAD-flow-scripts/$rev/flow/platforms/sky130hd/lib/$file" -OutFile $lib
}
if ((Get-FileHash -LiteralPath $lib -Algorithm SHA256).Hash -ne 'EC0E1067A35C8BF20B11E58D1E8AC53326067E4DAC84A125CC1B917A3518D0D9') { throw 'Unexpected SKY130 HD library' }
python -B script/asic/nangate45.py build/asic_v6034_compact25_soc --tech sky130
~~~

库路径优先级为 `--lib`、`SKY130_LIB`、上述本机缓存。路径可以替换，文件哈希必须相同。输出位于构建目录下的 `sky130/`。具体单元筛选和寄存器堆边界见[评估报告](asic_sky130.md)。

## 2026-12-28 ASIC 分支 SAED32 RVT SS

使用下列 Nangate45 流程相同的 Python、Yosys 和 ABC。可选的 Synopsys 32/28 nm 教育库为 `saed32rvt_ss0p75v125c.lib`，2012-02-06 修订版，SS、0.75 V、125 °C。库文件不随项目分发。[Synopsys 大学计划](https://www.synopsys.com/academic-research/university.html)提供 Generic Libraries 入口。请按适用许可使用。

脚本查找 `%LOCALAPPDATA%\Vex\saed32\saed32rvt_ss0p75v125c.lib`，也可以用环境变量 `SAED32_LIB` 或参数 `--lib` 指定已有文件。已验证文件为 61,615,937 字节，SHA-256 为 `a2f46b410985e5b9993c45723969cfc9cd171f429ae1156e74bff1c087fef1c1`。其他工艺角或修订版需要重新核对格式和映射结果。

在已有的构建目录上运行 `python -B script/asic/nangate45.py build/asic_v6014_soc --tech saed32`。输出位于该构建的 `saed32/`。见[两版报告](asic_saed32.md)和[ABC 兼容性说明](known_failures.md)。

## 2026-12-28 ASIC 分支 Yosys + Nangate45

Windows x64 上使用 Python 3.12.10 和 OSS CAD Suite 20261118 中的 Yosys 0.71+50（`583f380c6`）及随附 ABC、`+/gowin/cells_sim.v`。脚本优先使用 `OSS_CAD_SUITE`，本机默认为 `%LOCALAPPDATA%\oss-cad-suite`。仅子进程的 PATH 增加套件的 bin 和 lib 目录。

使用 [OpenROAD-flow-scripts Nangate45 平台](https://github.com/The-OpenROAD-Project/OpenROAD-flow-scripts/blob/master/flow/platforms/nangate45/config.mk) 的 typical Liberty，revision 1.0，1.10 V，25 °C。库保留在本机缓存。以下命令首次下载并核对版本，若上游内容变化则停止。

```powershell
$lib = "$env:LOCALAPPDATA\Vex\nangate45\NangateOpenCellLibrary_typical.lib"
New-Item -ItemType Directory -Force (Split-Path $lib) | Out-Null
if (!(Test-Path -LiteralPath $lib)) {
  Invoke-WebRequest -UseBasicParsing -Uri 'https://raw.githubusercontent.com/The-OpenROAD-Project/OpenROAD-flow-scripts/master/flow/platforms/nangate45/lib/NangateOpenCellLibrary_typical.lib' -OutFile $lib
}
if ((Get-FileHash -Algorithm SHA256 -LiteralPath $lib).Hash -ne '8D540A4D4CF6D09D27C87AD067857A9C0C2EEB023AB7A56E058CD3113DB4E9B1') { throw 'Unexpected Nangate45 library' }
python -B script/asic/nangate45.py build/asic_v6014_soc
```

可用环境变量 `NANGATE45_LIB` 或参数 `--lib` 指定同一份库。脚本每次运行均复核 SHA-256。已完成 [V6.0.13 和 V6.0.14 面积评估](asic_nangate45.md)。

## 2026-12-18 Clang RISC-V CoreMark

Windows LLVM 23.1.5 的 `clang.exe` 支持 `riscv32`。CoreMark 构建统一使用项目共享 `tools/ld.lld.exe`，工作树通过 Git 公共目录定位该文件。该文件为 LLVM 的 `lld-link.exe` 副本，使用 ELF LLD 驱动。链接 RISC-V GCC 15.2.0 的 libgcc 提供除法辅助函数。V2.9.3 的 `-Os -flto` 镜像通过 Verilator CoreMark CRC，`-O2 -flto` 超出指令 RAM 容量。复现见 `script/release_v293/test_coremark_clang.ps1`。

## 2026-12-18 V2.5 Verilator 仿真

- OSS CAD Suite 中的 Verilator 5.055（v5.054-312-g4c8586326），Windows x64 WinLibs GCC 16.2.0。
- GCC 默认使用 GNU C++20。此环境编译 Verilator 运行库后链接时报 `std::__cxx11::basic_string` 移动构造函数未定义；显式传入 `USER_CPPFLAGS=-std=gnu++17` 并重新编译全部对象后链接成功。
- 使用 `tests/coremark/test_v25_verilator.ps1 -Iterations 1` 构建并运行。松弛版 CoreMark CRC 通过，计时 1,083,324 拍，与 Icarus 一致。默认关闭波形。
- 脚本使用 OSS CAD Suite、GNU Make、G++、Python 和 Gowin 仿真模型。可通过 `-SuiteRoot` 指定套件目录。生成物位于 `build/coremark/`。
