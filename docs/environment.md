# 已验证工具链

## 2027-01-01 Atto V7.1.18 组合 SAT

Python 3.12.10，工作树内使用 `python -m pip install --only-binary=:all: --target build/truth33/vendor python-sat==1.9.dev28 six==1.17.0`。脚本从该目录导入 PySAT，CaDiCaL195 与 Glucose42 均已通过[联合掩码验证](atto_rvc_dc/window_sat.md)。未更改全局 Python。

## 2026-12-27 Fazy V5.0.30

本机的旧版 D:/toolsBig Java 和 sbt-launch 路径已失效。Fazy 构建入口优先读取 JAVA_HOME、SBT_HOME，可通过 -Java、-Launcher 覆盖。已验证 Eclipse Adoptium 17.0.21.1+2、SBT 1.6.0、SpinalHDL 1.13.0，综合使用 Gowin Education 1.9.11.03。仿真使用 OSS CAD Suite 及 Gowin gw1n/prim_sim.v。基准脚本查询 PATH 中的 GNU Make，使用 Git for Windows 的 sh 和 xargs，保留 GNU C++17 选项。命令见 [V5.0.30 报告](fazy_reports/fazy_v5.0.30.md)。

## 2026-12-18 Clang RISC-V CoreMark

Windows LLVM 23.1.5 的 `clang.exe` 支持 `riscv32`。CoreMark 构建统一使用项目共享 `tools/ld.lld.exe`，工作树通过 Git 公共目录定位该文件。该文件为 LLVM 的 `lld-link.exe` 副本，使用 ELF LLD 驱动。链接 RISC-V GCC 15.2.0 的 libgcc 提供除法辅助函数。V2.9.3 的 `-Os -flto` 镜像通过 Verilator CoreMark CRC，`-O2 -flto` 超出指令 RAM 容量。复现见 `script/release_v293/test_coremark_clang.ps1`。

## 2026-12-18 V2.5 Verilator 仿真

- OSS CAD Suite 中的 Verilator 5.055（v5.054-312-g4c8586326），Windows x64 WinLibs GCC 16.2.0。
- GCC 默认使用 GNU C++20。此环境编译 Verilator 运行库后链接时报 `std::__cxx11::basic_string` 移动构造函数未定义；显式传入 `USER_CPPFLAGS=-std=gnu++17` 并重新编译全部对象后链接成功。
- 使用 `tests/coremark/test_v25_verilator.ps1 -Iterations 1` 构建并运行。松弛版 CoreMark CRC 通过，计时 1,083,324 拍，与 Icarus 一致。默认关闭波形。
- 脚本使用 OSS CAD Suite、GNU Make、G++、Python 和 Gowin 仿真模型。可通过 `-SuiteRoot` 指定套件目录。生成物位于 `build/coremark/`。
