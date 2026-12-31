"""Build each unmodified riscv-tests source separately for 8K IMEM + 4K DMEM."""
from pathlib import Path
import os
import shutil
import subprocess


here = Path(__file__).resolve().parent
isa = Path('third_party/riscv-tests/isa')
out = Path('build/isa')
gcc = shutil.which('riscv-none-elf-gcc') or str(next(Path(os.environ['APPDATA']).glob(
    'xPacks/riscv-none-elf-gcc/*/bin/riscv-none-elf-gcc.exe')))
prefix = gcc.removesuffix('.exe').removesuffix('gcc')


def compile_case(src, name, compressed=False):
    elf, binary = (out / (name + ext) for ext in ['.elf', '.bin'])
    arch = ('rv32ic_zmmul' if compressed else 'rv32i_zmmul') + ('_zifencei' if src.stem == 'fence_i' else '')
    subprocess.run([gcc, '-march=' + arch, '-mabi=ilp32', '-mno-relax', '-nostdlib',
                    '-Wl,--no-relax', '-T', 'script/release_v46/benchmark_gp.ld',
                    '-I', here, '-I', isa / 'macros/scalar', src, '-o', elf], check=True)
    subprocess.run([prefix + 'objcopy', '-O', 'binary', elf, binary], check=True)
    with elf.with_suffix('.lst').open('w') as f:
        subprocess.run([prefix + 'objdump', '-d', elf], stdout=f, check=True)
    raw = binary.read_bytes()
    if not 0x2020 <= len(raw) <= 12288 or any(raw[0x2000:0x2020]):
        raise ValueError(name)


if __name__ == '__main__':
    out.mkdir(parents=True, exist_ok=True)
    names = []
    for group in ('rv32ui', 'rv32um'):
        files = sorted((isa / group).glob('*.S'))
        if group == 'rv32um':
            files = [p for p in files if p.stem in ('mul', 'mulh', 'mulhsu', 'mulhu')]
        for src in files:
            name = group + '-' + src.stem
            compile_case(src, name)
            names.append(name)
    (out / 'directed.txt').write_text('\n'.join(names) + '\n')
    probes = ['rv32ui-fence_i', 'rv32ui-ma_data']
    (out / 'probes.txt').write_text('rv32ui-ma_data\nrv32ui-fence_i\n')
    (out / 'baseline.txt').write_text('\n'.join(n for n in names if n not in probes) + '\n')
    print('Built', len(names), 'images')
