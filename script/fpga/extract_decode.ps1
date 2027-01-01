# Generate the PC13 state6 profile and stop before FPGA synthesis.
param(
    [switch]$GenerateOnly,
    [string]$OutputDirectory = 'build/auto_decode',
    [string]$Java = (Get-Command java.exe).Source,
    [string]$Launcher = 'C:/Program Files (x86)/sbt/bin/sbt-launch.jar',
    [switch]$Uncompressed
)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path "$PSScriptRoot/../..").Path
if (![IO.Path]::IsPathRooted($OutputDirectory)) {
    $OutputDirectory = Join-Path $root $OutputDirectory
}
if (Test-Path -LiteralPath $OutputDirectory) {
    throw "Use a fresh directory for this build: $OutputDirectory"
}
$raw = Join-Path $OutputDirectory 'raw'
$profile = @{VEX_FF50='state6'; VEX_RVC_RF25='0'; VEX_COMPRESSED='1'; VEX_RVC_STEP='m'; VEX_IRQ_STAGE=''}
if ($Uncompressed) {
    if (!$GenerateOnly) { throw '-Uncompressed requires -GenerateOnly' }
    $profile.VEX_COMPRESSED = '0'
    $profile.VEX_RVC_STEP = ''
}
$previous = @{}
foreach ($key in @($profile.Keys) + @('VEX_OUT','VEX_BOOT_HEX')) {
    $previous[$key] = [Environment]::GetEnvironmentVariable($key)
}
try {
    foreach ($key in $profile.Keys) {
        [Environment]::SetEnvironmentVariable($key,$profile[$key])
    }
    & "$root/script/release_v4844/generate.ps1" -Java $Java -Launcher $Launcher -OutputDirectory $raw -PcWidth 13 -InterruptEnable 0
} finally {
    foreach ($key in $previous.Keys) {
        [Environment]::SetEnvironmentVariable($key,$previous[$key])
    }
}
if ($GenerateOnly) { return }
& python -B "$PSScriptRoot/auto_decode.py" "$raw/MuraxJtag.v" "$OutputDirectory/ab"
if ($LASTEXITCODE) { throw "Decoder extraction failed. See $OutputDirectory/ab" }
