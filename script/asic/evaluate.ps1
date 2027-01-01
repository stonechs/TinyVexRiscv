# Evaluate a previously generated board design without invoking Gowin.
param(
  [Parameter(Mandatory)][string]$Design,
  [string]$Out,
  [string]$BddStaReport,
  [switch]$NoSta,
  [switch]$EPost,
  [switch]$Release,
  [ValidateSet('auto', 'rtl', 'c2-ge', 'c2-dc', 'c2-bdd-sta')][string]$Source = 'auto',
  [switch]$RvcLegacyD6
)
$ErrorActionPreference = 'Stop'
if ($RvcLegacyD6 -and $Source -ne 'auto') {
  throw 'Select RvcLegacyD6 or an explicit source, not both.'
}
if ($RvcLegacyD6 -and ($EPost -or $Release)) {
  throw 'E_post requires RTL or a C2 build.'
}
$common = @('--source', $Source)
if ($BddStaReport) { $common += @('--bdd-sta-report', $BddStaReport) }
if ($Out) { $common += @('--out', $Out) }
$ngOptions = @()
if ($NoSta) { $ngOptions += '--no-sta' }
& python -B "$PSScriptRoot/nangate45.py" $Design @common @ngOptions
if ($LASTEXITCODE) { throw "Nangate45 evaluation failed: $Design" }
if ($RvcLegacyD6) { return }

$saedOptions = @()
if ($Release) { $saedOptions += '--release' }
elseif ($EPost) { $saedOptions += '--also-epost' }
else { $saedOptions += '--skip-if-missing' }
& python -B "$PSScriptRoot/nangate45.py" $Design --tech saed32 @common @saedOptions
if ($LASTEXITCODE) { throw "SAED32 evaluation failed: $Design" }
