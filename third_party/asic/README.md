# AsicNano standard-cell libraries

These files are timing and area data for synthesis. They do not include a complete process design kit. The FPGA flow can run without these files by passing `-SkipArea` to [the board build](../../script/fpga/build.ps1).

## Redistributed files

The two Liberty files below are unchanged copies from [OpenROAD-flow-scripts at 81d3e8f3](https://github.com/The-OpenROAD-Project/OpenROAD-flow-scripts/tree/81d3e8f335dfeac866a6e60726a3b3be13dd0e12/flow/platforms). Keep their original notices, attribution and the accompanying Apache License 2.0 when redistributing. The repository's own license does not replace these licenses.

| Library and corner | Upstream data | License | SHA-256 |
|---|---|---|---|
| Nangate Open Cell Library, typical 1.10 V, 25 °C | [NangateOpenCellLibrary_typical.lib](https://github.com/The-OpenROAD-Project/OpenROAD-flow-scripts/blob/81d3e8f335dfeac866a6e60726a3b3be13dd0e12/flow/platforms/nangate45/lib/NangateOpenCellLibrary_typical.lib) | [Nangate45 license](nangate45/LICENSE) | `8d540a4d4cf6d09d27c87ad067857a9c0c2eeb023ab7a56e058cd3113db4e9b1` |
| SkyWater SKY130 HD, TT 1.80 V, 25 °C | [sky130_fd_sc_hd__tt_025C_1v80.lib](https://github.com/The-OpenROAD-Project/OpenROAD-flow-scripts/blob/81d3e8f335dfeac866a6e60726a3b3be13dd0e12/flow/platforms/sky130hd/lib/sky130_fd_sc_hd__tt_025C_1v80.lib) | [SKY130 HD license](sky130/LICENSE) | `ec0e1067a35c8bf20b11e58d1e8ac53326067e4dac84a125cc1b917a3518d0d9` |

- Nangate Inc., copyright 2004–2011. The [platform notes](https://github.com/The-OpenROAD-Project/OpenROAD-flow-scripts/blob/81d3e8f335dfeac866a6e60726a3b3be13dd0e12/flow/platforms/nangate45/README.md) identify the Apache release of this non-manufacturable research library. The file retains its original header. The [license](https://github.com/The-OpenROAD-Project/OpenROAD-flow-scripts/blob/81d3e8f335dfeac866a6e60726a3b3be13dd0e12/flow/platforms/nangate45/LICENSE) is from the same release of the platform.
- SkyWater Technology provided the [high-density standard cells](https://github.com/google/skywater-pdk-libs-sky130_fd_sc_hd/tree/ac7fb61f06e6470b94e8afdf7c25268f62fbd7b1). The [license](https://github.com/google/skywater-pdk-libs-sky130_fd_sc_hd/blob/ac7fb61f06e6470b94e8afdf7c25268f62fbd7b1/LICENSE) comes from that project's distribution.

## Local SAED32 setup

Synopsys SAED32 RVT is excluded from Git. If authorized, place `saed32rvt_ss0p75v125c.lib` in the ignored `saed32/` directory, or set `SAED32_LIB`. Do not commit the file. The pinned SHA-256 is `a2f46b410985e5b9993c45723969cfc9cd171f429ae1156e74bff1c087fef1c1`. See [environment setup](../../docs/environment.md) for the required version.

[The ASIC evaluator](../../script/asic/nangate45.py) checks the input digest before mapping. It uses `--lib`, then the corresponding `NANGATE45_LIB`, `SKY130_LIB` or `SAED32_LIB` variable, then this directory, then a legacy local cache. The pinned SRAM output driver is a project timing model in `script/asic`.
