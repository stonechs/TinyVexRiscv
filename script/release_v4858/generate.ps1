param(
    [string]$Java='D:/toolsBig/java17/jdk-17.0.21.1+2/bin/java.exe',
    [string]$Launcher='D:/toolsBig/sbt-launch-1.6.0.jar',
    [string]$OutputDirectory='',
    [ValidateRange(6,32)][int]$PcWidth=13,
    [switch]$DebugBranchAlignment,
    [switch]$CheckBounds,
    [switch]$SkipLoaderAlignmentCheck,
    [switch]$DisableDataAddressDecode,
    [ValidateSet('RAM','GPIO','TIMER')][string]$FixedDataTarget='RAM',
    [switch]$CheckArithmeticOverflow,
    [switch]$DisableExplicitMuxLut
)
$ErrorActionPreference='Stop'
$root=(Resolve-Path "$PSScriptRoot/../..").Path
$work=Join-Path $root 'build/v4858_sbt'
if (!$OutputDirectory) {
    $OutputDirectory = if ($DisableExplicitMuxLut) { 'build/v4858_inferred' } else { 'build/v4858_soc' }
}
if ([IO.Path]::IsPathRooted($OutputDirectory)) { $out=$OutputDirectory }
else { $out=Join-Path $root $OutputDirectory }
New-Item -ItemType Directory -Force "$work/project",$out | Out-Null
# Build from the pinned upstream snapshot checked into src/.
$upstream = Join-Path $root 'src/upstream/vexriscv'
Copy-Item "$upstream/build.sbt" "$work/build.sbt" -Force
Copy-Item "$upstream/project/build.properties" "$work/project/build.properties" -Force
Copy-Item "$PSScriptRoot/area.sbt" "$work/area.sbt" -Force
$env:VEX_BOOT_HEX="$root/src/firmware/murax/boot.hex"
$env:VEX_OUT=(Resolve-Path $out).Path.Replace('\','/')
Push-Location $work
try {
    & $Java '-Dsbt.override.build.repos=true' "-Dsbt.repository.config=$root/script/release_v4819/spinal/repositories" '-Dsbt.supershell=false' '-Dsbt.log.noformat=true' '-jar' $Launcher "runMain vexriscv.demo.GenerateArea $PcWidth $($DebugBranchAlignment.IsPresent) $($CheckBounds.IsPresent) $(!$SkipLoaderAlignmentCheck.IsPresent) $(!$DisableDataAddressDecode.IsPresent) $FixedDataTarget $($CheckArithmeticOverflow.IsPresent) $(!$DisableExplicitMuxLut.IsPresent)"
    if ($LASTEXITCODE) { throw 'Full SpinalHDL CPU generation failed' }
} finally { Pop-Location }
