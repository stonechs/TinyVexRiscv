# 已验证工具链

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
