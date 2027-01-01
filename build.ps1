param(
    [switch]$GenerateOnly,
    [switch]$V26Shift,
    [switch]$V29,
    [switch]$V291,
    [switch]$V292,
    [switch]$V293,
    [switch]$V301,
    [switch]$V302,
    [switch]$V31,
    [switch]$V42,
    [switch]$V421,
    [switch]$V422,
    [switch]$V423,
    [switch]$V43,
    [switch]$V431,
    [switch]$V44,
    [switch]$V441,
    [switch]$V442,
    [switch]$V443,
    [switch]$V444,
    [string]$OutputDirectory='',
    [switch]$DisableDataAddressDecode,
    [ValidateSet('RAM','GPIO','TIMER')][string]$FixedDataTarget='RAM',
    [switch]$CheckArithmeticOverflow,
    [switch]$DisableExplicitMuxLut,
    [switch]$OssCad,
    [switch]$V4862,
    [switch]$V4861,
    [switch]$V4860,
    [switch]$V4859,
    [switch]$V4858,
    [switch]$V4857,
    [switch]$V4856,
    [switch]$V4855,
    [switch]$V4854,
    [switch]$V4853,
    [switch]$V4852,
    [switch]$V4851,
    [switch]$V4850,
    [switch]$CheckBounds,
    [switch]$SkipLoaderAlignmentCheck,
    [switch]$V4849,
    [switch]$V4848,
    [switch]$V4847,
    [switch]$V4846,
    [switch]$V4845,
    [switch]$V4844,
    [switch]$V4843,
    [switch]$V4842,
    [switch]$V4841,
    [switch]$V4840,
    [switch]$V4839,
    [switch]$V4838,
    [switch]$V4837,
    [switch]$V4836,
    [switch]$V4835,
    [switch]$V4834,
    [switch]$V4833,
    [switch]$V4832,
    [switch]$V4831,
    [switch]$V4830,
    [switch]$V4829,
    [switch]$V4828,
    [switch]$V4827,
    [switch]$V4826,
    [switch]$V4825,
    [switch]$V4824,
    [switch]$V4823,
    [switch]$V4822,
    [switch]$V4821,
    [switch]$V4820,
    [switch]$V4819,
    [switch]$V4818,
    [switch]$V4817,
    [switch]$V4816,
    [switch]$V4815,
    [switch]$V4814Compact,
    [switch]$V4814,
    [switch]$V4813,
    [switch]$V4812,
    [switch]$V4811,
    [switch]$V4810,
    [switch]$V489,
    [switch]$V488,
    [switch]$V487,
    [switch]$V486,
    [switch]$V485,
    [switch]$V484,
    [switch]$V483,
    [switch]$V482,
    [switch]$V481,
    [switch]$V48,
    [switch]$V47,
    [switch]$V462,
    [Alias('V461')][switch]$V46,
    [switch]$V453,
    [switch]$V452,
    [switch]$V451,
    [switch]$V45,
    [switch]$V445
)

$ErrorActionPreference = 'Stop'
if ($args.Count) { throw 'Unknown build argument' }
$versions = @($PSBoundParameters.Keys | Where-Object { ($_ -like 'V*') -and $PSBoundParameters[$_] })
if ($versions.Count -gt 1) { throw 'Select one build version' }
if ($OssCad -and $versions.Count -and !$V4862) { throw '-OssCad requires Area V4.8.62' }
if ($DisableExplicitMuxLut -and $versions.Count -and !$V4858 -and !$V4859 -and !$V4860 -and !$V4861 -and !$V4862) {
    throw '-DisableExplicitMuxLut is supported by the Area builds -V4858, -V4859, -V4860, -V4861 and -V4862 only.'
}
if ($V4818) {
    & "$PSScriptRoot/script/release_v4818/build.ps1" -GenerateOnly:$GenerateOnly
    return
}
if ($V4817) {
    & "$PSScriptRoot/script/release_v4817/build.ps1" -GenerateOnly:$GenerateOnly
    return
}
if (!$versions.Count -or $V4862) {
    & "$PSScriptRoot/script/release_v4862/build.ps1" -OssCad:$OssCad -GenerateOnly:$GenerateOnly -CheckBounds:$CheckBounds -SkipLoaderAlignmentCheck:$SkipLoaderAlignmentCheck -DisableDataAddressDecode:$DisableDataAddressDecode -FixedDataTarget $FixedDataTarget -CheckArithmeticOverflow:$CheckArithmeticOverflow -DisableExplicitMuxLut:$DisableExplicitMuxLut -OutputDirectory $OutputDirectory
    return
}
if ($V4861) {
    & "$PSScriptRoot/script/release_v4861/build.ps1" -GenerateOnly:$GenerateOnly -CheckBounds:$CheckBounds -SkipLoaderAlignmentCheck:$SkipLoaderAlignmentCheck -DisableDataAddressDecode:$DisableDataAddressDecode -FixedDataTarget $FixedDataTarget -CheckArithmeticOverflow:$CheckArithmeticOverflow -DisableExplicitMuxLut:$DisableExplicitMuxLut -OutputDirectory $OutputDirectory
    return
}
if ($V4860) {
    & "$PSScriptRoot/script/release_v4860/build.ps1" -GenerateOnly:$GenerateOnly -CheckBounds:$CheckBounds -SkipLoaderAlignmentCheck:$SkipLoaderAlignmentCheck -DisableDataAddressDecode:$DisableDataAddressDecode -FixedDataTarget $FixedDataTarget -CheckArithmeticOverflow:$CheckArithmeticOverflow -DisableExplicitMuxLut:$DisableExplicitMuxLut -OutputDirectory $OutputDirectory
    return
}
if ($V4859) {
    & "$PSScriptRoot/script/release_v4859/build.ps1" -GenerateOnly:$GenerateOnly -CheckBounds:$CheckBounds -SkipLoaderAlignmentCheck:$SkipLoaderAlignmentCheck -DisableDataAddressDecode:$DisableDataAddressDecode -FixedDataTarget $FixedDataTarget -CheckArithmeticOverflow:$CheckArithmeticOverflow -DisableExplicitMuxLut:$DisableExplicitMuxLut -OutputDirectory $OutputDirectory
    return
}
if ($V4858) {
    & "$PSScriptRoot/script/release_v4858/build.ps1" -GenerateOnly:$GenerateOnly -CheckBounds:$CheckBounds -SkipLoaderAlignmentCheck:$SkipLoaderAlignmentCheck -DisableDataAddressDecode:$DisableDataAddressDecode -FixedDataTarget $FixedDataTarget -CheckArithmeticOverflow:$CheckArithmeticOverflow -DisableExplicitMuxLut:$DisableExplicitMuxLut -OutputDirectory $OutputDirectory
    return
}
if ($V4857) {
    & "$PSScriptRoot/script/release_v4857/build.ps1" -GenerateOnly:$GenerateOnly -CheckBounds:$CheckBounds -SkipLoaderAlignmentCheck:$SkipLoaderAlignmentCheck -DisableDataAddressDecode:$DisableDataAddressDecode -FixedDataTarget $FixedDataTarget -CheckArithmeticOverflow:$CheckArithmeticOverflow -OutputDirectory $OutputDirectory
    return
}
if ($V4856) {
    & "$PSScriptRoot/script/release_v4856/build.ps1" -GenerateOnly:$GenerateOnly -CheckBounds:$CheckBounds -SkipLoaderAlignmentCheck:$SkipLoaderAlignmentCheck -DisableDataAddressDecode:$DisableDataAddressDecode -FixedDataTarget $FixedDataTarget -CheckArithmeticOverflow:$CheckArithmeticOverflow -OutputDirectory $OutputDirectory
    return
}
if ($V4855) {
    & "$PSScriptRoot/script/release_v4855/build.ps1" -GenerateOnly:$GenerateOnly -CheckBounds:$CheckBounds -SkipLoaderAlignmentCheck:$SkipLoaderAlignmentCheck -DisableDataAddressDecode:$DisableDataAddressDecode -FixedDataTarget $FixedDataTarget -CheckArithmeticOverflow:$CheckArithmeticOverflow -OutputDirectory $OutputDirectory
    return
}
if ($V4854) {
    & "$PSScriptRoot/script/release_v4854/build.ps1" -GenerateOnly:$GenerateOnly -CheckBounds:$CheckBounds -SkipLoaderAlignmentCheck:$SkipLoaderAlignmentCheck -DisableDataAddressDecode:$DisableDataAddressDecode -FixedDataTarget $FixedDataTarget -CheckArithmeticOverflow:$CheckArithmeticOverflow -OutputDirectory $OutputDirectory
    return
}
if ($V4853) {
    & "$PSScriptRoot/script/release_v4853/build.ps1" -GenerateOnly:$GenerateOnly -CheckBounds:$CheckBounds -SkipLoaderAlignmentCheck:$SkipLoaderAlignmentCheck -DisableDataAddressDecode:$DisableDataAddressDecode -FixedDataTarget $FixedDataTarget -CheckArithmeticOverflow:$CheckArithmeticOverflow -OutputDirectory $OutputDirectory
    return
}
if ($V4852) {
    & "$PSScriptRoot/script/release_v4852/build.ps1" -GenerateOnly:$GenerateOnly -CheckBounds:$CheckBounds -SkipLoaderAlignmentCheck:$SkipLoaderAlignmentCheck -DisableDataAddressDecode:$DisableDataAddressDecode -FixedDataTarget $FixedDataTarget -CheckArithmeticOverflow:$CheckArithmeticOverflow -OutputDirectory $OutputDirectory
    return
}
if ($V4851) {
    & "$PSScriptRoot/script/release_v4851/build.ps1" -GenerateOnly:$GenerateOnly -CheckBounds:$CheckBounds -SkipLoaderAlignmentCheck:$SkipLoaderAlignmentCheck -DisableDataAddressDecode:$DisableDataAddressDecode -FixedDataTarget $FixedDataTarget -CheckArithmeticOverflow:$CheckArithmeticOverflow -OutputDirectory $OutputDirectory
    return
}
if ($V4850) {
    & "$PSScriptRoot/script/release_v4850/build.ps1" -GenerateOnly:$GenerateOnly -CheckBounds:$CheckBounds -SkipLoaderAlignmentCheck:$SkipLoaderAlignmentCheck -DisableDataAddressDecode:$DisableDataAddressDecode -FixedDataTarget $FixedDataTarget -CheckArithmeticOverflow:$CheckArithmeticOverflow -OutputDirectory $OutputDirectory
    return
}
if ($V4849) {
    & "$PSScriptRoot/script/release_v4849/build.ps1" -GenerateOnly:$GenerateOnly -CheckBounds:$CheckBounds -SkipLoaderAlignmentCheck:$SkipLoaderAlignmentCheck
    return
}
if ($V4848) {
    & "$PSScriptRoot/script/release_v4848/build.ps1" -GenerateOnly:$GenerateOnly
    return
}
if ($V4847) {
    & "$PSScriptRoot/script/release_v4847/build.ps1" -GenerateOnly:$GenerateOnly
    return
}
if ($V4846) {
    & "$PSScriptRoot/script/release_v4846/build.ps1" -GenerateOnly:$GenerateOnly
    return
}
if ($V4845) {
    & "$PSScriptRoot/script/release_v4845/build.ps1" -GenerateOnly:$GenerateOnly
    return
}
if ($V4844) {
    & "$PSScriptRoot/script/release_v4844/build.ps1" -GenerateOnly:$GenerateOnly
    return
}
if (!$versions.Count -or $V4843) {
    & "$PSScriptRoot/script/release_v4843/build.ps1" -GenerateOnly:$GenerateOnly
    return
}
if ($V4842) {
    & "$PSScriptRoot/script/release_v4842/build.ps1" -GenerateOnly:$GenerateOnly
    return
}
if ($V4841) {
    & "$PSScriptRoot/script/release_v4841/build.ps1" -GenerateOnly:$GenerateOnly
    return
}
if ($V4840) {
    & "$PSScriptRoot/script/release_v4840/build.ps1" -GenerateOnly:$GenerateOnly
    return
}
if ($V4839) {
    & "$PSScriptRoot/script/release_v4839/build.ps1" -GenerateOnly:$GenerateOnly
    return
}
if ($V4838) {
    & "$PSScriptRoot/script/release_v4838/build.ps1" -GenerateOnly:$GenerateOnly
    return
}
if ($V4837) {
    & "$PSScriptRoot/script/release_v4837/build.ps1" -GenerateOnly:$GenerateOnly
    return
}
if ($V4836) {
    & "$PSScriptRoot/script/release_v4836/build.ps1" -GenerateOnly:$GenerateOnly
    return
}
if ($V4835) {
    & "$PSScriptRoot/script/release_v4835/build.ps1" -GenerateOnly:$GenerateOnly
    return
}
if ($V4834) {
    & "$PSScriptRoot/script/release_v4834/build.ps1" -GenerateOnly:$GenerateOnly
    return
}
if ($V4833) {
    & "$PSScriptRoot/script/release_v4833/build.ps1" -GenerateOnly:$GenerateOnly
    return
}
if ($V4832) {
    & "$PSScriptRoot/script/release_v4832/build.ps1" -GenerateOnly:$GenerateOnly
    return
}
if ($V4831) {
    & "$PSScriptRoot/script/release_v4831/build.ps1" -GenerateOnly:$GenerateOnly
    return
}
if ($V4830) {
    & "$PSScriptRoot/script/release_v4830/build.ps1" -GenerateOnly:$GenerateOnly
    return
}
if ($V4829) {
    & "$PSScriptRoot/script/release_v4829/build.ps1" -GenerateOnly:$GenerateOnly
    return
}
if ($V4828) {
    & "$PSScriptRoot/script/release_v4828/build.ps1" -GenerateOnly:$GenerateOnly
    return
}
if ($V4827) {
    & "$PSScriptRoot/script/release_v4827/build.ps1" -GenerateOnly:$GenerateOnly
    return
}
if ($V4826) {
    & "$PSScriptRoot/script/release_v4826/build.ps1" -GenerateOnly:$GenerateOnly
    return
}
if ($V4825) {
    & "$PSScriptRoot/script/release_v4825/build.ps1" -GenerateOnly:$GenerateOnly
    return
}
if ($V4824) {
    & "$PSScriptRoot/script/release_v4824/build.ps1" -GenerateOnly:$GenerateOnly
    return
}
if ($V4823) {
    & "$PSScriptRoot/script/release_v4823/build.ps1" -GenerateOnly:$GenerateOnly
    return
}
if ($V4822) {
    & "$PSScriptRoot/script/release_v4822/build.ps1" -GenerateOnly:$GenerateOnly
    return
}
if ($V4821) {
    & "$PSScriptRoot/script/release_v4821/build.ps1" -GenerateOnly:$GenerateOnly
    return
}
if ($V4820) {
    & "$PSScriptRoot/script/release_v4820/build.ps1" -GenerateOnly:$GenerateOnly
    return
}
if ($V4819) {
    & "$PSScriptRoot/script/release_v4819/build.ps1" -GenerateOnly:$GenerateOnly
    return
}
if ($V4815) {
    & "$PSScriptRoot/script/release_v4815/build.ps1" -GenerateOnly:$GenerateOnly
    return
}
if ($V4814Compact) {
    & "$PSScriptRoot/script/release_v4814/build.ps1" -Compact -GenerateOnly:$GenerateOnly
    return
}
if ($V4814) {
    & "$PSScriptRoot/script/release_v4814/build.ps1" -GenerateOnly:$GenerateOnly
    return
}
if ($V4813) {
    & "$PSScriptRoot/script/release_v4813/build.ps1" -GenerateOnly:$GenerateOnly
    return
}
if ($V4812) {
    & "$PSScriptRoot/script/release_v4812/build.ps1" -GenerateOnly:$GenerateOnly
    return
}
if ($V4811) {
    & "$PSScriptRoot/script/release_v4811/build.ps1" -GenerateOnly:$GenerateOnly
    return
}
if ($V4810) {
    & "$PSScriptRoot/script/release_v4810/build.ps1" -GenerateOnly:$GenerateOnly
    return
}
if ($V489) {
    & "$PSScriptRoot/script/release_v489/build.ps1" -GenerateOnly:$GenerateOnly
    return
}
if ($V488) {
    & "$PSScriptRoot/script/release_v488/build.ps1" -GenerateOnly:$GenerateOnly
    return
}
if ($V487) {
    & "$PSScriptRoot/script/release_v487/build.ps1" -GenerateOnly:$GenerateOnly
    return
}
if ($V486) {
    & "$PSScriptRoot/script/release_v486/build.ps1" -GenerateOnly:$GenerateOnly
    return
}
if ($V485) {
    & "$PSScriptRoot/script/release_v485/build.ps1" -GenerateOnly:$GenerateOnly
    return
}
if ($V484) {
    & "$PSScriptRoot/script/release_v484/build.ps1" -GenerateOnly:$GenerateOnly
    return
}
if ($V483) {
    & "$PSScriptRoot/script/release_v483/build.ps1" -GenerateOnly:$GenerateOnly
    return
}
if ($V482) {
    & "$PSScriptRoot/script/release_v482/build.ps1" -GenerateOnly:$GenerateOnly
    return
}
if ($V481) {
    & "$PSScriptRoot/script/release_v481/build.ps1" -GenerateOnly:$GenerateOnly
    return
}
if ($V48) {
    & "$PSScriptRoot/script/release_v48/build.ps1" -GenerateOnly:$GenerateOnly
    return
}
if ($V47) {
    & "$PSScriptRoot/script/release_v47/build.ps1" -GenerateOnly:$GenerateOnly
    return
}
$entry = if ($V462) { 'script/release_v462/build.ps1' } elseif ($V46) { 'script/release_v46/build.ps1' } elseif ($V453) { 'script/release_v453/build.ps1' } elseif ($V452) { 'script/release_v452/build.ps1' } elseif ($V451) { 'script/release_v451/build.ps1' } elseif ($V45) { 'script/release_v45/build.ps1' } elseif ($V26Shift) { 'script/shift_v26/build.ps1' } elseif ($V29) { 'script/release_v29/build.ps1' } elseif ($V291) { 'script/release_v291/build.ps1' } elseif ($V292) { 'script/release_v292/build.ps1' } elseif ($V293) { 'script/release_v293/build.ps1' } elseif ($V301) { 'script/release_v301/build.ps1' } elseif ($V302) { 'script/release_v302/build.ps1' } elseif ($V31) { 'script/release_v31/build.ps1' } elseif ($V42) { 'script/release_v42/build.ps1' } elseif ($V421) { 'script/release_v421/build.ps1' } elseif ($V422) { 'script/release_v422/build.ps1' } elseif ($V423) { 'script/release_v423/build.ps1' } elseif ($V43) { 'script/release_v43/build.ps1' } elseif ($V431) { 'script/release_v431/build.ps1' } elseif ($V44) { 'script/release_v44/build.ps1' } elseif ($V445) { 'script/release_v445/build.ps1' } elseif ($V444) { 'script/release_v444/build.ps1' } elseif ($V443) { 'script/release_v443/build.ps1' } elseif ($V442) { 'script/release_v442/build.ps1' } else { 'script/release_v441/build.ps1' }
& (Join-Path $PSScriptRoot $entry) -GenerateOnly:$GenerateOnly
if ($LASTEXITCODE) { throw 'Murax build failed' }
return
