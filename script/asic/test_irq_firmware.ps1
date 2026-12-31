param(
  [string]$Design,
  [string]$RiscvBin = 'C:/Users/maco/AppData/Roaming/xPacks/riscv-none-elf-gcc/xpack-riscv-none-elf-gcc-15.2.0-1/bin'
)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path "$PSScriptRoot/../..").Path
$number = (Get-Content "$root/VERSION" -Raw).Trim().Replace('.','')
if (!$Design) { $Design = "$root/build/asic_v${number}_irq_soc" }
$design = (Resolve-Path -LiteralPath $Design).Path
if (!(Select-String -Path "$design/MuraxJtag.v" -Quiet -Pattern 'areaInterruptSample')) {
  throw 'Build the PC13 IRQ design with -InterruptEnable first.'
}
$out = "$root/build/asic_v${number}_irq_selftest"
New-Item -ItemType Directory -Force -Path $out | Out-Null
& "$RiscvBin/riscv-none-elf-gcc.exe" -march=rv32i_zmmul -mabi=ilp32 -mno-relax -nostdlib '-Wl,--no-relax' -T "$root/script/release_v46/benchmark_gp.ld" "$root/src/firmware/asic/irq_selftest.S" -o "$out/irq_selftest.elf"
if ($LASTEXITCODE) { throw 'IRQ assembly failed' }
& "$RiscvBin/riscv-none-elf-objcopy.exe" -O binary "$out/irq_selftest.elf" "$out/irq_selftest.bin"
if ($LASTEXITCODE) { throw 'IRQ objcopy failed' }
# The loader writes the instruction RAM and then the data RAM at 0x2000.
$raw = [IO.File]::ReadAllBytes("$out/irq_selftest.bin")
if ($raw.Length -lt 0x2020 -or $raw.Length -gt 12288 -or ($raw[0x2000..0x201f] -ne 0)) {
  throw 'Expected an image with an empty 32-byte result block at 0x2000'
}
$image = [byte[]]::new(12288)
$raw.CopyTo($image, 0)
$words = for ($i=0; $i -lt $image.Length; $i+=4) { [BitConverter]::ToUInt32($image,$i).ToString('x8') }
[IO.File]::WriteAllLines("$out/irq_image.hex", [string[]]$words)
Copy-Item "$design/MuraxJtag.v*.bin" $out -Force
$suite = if ($env:OSS_CAD_SUITE) { $env:OSS_CAD_SUITE } else { "$env:LOCALAPPDATA/oss-cad-suite" }
$ide = if ($env:GOWIN_IDE) { $env:GOWIN_IDE } else { 'C:/Gowin/Gowin_V1.9.11.03_Education_x64/IDE' }
$oldPath = $env:PATH
Push-Location -LiteralPath $out
try {
  $env:PATH = "$suite/bin;$suite/lib;$oldPath"
  & "$suite/bin/iverilog.exe" -g2012 -DSYNTHESIS -s irq_board_tb -o irq_board_tb.vvp "$design/MuraxJtag.v" "$ide/simlib/gw1n/prim_sim.v" "$root/tests/asic/irq_board_tb.v"
  if ($LASTEXITCODE) { throw 'IRQ testbench compilation failed' }
  & "$suite/bin/vvp.exe" irq_board_tb.vvp +negative
  if ($LASTEXITCODE) { throw 'IRQ negative control failed' }
  & "$suite/bin/vvp.exe" irq_board_tb.vvp
  if ($LASTEXITCODE) { throw 'IRQ loopback failed' }
  Write-Output "$out/irq_selftest.bin"
} finally {
  $env:PATH = $oldPath
  Pop-Location
}
