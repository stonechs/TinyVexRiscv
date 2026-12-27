param(
    [string]$Java='D:/toolsBig/java17/jdk-17.0.21.1+2/bin/java.exe',
    [string]$Launcher='D:/toolsBig/sbt-launch-1.6.0.jar',
    [string]$Upstream="$PSScriptRoot/../../../upstream",
    [string]$OutputDirectory='build/v4824_soc',
    [ValidateRange(6,32)][int]$PcWidth=13,
    [switch]$DebugBranchAlignment
)
$ErrorActionPreference='Stop'
$root=(Resolve-Path "$PSScriptRoot/../..").Path
# On master the board lives in a subdirectory. Both pinned revisions
# use paths relative to the Git repository root.
$repo = & git -C $root rev-parse --show-toplevel
if ($LASTEXITCODE) { throw "Cannot locate the Git repository for $root" }
$work=Join-Path $root 'build/v4824_sbt'
if ([IO.Path]::IsPathRooted($OutputDirectory)) { $out=$OutputDirectory }
else { $out=Join-Path $root $OutputDirectory }
New-Item -ItemType Directory -Force "$work/project",$out | Out-Null
# The differential tests require a byte-identical V4.8.24 reference.
# Keep the original bus and memory files with the CPU across source moves.
$areaRevision='08fda2060cffccc35d3052e8226df35d4b70be6b'
& git -C $repo archive --format=zip "--output=$work/area.zip" $areaRevision src/area/scala `
    src/main/scala/vexriscv/demo/DirectApbBridge.scala src/main/scala/vexriscv/demo/HarvardMemoryDecoder.scala `
    script/release_v28/scala/MuraxDataSp4k.scala script/release_v445/MuraxInstructionDualPort.scala script/release_v442/boot.hex
if ($LASTEXITCODE) { throw "Need V4.8.24 commit $areaRevision" }
[IO.Compression.ZipFile]::ExtractToDirectory("$work/area.zip","$work/area-$areaRevision",$true)
$env:VEX_REFERENCE_4824="$work/area-$areaRevision"
# Use only the pinned upstream Scala tree. A developer's local experiments
# in the sibling checkout must not silently change the release configuration.
$revision='baf7dc82f855eddaf5b0a20a6802c526f127e38a'
$env:VEX_UPSTREAM="$work/upstream-$revision"
if (!(Test-Path "$Upstream/.git")) { $Upstream=$repo }
& git -C $Upstream archive --format=zip "--output=$work/upstream.zip" $revision build.sbt project/build.properties src/main/scala
if ($LASTEXITCODE) { throw "Need SpinalHDL/VexRiscv commit $revision in -Upstream (default ../upstream)" }
[IO.Compression.ZipFile]::ExtractToDirectory("$work/upstream.zip",$env:VEX_UPSTREAM,$true)
Copy-Item "$env:VEX_UPSTREAM/build.sbt" "$work/build.sbt" -Force
Copy-Item "$env:VEX_UPSTREAM/project/build.properties" "$work/project/build.properties" -Force
Copy-Item "$PSScriptRoot/area.sbt" "$work/area.sbt" -Force
$env:VEX_BOOT_HEX="$env:VEX_REFERENCE_4824/script/release_v442/boot.hex"
$env:VEX_OUT=(Resolve-Path $out).Path.Replace('\','/')
Push-Location $work
try {
    & $Java '-Dsbt.override.build.repos=true' "-Dsbt.repository.config=$root/script/release_v4819/spinal/repositories" '-Dsbt.supershell=false' '-Dsbt.log.noformat=true' '-jar' $Launcher "runMain vexriscv.demo.GenerateArea $PcWidth $($DebugBranchAlignment.IsPresent)"
    if ($LASTEXITCODE) { throw 'Full SpinalHDL CPU generation failed' }
} finally { Pop-Location }
