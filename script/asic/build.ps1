param(
  [switch]$InterruptEnable,
  [string]$Java = (Get-Command java.exe).Source,
  [string]$Launcher = 'C:/Program Files (x86)/sbt/bin/sbt-launch.jar',
  [string]$Gowin = 'C:/Gowin/Gowin_V1.9.11.03_Education_x64/IDE/bin/gw_sh.exe',
  [switch]$SkipArea,
  [ValidateRange(6,32)][int]$PcWidth = 13,
  [switch]$Phased27,
  [switch]$Reuse25,
  [switch]$Compact25,
  [ValidateSet("base","a","ac","acb","state6")][string]$Ff50
)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path "$PSScriptRoot/../..").Path
$version = (Get-Content "$root/VERSION" -Raw).Trim()
Write-Output "ASIC V$version PC=$PcWidth"
$suffix = if ($InterruptEnable) { '_irq_soc' } else { '_soc' }
if ($Phased27) {
  if ($InterruptEnable -or $PcWidth -ne 13) { throw 'Phased27 is validated only for PC13 with IRQ disabled' }
  $suffix = '_27_soc'
}
if ($Compact25) { $Reuse25 = $true }
if ($Reuse25) {
  if ($Phased27 -or $InterruptEnable -or $PcWidth -ne 13) { throw 'Reuse25 requires PC13, IRQ off, without Phased27' }
  $suffix = if ($Compact25) { '_compact25_soc' } else { '_25_soc' }
}
$widthSuffix = if ($PcWidth -eq 13) { '' } else { "_pc$PcWidth" }
$name = "asic_v$($version.Replace('.',''))$widthSuffix$suffix"
$packedOut = $null
if ($Ff50) {
  if ($Phased27 -or $Reuse25 -or $InterruptEnable -or $PcWidth -ne 13) {
    throw 'Ff50 requires PC13, IRQ off, without other placement profiles'
  }
  $Ff50 = $Ff50.ToLowerInvariant()
  $name = "${name}_ff50_$Ff50"
} elseif (!$Phased27 -and !$Reuse25 -and !$InterruptEnable -and $PcWidth -eq 13) {
  # Keep the final directory stable for firmware, tests and area mapping.
  # An explicit -Ff50 state6 still builds the unpacked reference only.
  $Ff50 = 'state6'
  $packedOut = "$root/build/$name"
  if (Test-Path -LiteralPath $packedOut) { throw "Output already exists: $packedOut" }
  $name = "${name}_guide"
}
$out = "$root/build/$name"
if ($Reuse25) {
  # Retain legacy output directory names without applying APB-only pins.
  Write-Warning 'Using V6.0.36 PMB placement. For the old APB placement use tag asic-v6.0.35.'
  $Ff50 = 'acb'
}
if (Test-Path "$out/impl") { throw "Build already exists: $out" }
New-Item -ItemType Directory -Force $out, "$out/firmware" | Out-Null
Copy-Item "$root/src/board/tangnano4k/rtl","$root/src/board/tangnano4k/gw_jtag.v","$root/script/release_v4844/MuraxV4.8.44.gprj","$root/script/release_v4844/build_gowin.tcl" -Destination $out -Recurse -Force
Copy-Item "$root/src/firmware/fazy/boot.hex" "$out/firmware/" -Force
if (!$InterruptEnable) {
  $top = "$out/rtl/top.v"
  $text = [IO.File]::ReadAllText($top).Replace('    input wire irq_pin,' + "`n",'').Replace('    input wire irq_pin,' + "`r`n",'').Replace('.io_gpioA_read(irq_pin)', ".io_gpioA_read(1'b0)")
  [IO.File]::WriteAllText($top,$text)
  $cst = "$out/rtl/murax_tangnano4k_jtag.cst"
  $text = [IO.File]::ReadAllText($cst) -replace '(?m)^# External interrupt input.*\r?\n','' -replace '(?m)^IO_LOC "irq_pin".*\r?\n','' -replace '(?m)^IO_PORT "irq_pin".*\r?\n',''
  [IO.File]::WriteAllText($cst,$text)
}
if ($Phased27) {
  # Use the same endpoint groups as the 25 MHz experiment. The board
  # clock is already 27 MHz. Only the two STA clock periods change.
  $sdc = [IO.File]::ReadAllText("$PSScriptRoot/iram_yrx_25.sdc")
  $sdc = $sdc.Replace('40.000','37.037').Replace('25 MHz','27 MHz').Replace('place 0','place 2')
  [IO.File]::WriteAllText("$out/rtl/murax_tangnano4k_jtag.sdc",$sdc)
  $tcl = [IO.File]::ReadAllText("$out/build_gowin.tcl")
  [IO.File]::WriteAllText("$out/build_gowin.tcl",$tcl.Replace('run all',"set_option -gen_text_timing_rpt 1`nset_option -gen_sdf 1`nrun all"))
}
# The PMB profile sets its routing options in ff50.py.
$irq = [int]$InterruptEnable.IsPresent
Write-Output ("RTL profile: " + $(if ($Ff50) { $Ff50 } else { 'base (legacy)' }))
$previousProfile = $env:VEX_FF50
try {
  $env:VEX_FF50 = if ($Ff50) { $Ff50 } else { 'base' }
  & "$root/script/release_v4844/generate.ps1" -Java $Java -Launcher $Launcher -OutputDirectory $out -PcWidth $PcWidth -InterruptEnable $irq
} finally { $env:VEX_FF50 = $previousProfile }
if ($Ff50) {
  & python -B "$PSScriptRoot/ff50.py" $Ff50 $out prepare
  if ($LASTEXITCODE) { throw 'FF50 profile preparation failed' }
}
Push-Location $out
try {
  & $Gowin build_gowin.tcl 2>&1 | Tee-Object -FilePath gowin.log
  if ($LASTEXITCODE -or !(Select-String gowin.log -Pattern 'Bitstream generation completed' -Quiet) -or !(Test-Path impl/pnr/MuraxV4.fs)) { throw 'Gowin build failed' }
  if ($Phased27) {
    $report = [IO.File]::ReadAllText("$out/impl/pnr/MuraxV4.tr")
    if ($report -notmatch 'sys_clk\s+27\.000\(MHz\)' -or
        $report -notmatch '(?m)^<Numbers of Setup Violated Endpoints>:0\s*$' -or
        $report -notmatch '(?m)^<Numbers of Hold Violated Endpoints>:0\s*$') {
      throw '27 MHz timing failed or report incomplete. Check impl/pnr/MuraxV4.tr'
    }
  }
} finally { Pop-Location }
if ($packedOut) {
  # This checks both mappings and the exact reference and final placements.
  & python -B "$PSScriptRoot/compact_state6.py" $out $packedOut --stage C --timing-mhz 25.62 --gowin (Get-Command $Gowin).Source
  if ($LASTEXITCODE) { throw 'Compact state6 build or placement check failed' }
  $out = $packedOut
} elseif ($Ff50) {
  & python -B "$PSScriptRoot/ff50.py" $Ff50 $out check
  if ($LASTEXITCODE) { throw 'FF50 mapping or timing check failed' }
}
if (!$SkipArea) {
  & python -B "$root/script/asic/nangate45.py" $out
  if ($LASTEXITCODE) { throw "FPGA build completed. Retry area only: python -B script/asic/nangate45.py $out" }
}
