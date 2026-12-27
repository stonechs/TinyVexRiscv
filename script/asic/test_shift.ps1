param(
  [string]$RiscvBin = 'C:/Users/maco/AppData/Roaming/xPacks/riscv-none-elf-gcc/xpack-riscv-none-elf-gcc-15.2.0-1/bin'
)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path "$PSScriptRoot/../..").Path
$out = "$root/build/asic_shift_test"
New-Item -ItemType Directory -Force $out | Out-Null
$source = [IO.File]::ReadAllText("$root/tests/v28_pipeline_shift/exhaustive.S").Replace('li t0, 0xf0030000','li t0, 0x2000')
[IO.File]::WriteAllText("$out/exhaustive.S",$source)
& "$RiscvBin/riscv-none-elf-gcc.exe" '-march=rv32i' '-mabi=ilp32' '-mno-relax' '-nostdlib' '-Wl,--no-relax' '-T' "$root/script/release_v46/benchmark_gp.ld" "$out/exhaustive.S" '-o' "$out/exhaustive.elf"
if ($LASTEXITCODE) { throw 'Assembly failed' }
& "$RiscvBin/riscv-none-elf-objcopy.exe" '-O' 'binary' "$out/exhaustive.elf" "$out/exhaustive.bin"
if ($LASTEXITCODE) { throw 'Objcopy failed' }
& python -B "$root/script/harvard/prepare_split4k.py" "$out/exhaustive.bin" "$out/lanes"
if ($LASTEXITCODE) { throw 'Image preparation failed' }
Copy-Item "$root/build/asic_soc/MuraxJtag.v*.bin" "$out/lanes" -Force
Push-Location "$out/lanes"
try {
  & "$root/build/asic_soc/bench/obj/Vbenchmark_ram_tb.exe" '+DIRECTED'
  if ($LASTEXITCODE) { throw 'Shift test failed' }
} finally { Pop-Location }
