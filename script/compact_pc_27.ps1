# Isolated 27 MHz candidate based on fb981680, separate from the V4.8.61 delivery.
param([string]$Gowin = 'gw_sh.exe')
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path "$PSScriptRoot/..").Path
$out = Join-Path $root 'build/final27'
& "$PSScriptRoot/release_v4861/build.ps1" -GenerateOnly -OutputDirectory $out
$cst = Join-Path $out 'rtl/murax_tangnano4k_jtag.cst'
$source = [IO.File]::ReadAllText($cst)
if ([regex]::Matches($source, 'DSP_R19\[1\]').Count -ne 2) { throw 'Expected two DSP half blocks' }
[IO.File]::WriteAllText($cst, $source.Replace('DSP_R19[1]', 'DSP_R19[3]'))
$tcl = Join-Path $out 'build_gowin.tcl'
$route = [IO.File]::ReadAllText($tcl)
if (!$route.Contains('set_option -route_option 1')) { throw 'Unexpected base routing strategy' }
[IO.File]::WriteAllText($tcl, $route.Replace('set_option -route_option 1','set_option -route_option 2'))
Push-Location $out
try {
    & $Gowin build_gowin.tcl 2>&1 | Tee-Object -FilePath gowin.log
    if ($LASTEXITCODE -or !(Select-String -Path gowin.log -Pattern 'Bitstream generation completed' -Quiet)) {
        throw 'Gowin build failed'
    }
    $report = Get-Content 'impl/pnr/MuraxV4_tr_content.html' -Raw
    $freq = [regex]::Matches($report, '>([0-9.]+)\(MHz\)</td>')
    $checks = [regex]::Matches($report, 'Numbers of (Setup|Hold) Violated Endpoints</td>\s*<td[^>]*>(\d+)')
    $paths = [regex]::Matches($report, '(?s)<h4>Timing Path Constraint\[\d+\]: set_max_delay [^<]+ 37\.037</h4>\s*<h3>Path1</h3>.*?Slack</td>\s*<td>([-.0-9]+)')
    if ($freq.Count -lt 2 -or $checks.Count -ne 2 -or $paths.Count -ne 3) { throw 'Incomplete timing report' }
    $mhz = [double]$freq[1].Groups[1].Value
    Write-Output "sys_clk Fmax $mhz MHz"
    foreach ($r in $checks) {
        if ([int]$r.Groups[2].Value -ne 0) { throw $r.Groups[1].Value }
    }
    foreach ($r in $paths) {
        $slack = [double]$r.Groups[1].Value
        Write-Output "Max delay slack $slack ns"
        if ($slack -lt 0) { throw 'Max delay violation' }
    }
    if ($mhz -le 27) { throw 'Fmax must exceed 27 MHz' }
} finally { Pop-Location }
