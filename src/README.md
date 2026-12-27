# Area 源码布局

- `area/scala/` 保存 Area CPU 和 SoC 的 Scala 源码。
- `bus/scala/` 保存 APB 桥。
- `memory/scala/` 保存地址译码和片上 RAM 实现。
- `upstream/vexriscv/` 保存固定上游提交的 Scala 源码及构建配置，版本见 `UPSTREAM.md`。
- `board/tangnano4k/` 保存板级 RTL、约束和 JTAG 接口。
- `firmware/murax/` 保存固件镜像和启动镜像。

默认构建通过 `../build.ps1` 调用 V4.8.57 构建脚本。
