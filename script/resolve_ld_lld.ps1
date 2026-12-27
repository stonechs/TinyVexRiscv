param([Parameter(Mandatory)][string]$ProjectRoot)
$ErrorActionPreference = 'Stop'
$candidate = Join-Path $ProjectRoot 'tools/ld.lld.exe'
if (!(Test-Path -LiteralPath $candidate -PathType Leaf)) {
    $common = (& git -C $ProjectRoot rev-parse --git-common-dir).Trim()
    if ($LASTEXITCODE -ne 0) { throw 'Cannot locate shared project tools' }
    if (![IO.Path]::IsPathRooted($common)) { $common = Join-Path $ProjectRoot $common }
    $common = (Resolve-Path -LiteralPath $common).Path
    $candidate = Join-Path (Split-Path $common -Parent) 'tools/ld.lld.exe'
    if (!(Test-Path -LiteralPath $candidate -PathType Leaf)) {
        # The main worktree may live outside the directory containing .git.
        $main = (& git -C $ProjectRoot config --path --get core.worktree)
        if ($LASTEXITCODE -eq 0 -and $main) {
            if (![IO.Path]::IsPathRooted($main)) { $main = Join-Path $common $main }
            $candidate = Join-Path $main 'tools/ld.lld.exe'
        }
    }
}
if (!(Test-Path -LiteralPath $candidate -PathType Leaf)) { throw "Shared linker not found: $candidate" }
(Resolve-Path -LiteralPath $candidate).Path
