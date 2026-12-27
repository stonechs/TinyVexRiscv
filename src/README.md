# Source layout

* fazy/scala/ contains the Fazy CPU and SoC implementation.
* memory/scala/ contains the Harvard decoder and Fazy on-chip data and instruction RAM components.
* bus/scala/ contains the APB bridge.
* upstream/vexriscv/ contains the pinned VexRiscv base sources and build metadata. See UPSTREAM.md and LICENSE.
* board/tangnano4k/ contains the board RTL, constraints and JTAG wrapper.
* firmware/fazy/ contains the boot image and firmware templates.