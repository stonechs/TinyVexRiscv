param(
  [switch]$InterruptEnable,
  [string]$Java = (Get-Command java.exe).Source,
  [string]$Launcher = 'C:/Program Files (x86)/sbt/bin/sbt-launch.jar',
  [string]$Gowin = 'C:/Gowin/Gowin_V1.9.11.03_Education_x64/IDE/bin/gw_sh.exe'
)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path "$PSScriptRoot/../..").Path
$version = (Get-Content "$root/VERSION" -Raw).Trim()
Write-Output "ASIC V$version"
$suffix = if ($InterruptEnable) { '_irq_soc' } else { '_soc' }
$name = "asic_v$($version.Replace('.',''))$suffix"
$out = "$root/build/$name"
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
$tcl = "$out/build_gowin.tcl"
(Get-Content $tcl) -replace 'set_option -route_option 1','set_option -route_option 2' | Set-Content $tcl -Encoding ascii
$irq = [int]$InterruptEnable.IsPresent
& "$root/script/release_v4844/generate.ps1" -Java $Java -Launcher $Launcher -OutputDirectory $out -InterruptEnable $irq
Push-Location $out
try {
  & $Gowin build_gowin.tcl 2>&1 | Tee-Object -FilePath gowin.log
  if ($LASTEXITCODE -or !(Select-String gowin.log -Pattern 'Bitstream generation completed' -Quiet) -or !(Test-Path impl/pnr/MuraxV4.fs)) { throw 'Gowin build failed' }
} finally { Pop-Location }
