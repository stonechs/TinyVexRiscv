# Run from a worktree with the raw PC13 builds, routed 16 MHz netlist and ISA images.
param(
  [switch]$RvcLegacyE,
  [switch]$RvcLegacyD6,
  [switch]$SkipIrq,
  [string]$GowinIde = 'C:/Gowin/Gowin_V1.9.11.03_Education_x64/IDE',
  [string]$Suite = "$env:LOCALAPPDATA/oss-cad-suite"
)
$ErrorActionPreference = 'Stop'
if ($RvcLegacyD6 -and $RvcLegacyE) { throw 'Select only one legacy RVC profile' }
$oldPath = $env:PATH
$prim = "$GowinIde/simlib/gw1n/prim_sim.v"
$root = (Resolve-Path "$PSScriptRoot/../..").Path
$number = (Get-Content "$root/VERSION" -Raw).Trim().Replace('.','')
$prefix = "build/asic_v${number}_rvc"
Push-Location $root
try {
  $env:PATH = "$Suite/bin;$Suite/lib;$oldPath"
  foreach ($name in 'rvc_iram_tb','rvc_wrap_tb','irq_state6_tb','routed_iram_tb','routed_rvc_tb') {
    if ($SkipIrq -and $name -eq 'irq_state6_tb') { continue }
    $test = "$root/tests/asic/$name.v"
    $routed = $name.StartsWith('routed_')
    $dir = if ($name -eq 'irq_state6_tb') { "${prefix}_d_irq_soc" }
           elseif ($RvcLegacyE) { "${prefix}_e_soc" }
           elseif ($RvcLegacyD6) { "${prefix}_d6_soc" }
           else { "${prefix}_f2_soc" }
    $netlist = if ($RvcLegacyE) { "$dir/impl/pnr/MuraxV4.vo" } else { "$dir/audit/impl/pnr/MuraxV4.vo" }
    [string[]]$files = if ($routed) { @($netlist, "$dir/gw_jtag.v") }
             else { @("$dir/MuraxJtag.v") }
    & iverilog -g2012 -DSYNTHESIS -DRVC_TEST -s $name -o "$dir/$name.vvp" @files $prim $test
    if ($LASTEXITCODE) { throw "Compile failed for $name" }
    if (!$routed) { Push-Location $dir }
    try {
      $output = & vvp "$root/$dir/$name.vvp"
      $output
      if ($LASTEXITCODE -or !($output -match '^PASS ')) { throw "Simulation failed for $name" }
    } finally { if (!$routed) { Pop-Location } }
  }
} finally {
  $env:PATH = $oldPath
  Pop-Location
}
