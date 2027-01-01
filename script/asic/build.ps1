# Compatibility entry for board builds in existing scripts and historical reports.
# New callers use script/fpga/build.ps1 or script/asic/evaluate.ps1 -Design ...
$ErrorActionPreference = 'Stop'
& "$PSScriptRoot/../fpga/build.ps1" @args
