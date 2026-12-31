"""A/B -> C4 -> D1/D2. Only the optional measurement step requires Gowin."""
import argparse
import csv
import hashlib
import json
import shutil
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from auto_decode import dump
from auto_c_fields import extract, inputs, bind, declare_first
from auto_c_care import instrument, masks, NAMES
from rtl_c import logic, change
from rtl_c_lut import emit
from rtl_d_model import Cut, isolated, render


def load_source(root):
    raw=root/'raw/MuraxJtag.v'
    ab=root/'ab'
    obj=json.loads((ab/'boundary.json').read_text())
    if obj['source_sha256']!=hashlib.sha256(raw.read_bytes()).hexdigest():
        raise ValueError('A/B and source RTL differ')
    if 'Equivalence successfully proven!' not in (ab/'proof.log').read_text():
        raise ValueError('Unproven A/B CPU')
    with (ab/'stages.csv').open() as f:
        rows=list(csv.DictReader(f))
    if [r['name'] for r in rows]!=[r['name'] for r in obj['outputs']]:
        raise ValueError('Incomplete phase analysis')
    return raw.read_text()


def optimize(root, out, measure=False):
    if not __debug__:
        raise RuntimeError('Python assertions required')
    gold=load_source(root)
    raw=root/'raw'
    out.mkdir(parents=True)
    manifest={}
    jobs=[]

    def stage(key, rtl, changed=None):
        rtl=declare_first(rtl)
        d=out/key
        d.mkdir()
        instrument(d/'proof',rtl,raw,gold)
        shutil.copy2(d/'proof/compare.log',d/'phase.log')
        file=d/'MuraxJtag.v'
        file.write_text(rtl)
        for image in raw.glob('MuraxJtag.v*.bin'):
            shutil.copy2(image,d/image.name)
        manifest[key]=dict(sha256=hashlib.sha256(file.read_bytes()).hexdigest(),
                           field_luts=rtl.count(' c4m_'), changed=changed)
        dump(out/'manifest.json',manifest)
        print(key,'consumer proof PASS',manifest[key],flush=True)
        if measure:
            from auto_c_route import route
            jobs.append(pool.submit(route,raw,d))

    with ThreadPoolExecutor(max_workers=1) as pool:
        stage('plain',gold)
        mul=logic(gold,'mul')
        stage('mul',mul)
        m,fields=extract(root/'ab',out/'fields')
        pins=inputs(gold,m)
        net,roots=bind(out/'fields',fields)
        stage('c4',emit(gold,net,roots,change,*pins))
        c4=emit(mul,net,roots,change,*pins)
        stage('mul_c4',c4)
        care=out/'care'
        instrument(care,c4,raw)
        for mode,key in [('single','d1'),('joint','d2')]:
            # Same C4 starting point. Do not stack an isolated substitution
            # onto the new masks without checking all changed outputs.
            masks(care,fields,mode)
            model=Cut('rtl',mode,out=care,rtl=c4)
            if render(model,model.net,c4,*pins)!=c4:
                raise ValueError('LUT round trip failed')
            candidate=isolated(model,mode=='single')
            changed=model.check(model.evaluate(candidate)[2])
            if mode=='single' and len(changed)>1:
                raise ValueError('Multiple D1 changes')
            stage(key,render(model,candidate,c4,*pins),[NAMES[i] for i in changed])
        for job in jobs:
            job.result()
    if measure:
        from phase_stats import report
        report(out/'plain',[out])


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('build',type=Path,help='extract_decode.ps1 output')
    parser.add_argument('--out',type=Path)
    parser.add_argument('--measure',action='store_true',help='Run six ordinary RF25 builds')
    args=parser.parse_args()
    optimize(args.build,args.out or args.build/'c',args.measure)
