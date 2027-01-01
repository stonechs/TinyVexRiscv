"""Functional RTL/PNR regressions. Optional Verilator benchmarks use a local fast model."""
import argparse
import hashlib
from pathlib import Path
import os, subprocess, shutil, json, re
r=Path.cwd().resolve()
args = argparse.ArgumentParser(description=__doc__)
args.add_argument('--fast', type=Path, help='Vendor simulation library with indexed LUT simulation')
args.add_argument('--mapped', action='store_true', help='Test mapped F_*/G_* and reference VO only')
args.add_argument('--out', type=Path, default=Path('build/unified_sim'))
args.add_argument('--bench-all', action='store_true', help='Benchmark each specified VO with --fast')
args.add_argument('--stages', nargs='+', default='A split exact C D E F G reuse D6'.split())
opt = args.parse_args()
t = opt.out.resolve()
t.mkdir(parents=True, exist_ok=True)
if hashlib.sha256((r/'build/isa/rtl/rvc/images.hex').read_bytes()).hexdigest() != (
        '4dfc258fbf9a34678b4a6b2368d851e2250a43a32c4ba7c2a7577ced43cf80cd'):
    raise ValueError('Unexpected mixed RVC image')
suite=Path(os.environ['LOCALAPPDATA'])/'oss-cad-suite'
env=dict(os.environ,PATH=os.pathsep.join([str(suite/'bin'),str(suite/'lib'),'C:/Program Files/Git/usr/bin',os.environ['PATH']]),VERILATOR_ROOT=(suite/'share/verilator').as_posix())
vendor=Path('C:/Gowin/Gowin_V1.9.11.03_Education_x64/IDE/simlib/gw1n/prim_sim.v')
fast = opt.fast.resolve() if opt.fast else None
if fast and hashlib.sha256(fast.read_bytes()).hexdigest() != (
        'f8d2bac6f9292d8c7cd8110e82b509c6597689fe4178a65152ea42c0dcf4c358'):
    raise ValueError('Unexpected fast primitive library')
bench=r/'tests/asic/rtl_d_routed_bench_tb.v'
result={}


def run(tag,cmd,cwd=r,timeout=900):
    with (t/(tag+'.log')).open('w') as f:
        subprocess.run([str(x) for x in cmd],cwd=cwd,env=env,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=timeout)
    return (t/(tag+'.log')).read_text(errors='replace')


def path(n):
    if opt.mapped:
        if n == 'D6':
            d = r/'build/reference'
        elif n in ('F', 'G'):
            d = r/'build/unified'/n
            return d, d/'impl/pnr/MuraxV4.vo', d/'gw_jtag.v'
        else:
            stem, key = n.split('_')
            d = r/'build'/stem/'runs'/key
        return d, d/'audit/impl/pnr/MuraxV4.vo', d/'gw_jtag.v'
    d=r/'build/asic_v614_rvc_d6_soc' if n=='D6' else r/'build/unified'/n
    vo=(d/'audit' if n=='D6' else d)/'impl/pnr/MuraxV4.vo'
    return d,vo,d/'gw_jtag.v'


def test(n,routed):
    d,vo,gw=path(n)
    for tb in (('routed_iram_tb','routed_rvc_tb') if routed else ('rvc_iram_tb','rvc_wrap_tb')):
        exe=t/(n+'_'+tb+'.vvp')
        files=[vo,gw] if routed else [d/'MuraxJtag.v']
        run(n+'_'+tb+'_compile',['iverilog','-g2012','-DSYNTHESIS','-DRVC_TEST','-s',tb,'-o',exe,*files,vendor,r/'tests/asic'/(tb+'.v')])
        out=run(n+'_'+tb,['vvp',exe],d if not routed else r)
        line=next((s for s in out.splitlines() if s.startswith('PASS ')),None)
        if not line: raise RuntimeError(n+' '+tb+' '+out[-600:])
        result.setdefault(n,{})[tb]=line
        print(n,line,flush=True)


def benchrun(n):
    d,vo,gw=path(n)
    obj=t/(n+'_obj')
    split = ['--output-split', '0'] if opt.mapped else []
    run(n+'_verilate',[suite/'bin/verilator_bin.exe',*split,'-DSYNTHESIS','--cc','--timing','--main','--exe','--Mdir',obj,'--top-module','routed_bench_tb','-Wno-fatal',vo,gw,fast,bench])
    run(n+'_make',['make','-C',obj,'-f','Vrouted_bench_tb.mk','-j1','VERILATOR_ROOT='+env['VERILATOR_ROOT'],'SHELL=sh.exe','USER_CPPFLAGS=-std=gnu++17'])
    for fw in ('o3_coremark','o3_dhrystone_100'):
        w=t/(n+'_'+fw)
        shutil.copytree(r/'build/asic_v614_rvc_d6_soc/bench'/fw,w,dirs_exist_ok=True)
        out=run(n+'_'+fw,[obj/'Vrouted_bench_tb.exe'],w)
        m=re.search(r'PASS benchmark cycles=(\d+) elapsed=(\d+)',out)
        if not m: raise RuntimeError(n+' '+fw+' '+out[-600:])
        result.setdefault(n,{})[fw]={'cycles':int(m[1]),'elapsed':int(m[2])}
        print(n,fw,m[0],flush=True)


def save():
    (t/'results.json').write_text(json.dumps(result,indent=2)+'\n')


for stage in opt.stages:
    if stage != 'D6' and not opt.mapped:
        test(stage, False)
    test(stage, True)
    if fast and (opt.bench_all or stage in ('A', 'G', 'reuse', 'D6')):
        benchrun(stage)
        for name, expected in [('o3_coremark', 700598), ('o3_dhrystone_100', 73826)]:
            if result[stage][name]['cycles'] != expected:
                raise ValueError(f'{stage} {name} cycles changed')
    save()
