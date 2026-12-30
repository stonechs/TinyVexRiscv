set_multicycle_path -from [get_pins {murax/system_cpu/RegFilePlugin_regFile*/DO*}] -to [get_pins {murax/system_cpu/RegFilePlugin_regFile*/DI*}] -setup -end 2
set_multicycle_path -from [get_pins {murax/system_cpu/RegFilePlugin_regFile*/DO*}] -to [get_pins {murax/system_cpu/RegFilePlugin_regFile*/DI*}] -hold -end 1
set_multicycle_path -from [get_pins {murax/system_instructionRam/ram_ram_*/DO*}] -through [get_pins {murax/system_cpu/execute_FazyMul_unit/lower/DOUT*}] -rise_to [get_clocks {sys_clk}] -setup -end 2
set_multicycle_path -from [get_pins {murax/system_instructionRam/ram_ram_*/DO*}] -through [get_pins {murax/system_cpu/execute_FazyMul_unit/lower/DOUT*}] -rise_to [get_clocks {sys_clk}] -hold -end 1
set_multicycle_path -from [get_pins {murax/system_instructionRam/ram_ram_*/DO*}] -to [get_pins {murax/system_cpu/FazyFetch_heldPc_*/D}] -setup -end 2
set_multicycle_path -from [get_pins {murax/system_instructionRam/ram_ram_*/DO*}] -to [get_pins {murax/system_cpu/FazyFetch_heldPc_*/D}] -hold -end 1
set_multicycle_path -from [get_pins {murax/system_instructionRam/ram_ram_*/DO*}] -to [get_pins {murax/system_cpu/execute_FazyMul_unit/upper/A*}] -setup -end 2
set_multicycle_path -from [get_pins {murax/system_instructionRam/ram_ram_*/DO*}] -to [get_pins {murax/system_cpu/execute_FazyMul_unit/upper/A*}] -hold -end 1
set_multicycle_path -from [get_pins {murax/system_instructionRam/ram_ram_*/DO*}] -to [get_pins {murax/system_cpu/execute_FazyMul_unit/upper/B*}] -setup -end 2
set_multicycle_path -from [get_pins {murax/system_instructionRam/ram_ram_*/DO*}] -to [get_pins {murax/system_cpu/execute_FazyMul_unit/upper/B*}] -hold -end 1
set_multicycle_path -from [get_pins {murax/system_instructionRam/ram_ram_*/DO*}] -to [get_pins {murax/system_spRam/gowinSp16*/DI*}] -setup -end 2
set_multicycle_path -from [get_pins {murax/system_instructionRam/ram_ram_*/DO*}] -to [get_pins {murax/system_spRam/gowinSp16*/DI*}] -hold -end 1
set_multicycle_path -from [get_pins {murax/system_instructionRam/ram_ram_*/DO*}] -to [get_pins {murax/system_cpu/execute_FazyMul_unit/upper/C???*}] -setup -end 2
set_multicycle_path -from [get_pins {murax/system_instructionRam/ram_ram_*/DO*}] -to [get_pins {murax/system_cpu/execute_FazyMul_unit/upper/C???*}] -hold -end 1
