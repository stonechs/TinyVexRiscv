param([Parameter(Mandatory)][string]$ProjectRoot)
$ErrorActionPreference = 'Stop'
$common = (& git -C $ProjectRoot rev-parse --git-common-dir).Trim()
if ($LASTEXITCODE -ne 0) { throw 'Cannot locate project repository' }
if (![IO.Path]::IsPathRooted($common)) { $common = Join-Path $ProjectRoot $common }
$base = Split-Path (Resolve-Path -LiteralPath $common).Path -Parent
$experiments = Join-Path $base 'experiments'
if (!(Test-Path -LiteralPath $experiments -PathType Container)) {
    $previousLayout = Join-Path (Split-Path $base -Parent) 'experiments'
    if (Test-Path -LiteralPath $previousLayout -PathType Container) { $experiments = $previousLayout }
}
$experiments
