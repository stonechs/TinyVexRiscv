# Run from the matching version commit. Version selects the output directory.
param(
    [Parameter(Mandatory)][ValidateSet('5.0.1','5.0.2','5.0.3','5.0.4','5.0.5','5.0.6','5.0.7','5.0.8','5.0.10','5.0.11','5.0.12','5.0.13','5.0.14','5.0.15','5.0.16','5.0.17','5.0.18','5.0.19','5.0.20','5.0.21','5.0.22','5.0.23','5.0.24','5.0.25','5.0.26','5.0.27','5.0.28','5.0.29','5.0.30','5.0.31','5.0.32','5.0.33','5.0.34','5.0.35','5.0.36','7.1.0','7.1.1','7.1.2','7.1.3','7.1.4','7.1.5','7.1.6','7.1.7','7.1.8','7.1.9','7.1.10','7.1.11','7.1.12','7.1.13','7.1.14','7.1.15','7.1.16','7.1.17','7.1.18')][string]$Version,
    [string]$Gowin = $env:GOWIN_SH,
    [ValidateSet(0,1)][int]$DspOutputReg = 1,
    [ValidateSet(0,1,3)][int]$SocDsp = 0,
    [ValidateSet(0,1)][int]$BoundsCheck = 0,
    [ValidateSet(0,1)][int]$InterruptEnable = 0,
    [ValidateSet(20,24,32)][int]$TimerBits = 32,
    [string]$Java,
    [string]$Launcher,
    [ValidateSet(0,1)][int]$ExplicitMux2 = 1,
    [ValidateSet(0,1)][int]$RvcOptimize = 1,
    [switch]$Compressed,
    [switch]$OssCad
)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path "$PSScriptRoot/../..").Path
$number = $Version.Replace('.','')
# Atto V7.1.x uses the Fazy V5.0.36 placement and routing profile.
if ($Version -in '7.1.0','7.1.1','7.1.2','7.1.3','7.1.4','7.1.5','7.1.6','7.1.7','7.1.8','7.1.9','7.1.10','7.1.11','7.1.12','7.1.13','7.1.14','7.1.15','7.1.16','7.1.17','7.1.18') { $Version = '5.0.36' }
$suffix = if ($DspOutputReg -eq 0) { "_ext" } else { "" }
if ($SocDsp -ne 3) { $suffix += "_socdsp$SocDsp" }
if ($Compressed) {
    if ($number -notin '7117','7118' -or !$DspOutputReg -or $InterruptEnable -or $BoundsCheck -or
        !$ExplicitMux2 -or $SocDsp -ne 0 -or $TimerBits -ne 32) {
        throw 'RV32C requires the Atto default hardware profile with IRQ disabled'
    }
    $suffix += "_rv32c"
    if ($number -eq '7117') { $RvcOptimize = 0 }
    elseif (!$RvcOptimize) { $suffix += "_readable" }
}
if ($InterruptEnable) { $suffix += "_irq" }
if ($TimerBits -ne 32) { $suffix += "_t$TimerBits" }
if ($BoundsCheck) { $suffix += "_bounds" }
if (!$ExplicitMux2) { $suffix += "_nomux2" }
$out = "$root/build/v${number}${suffix}_soc"
if ($OssCad) {
    $out += '_oss'
    if (Test-Path -LiteralPath $out) { throw "Use a fresh OSS output directory: $out" }
}
if (Test-Path "$out/impl") { throw "Build already exists: $out" }
New-Item -ItemType Directory -Force $out | Out-Null
$board = "$root/src/board/tangnano4k"
Copy-Item "$board/rtl","$board/gw_jtag.v","$root/script/release_v4844/MuraxV4.8.44.gprj","$root/script/release_v4844/build_gowin.tcl" -Destination $out -Recurse -Force
New-Item -ItemType Directory -Force "$out/firmware" | Out-Null
Copy-Item "$root/src/firmware/fazy/*" "$out/firmware/" -Force
if (!$InterruptEnable) {
    $top = Join-Path $out 'rtl/top.v'
    $sourceText = [IO.File]::ReadAllText($top)
    $sourceText = $sourceText.Replace('    input wire irq_pin,' + "`n", '').Replace('    input wire irq_pin,' + "`r`n", '').Replace('.io_gpioA_read(irq_pin)', ".io_gpioA_read(1'b0)")
    [IO.File]::WriteAllText($top, $sourceText)
    $cst = Join-Path $out 'rtl/murax_tangnano4k_jtag.cst'
    $constraint = [IO.File]::ReadAllText($cst) -replace '(?m)^# External interrupt input.*\r?\n', '' -replace '(?m)^IO_LOC "irq_pin".*\r?\n', '' -replace '(?m)^IO_PORT "irq_pin".*\r?\n', ''
    [IO.File]::WriteAllText($cst, $constraint)
}
if ($Version -in '5.0.32','5.0.33','5.0.34','5.0.35','5.0.36' -and $DspOutputReg) {
    # Keep both 36x18 macros in one DSP block on Tang Nano 4K.
    $cst = Join-Path $out 'rtl/murax_tangnano4k_jtag.cst'
    Add-Content -LiteralPath $cst -Encoding ascii -Value @(
        ''
        'INS_LOC "murax/system_cpu/execute_FazyMul_unit/lower" DSP_R19[3][A];'
        'INS_LOC "murax/system_cpu/execute_FazyMul_unit/upper" DSP_R19[3][B];'
    )
}
if ($BoundsCheck) {
    $top = Join-Path $out 'rtl/top.v'
    $sourceText = [IO.File]::ReadAllText($top)
    $updated = $sourceText.Replace('localparam BOUNDS_CHECK = 0;', 'localparam BOUNDS_CHECK = 1;')
    if ($updated -eq $sourceText) { throw 'Missing board bounds configuration' }
    [IO.File]::WriteAllText($top, $updated)
}
if ($Version -in '5.0.19','5.0.20','5.0.21','5.0.22','5.0.23','5.0.24','5.0.25','5.0.26','5.0.27','5.0.28','5.0.29','5.0.30','5.0.31','5.0.32','5.0.33','5.0.34','5.0.35','5.0.36') {
    # V5.0.34 and later select the load sign in parallel on the shared DSP path.
    # Keep placement 0 for the older inferred-mux datapath.
    $tcl = Join-Path $out 'build_gowin.tcl'
    $options = (Get-Content -LiteralPath $tcl) -replace 'set_option -route_option 1', 'set_option -route_option 2'
    if (!$ExplicitMux2 -and ($Version -notin '5.0.34','5.0.35','5.0.36' -or $InterruptEnable -or !$DspOutputReg)) {
        $options = $options -replace 'set_option -place_option 2', 'set_option -place_option 0'
    }
    $options | Set-Content -LiteralPath $tcl -Encoding ascii
}
$serialTiming = $number -in '7115','7116','7117','7118' -and $DspOutputReg -and
    $ExplicitMux2 -and $SocDsp -eq 0 -and !$BoundsCheck -and $TimerBits -eq 32
if ($serialTiming) {
    $sdc = Join-Path $out 'rtl/murax_tangnano4k_jtag.sdc'
    $rules = Get-Content "$PSScriptRoot/atto_serial.sdc"
    if ($Compressed) {
        # rvcHalf and IRAM DO are captured together and have the same lifetime.
        $rules += @($rules | Where-Object { $_.Contains('ram_ram_*/DO*') } |
            ForEach-Object { $_.Replace('ram_ram_*/DO*','rvcHalf*/Q') })
    }
    Add-Content -LiteralPath $sdc -Encoding ascii -Value (@('') + $rules)
}
if (!$Java) {
    $Java = @("$env:JAVA_HOME/bin/java.exe", 'D:/toolsBig/java17/jdk-17.0.21.1+2/bin/java.exe',
        (Get-Command java.exe -ErrorAction SilentlyContinue).Source) |
        Where-Object { $_ -and (Test-Path -LiteralPath $_ -PathType Leaf) } | Select-Object -First 1
}
if (!$Launcher) {
    $Launcher = @("$env:SBT_HOME/bin/sbt-launch.jar", 'D:/toolsBig/sbt-launch-1.6.0.jar') |
        Where-Object { Test-Path -LiteralPath $_ -PathType Leaf } | Select-Object -First 1
}
if (!$Java -or !$Launcher) { throw 'Set JAVA_HOME and SBT_HOME or specify -Java and -Launcher.' }
& "$root/script/release_v4844/generate.ps1" -Java $Java -Launcher $Launcher -OutputDirectory $out -DspOutputReg $DspOutputReg -SocDsp $SocDsp -BoundsCheck $BoundsCheck -InterruptEnable $InterruptEnable -TimerBits $TimerBits -ExplicitMux2 $ExplicitMux2 -Compressed:$Compressed -RvcOptimize $RvcOptimize
if ($OssCad) {
    & python -B "$root/script/oss_fpga.py" $out
    if ($LASTEXITCODE) { throw "Yosys FPGA synthesis failed: $out" }
    return
}
if (!$Gowin) {
    $Gowin = @("$env:LOCALAPPDATA/Programs/GowinEdu/Gowin_V1.9.11.03_Education_x64/IDE/bin/gw_sh.exe",
        'C:/Gowin/Gowin_V1.9.11.03_Education_x64/IDE/bin/gw_sh.exe',
        (Get-Command gw_sh.exe -ErrorAction SilentlyContinue).Source) |
        Where-Object { $_ -and (Test-Path -LiteralPath $_ -PathType Leaf) } | Select-Object -First 1
}
if (!$Gowin) { throw 'Set GOWIN_SH to gw_sh.exe' }
Push-Location $out
try {
    & $Gowin build_gowin.tcl 2>&1 | Tee-Object -FilePath gowin.log
    if ($LASTEXITCODE -or !(Select-String -LiteralPath gowin.log -Pattern 'Bitstream generation completed' -Quiet) -or
        !(Test-Path impl/pnr/MuraxV4.fs)) { throw 'Gowin build failed' }
} finally { Pop-Location }
if ($serialTiming) {
    python -B "$PSScriptRoot/check_serial_timing.py" $out
    if ($LASTEXITCODE) { throw 'Serial timing report check failed' }
}
