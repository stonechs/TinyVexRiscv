"""Replay the GE measurements using the frozen C2 and DC8 experiment inputs."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys

from ge_map import ROOT, DEFAULT, mapped
from ge_sat import sweep
from nangate45 import INPUTS
from ge_map import digest

TECHS=('saed32','nangate45','sky130')
STAGES=('A','B','C0','C','D0','D','E0','Efull','Er','E')
EXTRA=('D0','E0','Efull','Er')
SAT='mfs2 -W 4 -D 80 -M 900 -a -e -v; '


def fixtures(dc8,raw):
    for name in INPUTS:
        src=raw/name if name.startswith('MuraxJtag') else dc8/'unified/D2'/name
        yield src,ROOT/'A'/name
    for name in ('D6.v','gw_jtag.v'):
        yield dc8/'D2/runs/dcShort'/name,ROOT/'B'/name
    for name in ('unified/D2/impl/pnr/MuraxV4.vo','unified/D2/decode.csv',
                 'opt/care/joint.json','opt/runs/d6.json','D2/runs/c20.json',
                 'D2/runs/dcShort.json','dc8fast/E/joint.json','dc8fast/E/proof.v',
                 'isa/rtl/rvc/images.hex','prim_fast.v'):
        yield dc8/name,ROOT/name
    bench=Path('asic_v614_rvc_d6_soc/bench')
    for fw in ('o3_coremark','o3_dhrystone_100'):
        for src in sorted((dc8/bench/fw).iterdir()):
            if src.suffix in ('.hex','.bin'):
                yield src,ROOT/src.relative_to(dc8)


def prepare(dc8,raw):
    for src,dst in fixtures(dc8,raw):
        if dst.exists():
            if digest(dst)!=digest(src):
                raise ValueError(f'Conflicting input {dst}')
        else:
            dst.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(src,dst)
    assert digest(ROOT/'A/MuraxJtag.v')=='1476c9ecb6a48a64bde8ba5cbd8a5e4897cf7d2db5cfb67eee31163583dd0577'
    assert digest(ROOT/'B/D6.v')=='2ad31bb897c2ad825671c16e6fcd9eb69df21ab468c47dbbb6b2a9ab45ec9121'


def call(script,*args):
    subprocess.run([sys.executable,'-B',script,*args],check=True,
                   env=dict(os.environ,PYTHONPATH=os.pathsep.join(['script/asic','script/fpga'])))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dc8',type=Path,default=Path('../asic614-dc8/build'))
    parser.add_argument('--raw',type=Path,default=Path('../asic614-joint8/build/raw'))
    parser.add_argument('--prepare-only',action='store_true')
    parser.add_argument('--staged',action='store_true',help='Already unpacked the frozen inputs in build/')
    args=parser.parse_args()
    if not args.staged:
        prepare(args.dc8,args.raw)
    if args.prepare_only:
        return
    for key in STAGES:
        if key[0] in 'CD':
            call('script/asic/ge_decode.py',key)
        if key[0]=='E':
            call('script/asic/ge_cost.py',key)
        for t in TECHS[:1] if key in EXTRA else TECHS:
            call('script/asic/nangate45.py',ROOT/key,'--source','rtl' if key=='A' else 'd6','--tech',t)
    for t in TECHS:
        for key in ('B','E'):
            mapped(key,t,DEFAULT,key+'fa',True)
        _,seq=sweep('E',t)
        for key,dest in [('E','F'),('A','Aopt'),('B','Bopt')]:
            mapped(key,t,seq,dest,True,True)
        if t=='saed32':
            assert SAT in seq
            mapped('A',t,DEFAULT,'Afa',True,True)
            mapped('E',t,seq.replace(SAT,''),'Enosat',True,True)
            mapped('E',t,seq,'Enofa')
            mapped('E0',t,seq,'E0opt',True)
            mapped('Efull',t,seq,'Efullopt',True,True)
    call('tests/asic/ge_sim.py','C','D','E')
    call('tests/asic/ge_test.py')


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Enable assertions')
    main()
