param([switch]$GenerateOnly, [switch]$CheckBounds, [switch]$SkipLoaderAlignmentCheck,
      [switch]$DisableDataAddressDecode, [ValidateSet('RAM','GPIO','TIMER')][string]$FixedDataTarget='RAM',
      [switch]$CheckArithmeticOverflow, [string]$OutputDirectory='', [string]$Gowin=$env:GOWIN_SH,
      [switch]$DisableExplicitMuxLut, [switch]$OssCad)
$ErrorActionPreference='Stop'
$root=(Resolve-Path "$PSScriptRoot/../..").Path
if ($OssCad -and $GenerateOnly) { throw 'Choose either -OssCad or -GenerateOnly' }
if (!$OutputDirectory) {
    $OutputDirectory = if ($DisableExplicitMuxLut) { 'build/v4862_inferred' } else { 'build/v4862_soc' }
    if ($OssCad) { $OutputDirectory += '_oss' }
}
if ([IO.Path]::IsPathRooted($OutputDirectory)) { $out=$OutputDirectory }
else { $out=Join-Path $root $OutputDirectory }
if ($OssCad -and (Test-Path -LiteralPath $out)) { throw "Use a fresh OSS output directory: $out" }
$source = "$root/src/firmware/murax"
New-Item -ItemType Directory -Force $out | Out-Null
Copy-Item "$root/src/board/tangnano4k/rtl","$root/src/board/tangnano4k/gw_jtag.v","$PSScriptRoot/MuraxV4.8.62.gprj","$PSScriptRoot/build_gowin.tcl" -Destination $out -Recurse -Force
# Use the fixed-latency board wrapper with the unchanged V4.8.50 loader.
New-Item -ItemType Directory -Force "$out/firmware" | Out-Null
Copy-Item "$source/*" "$out/firmware/" -Force
Copy-Item "$PSScriptRoot/murax_tangnano4k_jtag.sdc" "$out/rtl/" -Force
Add-Content -LiteralPath "$out/rtl/murax_tangnano4k_jtag.cst" -Value @(
    'INS_LOC "murax/system_cpu/execute_AreaMul_unit/halfProduct" DSP_R19[3][A];'
    'INS_LOC "murax/system_cpu/execute_AreaMul_unit/halfProduct_1" DSP_R19[3][B];'
)
if ($CheckBounds) {
    $top = Get-Content "$out/rtl/top.v" -Raw
    [IO.File]::WriteAllText("$out/rtl/top.v", $top.Replace("parameter CHECK_BOUNDS = 0", "parameter CHECK_BOUNDS = 1"))
}
if ($SkipLoaderAlignmentCheck) {
    $top = Get-Content "$out/rtl/top.v" -Raw
    [IO.File]::WriteAllText("$out/rtl/top.v", $top.Replace("parameter CHECK_ALIGNMENT = 1", "parameter CHECK_ALIGNMENT = 0"))
}
& "$PSScriptRoot/generate.ps1" -OutputDirectory $out -CheckBounds:$CheckBounds -SkipLoaderAlignmentCheck:$SkipLoaderAlignmentCheck -DisableDataAddressDecode:$DisableDataAddressDecode -FixedDataTarget $FixedDataTarget -CheckArithmeticOverflow:$CheckArithmeticOverflow -DisableExplicitMuxLut:$DisableExplicitMuxLut
if ($OssCad) {
    & python -B "$root/script/oss_fpga.py" $out
    if ($LASTEXITCODE) { throw "Yosys FPGA synthesis failed: $out" }
    return
}
if ($GenerateOnly) { Write-Output "V4.8.62 project ready in $out"; return }
if (!$Gowin) {
    $version='Gowin_V1.9.11.03_Education_x64/IDE/bin/gw_sh.exe'
    $Gowin=@("$env:LOCALAPPDATA/Programs/GowinEdu/$version","C:/Gowin/$version",
        (Get-Command gw_sh.exe -ErrorAction SilentlyContinue).Source) |
        Where-Object { $_ -and (Test-Path -LiteralPath $_ -PathType Leaf) } | Select-Object -First 1
}
if (!$Gowin) { throw 'Set GOWIN_SH to the full path of gw_sh.exe' }
Push-Location $out
try {
    & $Gowin build_gowin.tcl 2>&1 | Tee-Object -FilePath gowin.log
    if ($LASTEXITCODE -or !(Select-String -LiteralPath gowin.log -Pattern 'Bitstream generation completed' -Quiet) -or
        !(Test-Path impl/pnr/MuraxV4.fs)) { throw 'V4.8.62 build failed, see gowin.log' }
    $report=Get-Content impl/pnr/MuraxV4_tr_content.html -Raw
    $summary = [regex]::Matches($report, '<td>([^<]+)</td>\s*<td>(Setup|Hold)</td>\s*<td>([-0-9.]+)</td>\s*<td>([0-9]+)</td>')
    if (!$summary.Count) { throw 'Timing summary missing from Gowin report' }
    foreach ($row in $summary) {
        if ([int]$row.Groups[4].Value -gt 0) {
            Write-Warning "$($row.Groups[1].Value) $($row.Groups[2].Value) TNS $($row.Groups[3].Value) ns, $($row.Groups[4].Value) failing endpoints. See the timing report."
        }
    }
    # When several limits share an endpoint the frequency summary can omit
    # a slower path. Check each reported max-delay group at the board period.
    $paths = [regex]::Matches($report, '(?s)<h4>Timing Path Constraint\[(\d+)\]: set_max_delay ([^<]+) ([\d.]+)</h4>\s*<h3>Path1</h3>.*?Slack</td>\s*<td>([-\d.]+)</td>')
    foreach ($path in $paths) {
        $limit = [double]$path.Groups[3].Value
        $slack = [double]$path.Groups[4].Value
        $margin = [Math]::Round(37.037 - $limit + $slack, 3)
        Write-Output "Constraint $($path.Groups[1].Value) slack $slack ns, margin at 27 MHz $margin ns"
        if ($margin -lt 0) { Write-Warning "Path exceeds the 27 MHz period. Check $($path.Groups[2].Value)" }
    }
} finally { Pop-Location }
