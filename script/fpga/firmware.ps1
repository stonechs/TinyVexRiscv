[CmdletBinding(DefaultParameterSetName='Default')]
param(
  [Parameter(ParameterSetName='Control')][switch]$Rv32i,
  [Parameter(ParameterSetName='Fast')][switch]$CoreMarkO3,
  [switch]$CompressedEnable,
  [switch]$RvcLegacyE,
  [switch]$RvcLegacyD6,
  [switch]$ReferenceRoute,
  [string]$RiscvBin = 'C:/Users/maco/AppData/Roaming/xPacks/riscv-none-elf-gcc/xpack-riscv-none-elf-gcc-15.2.0-1/bin',
  [string]$LlvmBin = 'C:/Users/maco/AppData/Local/Programs/LLVM/bin',
  [ValidateRange(6,32)][int]$PcWidth = 13
)
$ErrorActionPreference = 'Stop'
if ($RvcLegacyD6 -and $RvcLegacyE) { throw 'Select only one legacy RVC profile' }
$root = (Resolve-Path "$PSScriptRoot/../..").Path
$number = (Get-Content "$root/VERSION" -Raw).Trim().Replace('.','')
$widthSuffix = if ($PcWidth -eq 13) { '' } else { "_pc$PcWidth" }
if (($RvcLegacyE -or $RvcLegacyD6) -and !$CompressedEnable) { throw 'Legacy RVC requires -CompressedEnable' }
if ($CompressedEnable) {
  if ($Rv32i -or $PcWidth -ne 13) { throw 'RVC runs require PC13 and Zmmul' }
  $widthSuffix = if ($RvcLegacyE -or $ReferenceRoute) { '_rvc_e' } elseif ($RvcLegacyD6) { '_rvc_d6' } else { '_rvc_f2' }
} elseif ($ReferenceRoute) { $widthSuffix = '_ref' }
$design = "$root/build/asic_v${number}${widthSuffix}_soc"
$arch = if ($CompressedEnable) { 'rv32ic_zmmul' } elseif ($Rv32i) { 'rv32i' } else { 'rv32i_zmmul' }
$suffix = if ($Rv32i) { '_rv32i' } elseif ($CoreMarkO3) { '_o3' } else { '' }
$out = "$design/firmware$suffix"
$optimization = if ($CoreMarkO3) { '-O3' } else { '-Os' }
$tools = "$root/build/asic_tools"
New-Item -ItemType Directory -Force $out,$tools | Out-Null
$gcc = "$RiscvBin/riscv-none-elf-gcc.exe"
$objcopy = "$RiscvBin/riscv-none-elf-objcopy.exe"
$lib = (& $gcc "-march=$arch" '-mabi=ilp32' '-print-libgcc-file-name').Trim()
if ($LASTEXITCODE -or !(Test-Path $lib)) { throw "$arch libgcc missing" }
Copy-Item "$LlvmBin/lld-link.exe" "$tools/ld.lld.exe" -Force
$port = "$root/tests/benchmarks/sources/coremark"
& python -B "$port/prepare_main_compact.py" "$port/upstream/core_main.c" "$out/core_main.c"
if ($LASTEXITCODE) { throw 'CoreMark preparation failed' }
$flags = @('--target=riscv32-unknown-elf',$optimization,'-flto','-std=gnu99',"-march=$arch",'-mabi=ilp32','-mrelax','-msmall-data-limit=0',
  '-ffreestanding','-fno-builtin','-fno-common','-Wno-macro-redefined','-ffunction-sections','-fdata-sections','-nostdlib',
  "-fuse-ld=$tools/ld.lld.exe",'-DHAS_FLOAT=0','-DHAS_C99=0','-DHAS_TIME_H=0','-DUSE_CLOCK=0','-DMEM_METHOD=MEM_STATIC',
  '-DMAIN_HAS_NOARGC=1','-DPERFORMANCE_RUN=1','-DITERATIONS=1','-DCPU_HZ=20000000u','-DBENCH_SINGLE_TIMER=1',
  '-DBENCH_TIMER_COUNT=1','-DBENCH_RAM_RESULT=1','-I',$port,'-I',"$port/upstream",'-Wl,--relax,--gc-sections,--relax-gp',"-Wl,-T,$root/script/release_v46/benchmark_gp.ld")
& "$LlvmBin/clang.exe" @flags "$root/script/release_v442/coremark_start_gp.S" "$out/core_main.c" "$port/upstream/core_list_join.c" "$port/upstream/core_matrix.c" "$port/upstream/core_state.c" "$port/upstream/core_util.c" "$port/core_portme.c" $lib '-o' "$out/coremark.elf"
if ($LASTEXITCODE) { throw 'CoreMark link failed' }
& $objcopy '-O' 'binary' "$out/coremark.elf" "$out/coremark.bin"
if ($LASTEXITCODE) { throw 'CoreMark objcopy failed' }
$dh = "$root/tests/benchmarks/sources/dhrystone"
$flags = @('-std=gnu89','-O3','-fno-inline','-fno-builtin','-fno-tree-loop-distribute-patterns','-ffreestanding',"-march=$arch",'-mabi=ilp32',
 '-msmall-data-limit=0','-mrelax','-nostdlib','-nostartfiles','-DTIME','-DDHRY_ITERS=100','-DDHRY_WORD_STRINGS',
 '-DBENCH_SINGLE_TIMER=1','-DBENCH_TIMER_COUNT=1','-DBENCH_RAM_RESULT=1',"-Wl,--relax,--relax-gp,-Map,$out/dhrystone.map",
 '-T',"$root/script/release_v46/benchmark_gp.ld")
foreach ($unit in 'dhry_1','dhry_2','runtime_fixed') {
  $extra = if ($unit -ne 'runtime_fixed') { @('-Dstrcpy=__builtin_strcpy','-Dstrcmp=__builtin_strcmp') } else { @() }
  & $gcc @flags @extra '-c' "$dh/$unit.c" '-o' "$out/$unit.o"
  if ($LASTEXITCODE) { throw "Dhrystone compilation failed $unit" }
}
& $gcc @flags "$dh/start_gp.S" "$out/dhry_1.o" "$out/dhry_2.o" "$out/runtime_fixed.o" '-lgcc' '-o' "$out/dhrystone_100.elf"
if ($LASTEXITCODE) { throw 'Dhrystone link failed' }
& $objcopy '-O' 'binary' "$out/dhrystone_100.elf" "$out/dhrystone_100.bin"
if ($LASTEXITCODE) { throw 'Dhrystone objcopy failed' }
Get-Item "$out/coremark.bin","$out/dhrystone_100.bin" | Select-Object Name,Length
