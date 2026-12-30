param(
  [string]$RiscvBin = 'C:/Users/maco/AppData/Roaming/xPacks/riscv-none-elf-gcc/xpack-riscv-none-elf-gcc-15.2.0-1/bin',
  [string]$Design
)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path "$PSScriptRoot/../..").Path
$number = (Get-Content "$root/VERSION" -Raw).Trim().Replace('.','')
if (!$Design) { $Design = "$root/build/asic_v${number}_soc" }
$design = (Resolve-Path -LiteralPath $Design).Path
$out = "$design/shift_test"
New-Item -ItemType Directory -Force $out | Out-Null
$source = [IO.File]::ReadAllText("$root/tests/v28_pipeline_shift/exhaustive.S").Replace('li t0, 0xf0030000','li t0, 0x2000')
[IO.File]::WriteAllText("$out/exhaustive.S",$source)
& "$RiscvBin/riscv-none-elf-gcc.exe" '-march=rv32i' '-mabi=ilp32' '-mno-relax' '-nostdlib' '-Wl,--no-relax' '-T' "$root/script/release_v46/benchmark_gp.ld" "$out/exhaustive.S" '-o' "$out/exhaustive.elf"
if ($LASTEXITCODE) { throw 'Assembly failed' }
& "$RiscvBin/riscv-none-elf-objcopy.exe" '-O' 'binary' "$out/exhaustive.elf" "$out/exhaustive.bin"
if ($LASTEXITCODE) { throw 'Objcopy failed' }
& python -B "$root/script/harvard/prepare_split4k.py" "$out/exhaustive.bin" "$out/lanes"
if ($LASTEXITCODE) { throw 'Image preparation failed' }
Copy-Item "$design/MuraxJtag.v*.bin" "$out/lanes" -Force
Push-Location "$out/lanes"
try {
  & "$design/bench/obj/Vbenchmark_ram_tb.exe" '+DIRECTED'
  if ($LASTEXITCODE) { throw 'Shift test failed' }
} finally { Pop-Location }

# Check every falling-edge write using the selected load and fetch protocol.
$suite = if ($env:OSS_CAD_SUITE) { $env:OSS_CAD_SUITE } else { "$env:LOCALAPPDATA/oss-cad-suite" }
$ide = if ($env:GOWIN_IDE) { $env:GOWIN_IDE } else { 'C:/Gowin/Gowin_V1.9.11.03_Education_x64/IDE' }
$previousPath = $env:PATH
Push-Location $design
try {
  # Match the bus model to the generated CPU, even with a custom -Design.
  $fixedMem = Select-String -Quiet -Path MuraxJtag.v -Pattern 'execute_FazyShift_state'
  $env:PATH = "$suite/bin;$suite/lib;$previousPath"
  foreach ($top in 'shift_feedback_tb','serial_mul_tb','branch_shared_tb','shared_pc_tb','pc_sweep_tb','pc_offset_tb','fixed_phase_tb','delayed_lane_tb','immediate_seed_tb') {
    $latency = @()
    if ($fixedMem -and $top -notin 'branch_shared_tb','pc_sweep_tb','immediate_seed_tb') {
      $latency = @('-P', "$top.FIXED_MEM=1")
    }
    & "$suite/bin/iverilog.exe" -g2012 -DSYNTHESIS @latency -s $top -o "$out/$top.vvp" MuraxJtag.v "$ide/simlib/gw1n/prim_sim.v" "$root/tests/asic/$top.v"
    if ($LASTEXITCODE) { throw "$top compilation failed" }
    & "$suite/bin/vvp.exe" "$out/$top.vvp"
    if ($LASTEXITCODE) { throw "$top failed" }
  }
  # Check direct MMIO at both the peripheral and instruction levels.
  $peripherals = [ordered]@{
    timer_bus_tb = 'fazy/timer_bus_tb.v'
    timer_rollover_tb = 'fazy/v5018_timer_rollover_tb.v'
    bounds_decode_tb = 'fazy/v5020_bounds_decode_tb.v'
    pmb_cpu_tb = 'fazy/pmb_cpu_tb.v'
    read_response_tb = 'interconnect/read_response_tb.v'
  }
  foreach ($top in $peripherals.Keys) {
    & "$suite/bin/iverilog.exe" -g2012 -DSYNTHESIS -DFAZY_5023 -DFAZY_RF_PORTS -DFAZY_NO_BOUNDS -DFAZY_RAW_STORE -s $top -o "$out/$top.vvp" MuraxJtag.v "$ide/simlib/gw1n/prim_sim.v" "$root/tests/$($peripherals[$top])"
    if ($LASTEXITCODE) { throw "$top compilation failed" }
    & "$suite/bin/vvp.exe" "$out/$top.vvp"
    if ($LASTEXITCODE) { throw "$top failed" }
  }
  # Check CPU store replication, loader ownership and the single pending ACK.
  $top = 'loader_bus_tb'
  & "$suite/bin/iverilog.exe" -g2012 -DSYNTHESIS -DFAZY_NO_BOUNDS -DFAZY_RAW_STORE -s $top -o "$out/$top.vvp" MuraxJtag.v "$ide/simlib/gw1n/prim_sim.v" "$root/tests/fazy/$top.v"
  if ($LASTEXITCODE) { throw "$top compilation failed" }
  & "$suite/bin/vvp.exe" "$out/$top.vvp"
  if ($LASTEXITCODE) { throw "$top failed" }
  $top = 'jtag_user1_word_loader_sync_tb'
  & "$suite/bin/iverilog.exe" -g2012 -DSYNTHESIS -DAREA_DSP_REG -DFAZY_NO_BOUNDS -DJTAG_BOARD_ACK -DJTAG_ACK_DURING_DROP -s $top -P "$top.USER2_SCAN_WIDTH=8" -P "$top.USER2_SYS_SYNC=1" -o "$out/$top.vvp" MuraxJtag.v "$ide/simlib/gw1n/prim_sim.v" rtl/jtag_user1_word_loader_ram.v rtl/jtag_user1_word_loader_sync_ip.v "$root/tests/jtag/murax_jtag_status8_tb.v"
  if ($LASTEXITCODE) { throw "$top compilation failed" }
  & "$suite/bin/vvp.exe" "$out/$top.vvp"
  if ($LASTEXITCODE) { throw "$top failed" }
  # The routed test uses the default Gowin hierarchy and includes the
  # physical write enable, not just the combinational result.
  if (Test-Path 'impl/pnr/MuraxV4.vo') {
    foreach ($top in 'routed_feedback_tb','routed_pc_tb','routed_load_tb','routed_immediate_tb','routed_iram_tb') {
      & "$suite/bin/iverilog.exe" -g2012 -DSYNTHESIS -s $top -o "$out/$top.vvp" impl/pnr/MuraxV4.vo "$ide/simlib/gw1n/prim_sim.v" "$root/tests/asic/$top.v" gw_jtag.v
      if ($LASTEXITCODE) { throw "$top compilation failed" }
      & "$suite/bin/vvp.exe" "$out/$top.vvp"
      if ($LASTEXITCODE) { throw "$top failed" }
    }
  }
} finally {
  $env:PATH = $previousPath
  Pop-Location
}
