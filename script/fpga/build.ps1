param(
  [string]$AutoStaSource,
  [string]$AutoStaOutput,
  [switch]$AutoStaRvi27,
  [switch]$AutoStaRvc25,
  [ValidateRange(20,25)][double]$AutoStaRvcIrqMHz,
  [ValidateRange(20,27)][double]$AutoStaIrqMHz,
  [switch]$AutoStaBaseline,
  [switch]$AutoStaBoardClock,
  [switch]$InterruptEnable,
  [switch]$CompressedEnable,
  [switch]$RvcRf25,
  [switch]$RvcLegacyE,
  [switch]$RvcLegacyD6,
  [ValidatePattern('^(a?b?c?d?|m)$')][string]$RvcStep,
  [string]$RvcGuide,
  [switch]$ReferenceRoute,
  [ValidateSet('base','a','ab','abc')][string]$IrqStage,
  [string]$Java = (Get-Command java.exe).Source,
  [string]$Launcher = 'C:/Program Files (x86)/sbt/bin/sbt-launch.jar',
  [string]$Gowin = 'C:/Gowin/Gowin_V1.9.11.03_Education_x64/IDE/bin/gw_sh.exe',
  [switch]$SkipArea,
  [switch]$EPost,
  [switch]$Release,
  [ValidateRange(6,32)][int]$PcWidth = 13,
  [switch]$Phased27,
  [switch]$Reuse25,
  [switch]$Compact25,
  [ValidateSet("base","a","ac","acb","state6")][string]$Ff50,
  [switch]$OssCad,
  [switch]$OssRoute
)
$ErrorActionPreference = 'Stop'
# Analysis of an existing routed board. Do not re-elaborate Scala, regenerate
# RAM contents, modify the PLL or overwrite the original project.
if ($AutoStaSource -or $AutoStaOutput -or $AutoStaBaseline -or $AutoStaBoardClock -or $AutoStaRvi27 -or $AutoStaRvc25 -or $AutoStaRvcIrqMHz -or $AutoStaIrqMHz) {
  if (!$AutoStaSource -or !$AutoStaOutput) { throw 'Specify both -AutoStaSource and a new -AutoStaOutput directory' }
  foreach ($key in $PSBoundParameters.Keys) {
    if ($key -notin @('AutoStaSource','AutoStaOutput','AutoStaBaseline','AutoStaBoardClock','AutoStaRvi27','AutoStaRvc25','AutoStaRvcIrqMHz','AutoStaIrqMHz','Gowin')) {
      throw "Option $key cannot be combined with timing replay"
    }
  }
  $options = @()
  if ($AutoStaBaseline) { $options += '--baseline' }
  if ($AutoStaRvi27) { $options += '--rvi27' }
  if ($AutoStaRvc25) { $options += '--rvc25' }
  if ($AutoStaRvcIrqMHz) { $options += @('--rvc-irq-mhz', $AutoStaRvcIrqMHz.ToString([cultureinfo]::InvariantCulture)) }
  if ($AutoStaIrqMHz) { $options += @('--irq-mhz', $AutoStaIrqMHz.ToString([cultureinfo]::InvariantCulture)) }
  if ($AutoStaBoardClock) { $options += '--board-clock' }
  & python -B "$PSScriptRoot/auto_sta.py" $AutoStaSource $AutoStaOutput --gowin (Get-Command $Gowin).Source @options
  if ($LASTEXITCODE) { throw 'Automatic timing proof or placement verification failed' }
  $result = Get-Content -LiteralPath (Join-Path $AutoStaOutput 'summary.json') -Raw | ConvertFrom-Json
  if ($result.measured.setup -lt 0 -or $result.measured.hold -lt 0 -or
      $result.measured.violations.Setup -or $result.measured.violations.Hold -or $result.detail.sys_net_slack -lt 0) {
    Write-Warning 'Timing target missed. Analysis only. Never program the generated bitstream.'
  }
  return
}
if (($Release -or $EPost) -and ($SkipArea -or $OssCad -or $RvcLegacyD6)) {
  throw 'E_post requires ASIC evaluation of the current RTL or C2 profile.'
}
function Invoke-BoardAsicEvaluation([string]$Design) {
  & "$PSScriptRoot/../asic/evaluate.ps1" -Design $Design -EPost:$EPost -Release:$Release -RvcLegacyD6:$RvcLegacyD6
}
if ($RvcLegacyD6 -and $RvcLegacyE) { throw 'Select only one legacy RVC profile' }
$root = (Resolve-Path "$PSScriptRoot/../..").Path
$version = (Get-Content "$root/VERSION" -Raw).Trim()
Write-Output "ASIC V$version PC=$PcWidth"
if ($OssRoute -and !$OssCad) { throw '-OssRoute requires -OssCad' }
if ($OssCad) {
  if ($InterruptEnable -or $PcWidth -ne 13 -or $IrqStage -or $Ff50 -or $Phased27 -or
      $Reuse25 -or $Compact25 -or $RvcStep -or $RvcGuide -or $RvcRf25 -or $RvcLegacyE -or $RvcLegacyD6 -or $ReferenceRoute) {
    throw 'Experimental OSS CAD builds support PC13 without IRQ, with optional -CompressedEnable only.'
  }
  # Generate the hierarchical RTL without invoking any Gowin tools or D6 mapping.
  $profile = if ($CompressedEnable) { 'oss_rvc' } else { 'oss' }
  $target = if ($OssRoute) { 'pnr' } else { 'synth' }
  $out = "$root/build/asic_v$($version.Replace('.',''))_${profile}_$target"
  & "$PSScriptRoot/extract_decode.ps1" -GenerateOnly -Uncompressed:(!$CompressedEnable) `
      -OutputDirectory $out -Java $Java -Launcher $Launcher
  $options = @()
  if ($OssRoute) { $options += '--route' }
  & python -B -u "$PSScriptRoot/oss_board.py" "$out/raw" "$out/fpga" @options
  if ($LASTEXITCODE -eq 2) { throw "OSS 20 MHz timing failed. See $out/fpga/pnr.log" }
  if ($LASTEXITCODE) { throw "OSS FPGA build failed. See $out/fpga" }
  Write-Output "Experimental OSS FPGA output: $out/fpga"
  return
}
$suffix = if ($InterruptEnable) { '_irq_soc' } else { '_soc' }
if (($RvcLegacyE -or $RvcLegacyD6) -and (!$CompressedEnable -or $InterruptEnable -or $RvcStep -or $RvcRf25 -or $ReferenceRoute)) {
  throw 'Legacy RVC requires -CompressedEnable without IRQ or other profiles'
}
if ($RvcRf25) {
  if (!$CompressedEnable -or $InterruptEnable -or $RvcStep -or $ReferenceRoute) {
    throw 'RvcRf25 requires the compressed PC13 build without IRQ or other experiments'
  }
  $suffix = "_rf25$suffix"
}
if ($RvcStep) {
  if (!$CompressedEnable) { throw 'RVC steps require -CompressedEnable' }
  $RvcStep = $RvcStep.ToLowerInvariant()
  $suffix = "_$RvcStep$suffix"
}
if ($RvcGuide -and (!$RvcStep -or $InterruptEnable)) { throw 'Guide requires a non-IRQ RVC step' }
$irqOut = $null
$irqProfile = $null
if ($CompressedEnable -or $ReferenceRoute) {
  if ($PcWidth -ne 13 -or $IrqStage -or $Ff50 -or $Phased27 -or $Reuse25 -or $Compact25) {
    throw 'Reference routing requires PC13 state6 without legacy profiles'
  }
  if ($CompressedEnable) { $suffix = "_rvc_d$suffix" } else { $suffix = "_ref$suffix" }
  if ($InterruptEnable) { $irqProfile = 'abc' }
} elseif ($IrqStage) {
  if (!$InterruptEnable -or $PcWidth -ne 13) { throw 'IrqStage requires -InterruptEnable and PC13' }
  $IrqStage = $IrqStage.ToLowerInvariant()
  $suffix = "_irq_${IrqStage}_soc"
  if ($IrqStage -ne 'base') { $irqProfile = $IrqStage }
} elseif ($InterruptEnable -and $PcWidth -eq 13) {
  # Keep the public IRQ output path stable. First discover the mapped pins,
  # then rebuild with the audited half-cycle IRQ and MRET paths.
  $irqProfile = 'abc'
  $irqOut = "$root/build/asic_v$($version.Replace('.',''))$suffix"
  if (Test-Path -LiteralPath $irqOut) { throw "Output already exists: $irqOut" }
  $suffix += '_guide'
}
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
if ($CompressedEnable -or $ReferenceRoute) {
  $Ff50 = 'state6'
} elseif ($Ff50) {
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
# Only the no-IRQ PC13 profile has a mapped consumer and timing proof.
$rvcMapped = $CompressedEnable -and !$InterruptEnable -and !$RvcStep -and !$RvcRf25 -and !$RvcLegacyE -and !$ReferenceRoute
if ($rvcMapped) {
  $stage = if ($RvcLegacyD6) { 'd6' } else { 'f2' }
  $out = "$root/build/asic_v$($version.Replace('.',''))_rvc_${stage}_soc"
  $work = "${out}_work"
  foreach ($target in $work,$out) {
    if (Test-Path -LiteralPath $target) { throw "Output already exists: $target" }
  }
  $tool = (Get-Command $Gowin).Source
  Write-Output "RVC $stage PC13, state6, Scala C2"
  & "$PSScriptRoot/extract_decode.ps1" -OutputDirectory $work -Java $Java -Launcher $Launcher -GenerateOnly
  & python -B -u "$PSScriptRoot/rvc_$stage.py" $work $out --gowin $tool
  if ($LASTEXITCODE) { throw 'RVC mapped optimization, equivalence or timing check failed' }
  New-Item -ItemType Directory "$out/firmware" | Out-Null
  Copy-Item "$root/src/firmware/fazy/boot.hex" "$out/firmware/"
  Write-Output "RVC $stage build: $out"
  if ($RvcLegacyD6) {
    Write-Warning 'D6 STA checks 16 MHz and a 20 ns RF address budget. Board PLL output is 20 MHz.'
  } else {
    Write-Warning 'S36 excludes 362 HINTs, 0x0000 and C.EBREAK from the F2 proof. C.NOP is retained.'
    Write-Warning 'S36 STA checks 20 MHz with a 25 ns RF budget and the next-fetch setup exception. Board PLL output is 20 MHz.'
  }
  if (!$SkipArea) {
    Invoke-BoardAsicEvaluation $out
  }
  return
}
# Retain the legacy E and RF25 routes for explicit comparisons.
$rvcPacked = $CompressedEnable -and !$InterruptEnable -and !$RvcStep
if ($rvcPacked) {
  $prefix = "$root/build/asic_v$($version.Replace('.',''))"
  if ($RvcRf25) { $prefix += "_rf25" }
  $rvcPhase = "${prefix}_rvc_d_phase16"
  $rvcOut = "${prefix}_rvc_e_soc"
  foreach ($target in $rvcPhase,$rvcOut) {
    if (Test-Path -LiteralPath $target) { throw "Output already exists: $target" }
  }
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
  # clock is 20 MHz. This explicit 27 MHz profile changes STA only.
  $sdc = [IO.File]::ReadAllText("$PSScriptRoot/iram_yrx_25.sdc")
  $sdc = $sdc.Replace('40.000','37.037').Replace('25 MHz','27 MHz').Replace('place 0','place 2')
  [IO.File]::WriteAllText("$out/rtl/murax_tangnano4k_jtag.sdc",$sdc)
  $tcl = [IO.File]::ReadAllText("$out/build_gowin.tcl")
  [IO.File]::WriteAllText("$out/build_gowin.tcl",$tcl.Replace('run all',"set_option -gen_text_timing_rpt 1`nset_option -gen_sdf 1`nrun all"))
}
# The PMB profile sets its routing options in ff50.py.
$irq = [int]$InterruptEnable.IsPresent
Write-Output ("RTL profile: " + $(if ($irqProfile) { "state6 IRQ $irqProfile" } elseif ($Ff50) { $Ff50 } else { 'base (legacy)' }))
$previousProfile = $env:VEX_FF50
$previousIrq = $env:VEX_IRQ_STAGE
try {
  $previousCompressed = $env:VEX_COMPRESSED
  $previousStep = $env:VEX_RVC_STEP
  $previousRf25 = $env:VEX_RVC_RF25
  $env:VEX_RVC_RF25 = [int]$RvcRf25.IsPresent
  $env:VEX_RVC_STEP = $RvcStep
  $env:VEX_COMPRESSED = [int]$CompressedEnable.IsPresent
  $env:VEX_IRQ_STAGE = $irqProfile
  $env:VEX_FF50 = if ($irqProfile) { 'state6' } elseif ($Ff50) { $Ff50 } else { 'base' }
  & "$root/script/release_v4844/generate.ps1" -Java $Java -Launcher $Launcher -OutputDirectory $out -PcWidth $PcWidth -InterruptEnable $irq
} finally {
  $env:VEX_RVC_STEP = $previousStep
  $env:VEX_RVC_RF25 = $previousRf25
  $env:VEX_COMPRESSED = $previousCompressed
  $env:VEX_FF50 = $previousProfile
  $env:VEX_IRQ_STAGE = $previousIrq
}
if ($irqProfile) {
  $rtl = [IO.File]::ReadAllText("$out/MuraxJtag.v")
  if ($rtl -notmatch 'execute_FazyShift_state' -or
      ($rtl -match 'FazyFetch_irqAddress <=') -ne ($irqProfile -eq 'a') -or
      ($rtl -match 'areaInterruptSample') -ne ($irqProfile -eq 'abc')) {
    throw 'Generated RTL does not match the requested IRQ stage'
  }
}
if ($CompressedEnable -or $ReferenceRoute) {
  # Reuse only the audited SDC. Always re-check its endpoints after routing.
  if ($RvcGuide) {
    Copy-Item "$RvcGuide/rtl/murax_tangnano4k_jtag.sdc" "$out/rtl/" -Force
  }
  $tcl = [IO.File]::ReadAllText("$out/build_gowin.tcl")
  [IO.File]::WriteAllText("$out/build_gowin.tcl",$tcl.Replace('run all',"set_option -gen_text_timing_rpt 1`nset_option -gen_sdf 1`nrun all"))
} elseif ($Ff50) {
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
if ($irqOut) {
  & python -B "$PSScriptRoot/route_state6.py" $out $irqOut --irq --mhz 20 --gowin (Get-Command $Gowin).Source
  if ($LASTEXITCODE) { throw 'IRQ state6 build or 20 MHz timing check failed' }
  $out = $irqOut
  Write-Warning 'PC13 IRQ STA is for 20 MHz. Board PLL output is 20 MHz. Supply an ISR at 0x20 before asserting IRQ.'
} elseif ($packedOut) {
  # This checks both mappings and the exact reference and final placements.
  & python -B "$PSScriptRoot/compact_state6.py" $out $packedOut --stage C --timing-mhz 20 --gowin (Get-Command $Gowin).Source
  if ($LASTEXITCODE) { throw 'Compact state6 build or placement check failed' }
  $out = $packedOut
} elseif ($Ff50 -and !$CompressedEnable -and !$ReferenceRoute) {
  & python -B "$PSScriptRoot/ff50.py" $Ff50 $out check
  if ($LASTEXITCODE) { throw 'FF50 mapping or timing check failed' }
}
if ($RvcGuide) {
  & python -B "$PSScriptRoot/state6_timing.py" check $out --mhz 16 --pc-rules rvc
  if ($LASTEXITCODE) { throw 'RVC timing or constraint audit failed' }
}
if ($CompressedEnable -and $InterruptEnable) {
  Write-Warning 'RVC + IRQ is a functional test build. No audited MRET timing constraints. Do not deploy this bitstream.'
}
if ($rvcPacked) {
  $tool = (Get-Command $Gowin).Source
  & python -B "$PSScriptRoot/route_state6.py" $out $rvcPhase --mhz 16 --pc-rules rvc --gowin $tool
  if ($LASTEXITCODE) { throw 'RVC D placement or 16 MHz timing audit failed' }
  & python -B "$PSScriptRoot/cls_audit.py" "$rvcPhase/impl/pnr" "$rvcPhase/cls.csv"
  if ($LASTEXITCODE) { throw 'RVC D CLS audit failed' }
  $profile = @()
  if ($RvcRf25) { $profile = @('--rf25','abc') }
  & python -B "$PSScriptRoot/rvc_compact.py" $rvcPhase $rvcOut --gowin $tool @profile
  if ($LASTEXITCODE) { throw 'RVC E placement or 16 MHz timing audit failed' }
  $out = $rvcOut
  Write-Output "RVC E build: $out"
  Write-Warning 'RVC E timing checked at 16 MHz. Board PLL output is 20 MHz.'
}
if (!$SkipArea) {
  Invoke-BoardAsicEvaluation $out
}
