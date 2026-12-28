# 已验证工具链

## 2026-12-27 V4.8.58 重建

本机使用 `C:/Program Files/Eclipse Adoptium/jdk-17.0.21.10002-hotspot/bin/java.exe`（Temurin 17.0.21.1）和 `C:/Program Files (x86)/sbt/bin/sbt-launch.jar` 成功生成 RTL，项目使用 SBT 1.6.0。通过 `script/release_v4858/generate.ps1` 的 `-Java`、`-Launcher` 参数覆盖本机不存在的 `D:/toolsBig` 默认路径。Gowin Education 1.9.11.03 完成综合布线。

回归的历史参考重建使用上述 Java。由于默认 RISC-V GCC 路径缺失，汇编测试临时使用 LLVM Clang 23.1.5、ELF LLD 和 GNU objcopy 2.47。参考 RTL 哈希匹配，失败项重测通过。默认工具路径尚未改动。

## 2026-12-18 Clang RISC-V CoreMark

Windows LLVM 23.1.5 的 `clang.exe` 支持 `riscv32`。CoreMark 构建统一使用项目共享 `tools/ld.lld.exe`，工作树通过 Git 公共目录定位该文件。该文件为 LLVM 的 `lld-link.exe` 副本，使用 ELF LLD 驱动。链接 RISC-V GCC 15.2.0 的 libgcc 提供除法辅助函数。V2.9.3 的 `-Os -flto` 镜像通过 Verilator CoreMark CRC，`-O2 -flto` 超出指令 RAM 容量。复现见 `script/release_v293/test_coremark_clang.ps1`。

## 2026-12-18 V2.5 Verilator 仿真

- OSS CAD Suite 中的 Verilator 5.055（v5.054-312-g4c8586326），Windows x64 WinLibs GCC 16.2.0。
- GCC 默认使用 GNU C++20。此环境编译 Verilator 运行库后链接时报 `std::__cxx11::basic_string` 移动构造函数未定义；显式传入 `USER_CPPFLAGS=-std=gnu++17` 并重新编译全部对象后链接成功。
- 使用 `tests/coremark/test_v25_verilator.ps1 -Iterations 1` 构建并运行。松弛版 CoreMark CRC 通过，计时 1,083,324 拍，与 Icarus 一致。默认关闭波形。
- 脚本使用 OSS CAD Suite、GNU Make、G++、Python 和 Gowin 仿真模型。可通过 `-SuiteRoot` 指定套件目录。生成物位于 `build/coremark/`。
