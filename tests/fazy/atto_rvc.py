"""Build and run RV32C cases using the local AsicNano riscv-tests checkout."""
from pathlib import Path
import argparse
import sys
import subprocess
import shutil
import struct
import re
import os

args = argparse.ArgumentParser(description=__doc__)
args.add_argument('design', type=Path)
args.add_argument('--asic', type=Path, default=Path('../asic_worktree'))
args.add_argument('--native', action='store_true')
opts = args.parse_args()
rtl = opts.design.resolve()/'MuraxJtag.v'
b300 = 'module RvcCut(' in rtl.read_text()
sys.path.insert(0, str(opts.asic/'tests/asic/isa'))
import build_tests as tools

isa = opts.asic/'third_party/riscv-tests/isa'
tools.isa = isa
out = Path('build/isa')
out.mkdir(parents=True, exist_ok=True)
names = []
if opts.native:
    for group in ['rv32ui','rv32um']:
        for src in sorted((isa/group).glob('*.S')):
            if src.stem in ('ma_data','fence_i'):
                continue
            if group == 'rv32um' and src.stem not in ('mul','mulh','mulhsu','mulhu'):
                continue
            name = group+'-'+src.stem
            tools.compile_case(src,name)
            names.append(name)
    assert len(names) == 45
else:
    # Same relocation as AsicNano: fit the 4 KiB crossing test in 8 KiB IRAM.
    text = (isa/'rv64uc/rvc.S').read_text()
    for old,new in [('\nRVTEST_RV64U\n','\nRVTEST_RV32U\n'),
                    ('data: \\','.pushsection .data; data: \\'),
                    ('.align 12; \\\n        .skip 4094;', '.popsection; .org 4094;')]:
        assert text.count(old)==1
        text=text.replace(old,new)
    source=out/'rv32uc-rvc.S'
    source.write_text(text)
    tools.compile_case(source,source.stem,compressed=True)
    assert re.search(r'^\s*ffe:\s+00158593',source.with_suffix('.lst').read_text(),re.M)
    tools.compile_case(opts.asic/'tests/asic/isa/rvc_mixed.S','rvc-mixed',compressed=True)
    names=['rv32uc-rvc','rvc-mixed']
    if b300:
        tools.compile_case(Path(__file__).with_name('rvc_dc.S'), 'rvc_dc', compressed=True)
        names.append('rvc_dc')

work=out/('native' if opts.native else 'compressed')
work.mkdir(exist_ok=True)
lib=Path(os.environ['GOWIN_IDE'])/'simlib/gw1n/prim_sim.v'
shutil.copy2(str(rtl)+'_toplevel_system_cpu_RegFilePlugin_regFile.bin',work)
with (work/'images.hex').open('w') as f:
    for name in names:
        words=struct.unpack('<3072I',(out/(name+'.bin')).read_bytes().ljust(12288,b'\0'))
        f.writelines(f'{w:08x}\n' for w in words)
tb=Path(__file__).with_name('atto_rvc_tb.v').resolve()
subprocess.run(['iverilog','-g2012','-DSYNTHESIS','-s','isa_tb',f'-Pisa_tb.COUNT={len(names)}','-o','tb.vvp',rtl,lib,tb],cwd=work,check=True)
result=subprocess.run(['vvp','tb.vvp'],cwd=work,capture_output=True,text=True,check=True)
print(result.stdout)
cases=re.findall(r'^CASE (\d+) (\w+) (\w+) (\d+)',result.stdout,re.M)
assert len(cases)==len(names)
for expected,(index,status,num,ticks) in enumerate(cases):
    if int(index)!=expected or status!='80000000' or not 0<int(ticks)<50000:
        raise RuntimeError((names[expected],status,num,ticks))
print('PASS',len(names),'images')

if not opts.native:
    for case in ('iram', 'wrap'):
        tb = Path(__file__).with_name(f'atto_rvc_{case}_tb.v').resolve()
        subprocess.run(['iverilog', '-g2012', '-DSYNTHESIS', *(['-DEBREAK_DC'] if b300 else []), '-s', f'rvc_{case}_tb',
                        '-o', f'{case}.vvp', rtl, lib, tb], cwd=work, check=True)
        subprocess.run(['vvp', f'{case}.vvp'], cwd=work, check=True)
