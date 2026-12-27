# Area 源码布局

- `area/scala` 保存 CPU 和 SoC 的 Scala 源码。
- `board/tangnano4k` 保存当前板级 RTL、约束和 JTAG 接口。
- `firmware/murax` 保存当前构建使用的固件镜像。
- `jtag` 和 `main` 保留早期公共源码。

历史版本快照位于 `../archive/legacy-src`。默认构建通过 `../build.ps1` 调用 V4.8.57 构建脚本。
