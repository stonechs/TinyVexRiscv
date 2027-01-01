param(
  [ValidateRange(6,32)][int]$PcWidth = 13,
  [string]$Design
)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path "$PSScriptRoot/../..").Path
if (!$Design) {
  $number = (Get-Content "$root/VERSION" -Raw).Trim().Replace('.','')
  $suffix = if ($PcWidth -eq 13) { '' } else { "_pc$PcWidth" }
  $Design = "$root/build/asic_v${number}${suffix}_soc"
}
$suite = if ($env:OSS_CAD_SUITE) { $env:OSS_CAD_SUITE } else { "$env:LOCALAPPDATA/oss-cad-suite" }
$ide = if ($env:GOWIN_IDE) { $env:GOWIN_IDE } else { 'C:/Gowin/Gowin_V1.9.11.03_Education_x64/IDE' }
$oldPath = $env:PATH
Push-Location -LiteralPath $Design
try {
  # Match the bus model to the generated CPU, even with a custom -Design.
  $fixedMem = Select-String -Quiet -Path MuraxJtag.v -Pattern 'execute_FazyShift_state'
  $env:PATH = "$suite/bin;$suite/lib;$oldPath"
  & "$suite/bin/iverilog.exe" -g2012 -DSYNTHESIS -s pc_width_tb -P "pc_width_tb.FIXED_MEM=$([int]$fixedMem)" -P "pc_width_tb.PC_WIDTH=$PcWidth" -o pc_width_tb.vvp MuraxJtag.v "$ide/simlib/gw1n/prim_sim.v" "$root/tests/asic/pc_width_tb.v"
  if ($LASTEXITCODE) { throw "PC$PcWidth compilation failed" }
  & "$suite/bin/vvp.exe" pc_width_tb.vvp
  if ($LASTEXITCODE) { throw "PC$PcWidth simulation failed" }
  # The routed test drives all 13 physical IRAM address bits.
  if ($PcWidth -ge 13 -and (Test-Path 'impl/pnr/MuraxV4.vo')) {
    & "$suite/bin/iverilog.exe" -g2012 -DSYNTHESIS -s routed_pc_tb -P "routed_pc_tb.PC_WIDTH=$PcWidth" -o routed_pc_tb.vvp impl/pnr/MuraxV4.vo "$ide/simlib/gw1n/prim_sim.v" "$root/tests/asic/routed_pc_tb.v" gw_jtag.v
    if ($LASTEXITCODE) { throw "PC$PcWidth routed compilation failed" }
    & "$suite/bin/vvp.exe" routed_pc_tb.vvp
    if ($LASTEXITCODE) { throw "PC$PcWidth routed simulation failed" }
  }
} finally {
  $env:PATH = $oldPath
  Pop-Location
}
