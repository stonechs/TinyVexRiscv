# Run from a worktree with the raw PC13 builds, routed 16 MHz netlist and ISA images.
param(
  [string]$GowinIde = 'C:/Gowin/Gowin_V1.9.11.03_Education_x64/IDE',
  [string]$Suite = "$env:LOCALAPPDATA/oss-cad-suite"
)
$ErrorActionPreference = 'Stop'
$oldPath = $env:PATH
$prim = "$GowinIde/simlib/gw1n/prim_sim.v"
$root = (Resolve-Path "$PSScriptRoot/../..").Path
$number = (Get-Content "$root/VERSION" -Raw).Trim().Replace('.','')
$prefix = "build/asic_v${number}_rvc_d"
Push-Location $root
try {
  $env:PATH = "$Suite/bin;$Suite/lib;$oldPath"
  foreach ($name in 'rvc_iram_tb','rvc_wrap_tb','irq_state6_tb','routed_iram_tb','routed_rvc_tb') {
    $test = "$root/tests/asic/$name.v"
    $routed = $name.StartsWith('routed_')
    $dir = if ($routed) { "${prefix}_phase16" }
           elseif ($name -eq 'irq_state6_tb') { "${prefix}_irq_soc" }
           else { "${prefix}_soc" }
    [string[]]$files = if ($routed) { @("$dir/impl/pnr/MuraxV4.vo", "$dir/gw_jtag.v") }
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
