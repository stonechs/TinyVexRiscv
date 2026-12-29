# STA experiment only, default IRQ-off falling-edge IRAM, place 0 / route 1.
# The board PLL is unchanged. This file models 25 MHz, it does not set it.
# Recheck endpoint names and the EX gate before applying to another mapping.
create_clock -name input_clk -period 40.000 [get_ports {clk27M}]
create_clock -name sys_clk -period 40.000 [get_pins {pll_inst/CLKOUT}]
create_clock -name jtag_tck -period 1000 [get_ports {tck_pad_i}]
set_false_path -from [get_clocks {sys_clk}] -to [get_clocks {jtag_tck}]
set_false_path -from [get_clocks {jtag_tck}] -to [get_clocks {sys_clk}]
set_max_delay -from [get_pins {murax/system_spRam/gowinSp16*/DO*}] -to [get_pins {murax/system_instructionRam/ram_ram_*/AD*}] 34.5
set_multicycle_path 2 -setup -from [get_pins {murax/system_instructionRam/ram_ram_*/DO*}] -to [get_pins {murax/system_cpu/FazyPipeline*/* murax/system_cpu/execute_*/* murax/system_cpu/memory_*/* murax/system_cpu/FazyFetch_pending*/* murax/system_apbBridge/*/* murax/system_gpio*/*/* murax/system_readPending*/* murax/system_source*/* murax/system_spRam/*/* murax/system_timer/*/*}]
set_multicycle_path 1 -hold -from [get_pins {murax/system_instructionRam/ram_ram_*/DO*}] -to [get_pins {murax/system_cpu/FazyPipeline*/* murax/system_cpu/execute_*/* murax/system_cpu/memory_*/* murax/system_cpu/FazyFetch_pending*/* murax/system_apbBridge/*/* murax/system_gpio*/*/* murax/system_readPending*/* murax/system_source*/* murax/system_spRam/*/* murax/system_timer/*/*}]
set_multicycle_path 2 -setup -from [get_pins {murax/system_cpu/RegFilePlugin_regFile*/DO*}] -to [get_pins {murax/system_instructionRam/ram_ram_*/AD* murax/system_cpu/FazyFetch_base*/D}]
set_multicycle_path 1 -hold -from [get_pins {murax/system_cpu/RegFilePlugin_regFile*/DO*}] -to [get_pins {murax/system_instructionRam/ram_ram_*/AD* murax/system_cpu/FazyFetch_base*/D}]
set_false_path -setup -from [get_pins {murax/system_cpu/execute_FazyShift*/Q}] -through [get_pins {murax/system_cpu/execute_FazySrc_rs*/F}] -to [get_pins {murax/system_instructionRam/ram_ram_*/AD* murax/system_cpu/FazyFetch_base*/D}]
