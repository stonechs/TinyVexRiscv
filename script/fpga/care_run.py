"""Run the RF25 consumer experiment. The placement and SDC files are copied verbatim."""
from threading import Lock
from concurrent.futures import ThreadPoolExecutor
import argparse
import csv
import hashlib
from pathlib import Path
import shutil
import subprocess
from care_max import classify
from care_truth import masks
from care_joint import miter, WIDTH, yosys
from care_cover import Cover, map_semantic
from rvc_dc_route import build, SDC, RF25, GOWIN

GOLD='2c2cc48a5a15dfa7bfc4c95a14b959c3f2165e43b462e06d019fc7349e07fa82'


def validate(gold,test,out,data):
    # RF addresses can differ if their read data was proven immaterial.
    src=miter(gold,test)
    choice=''.join(f"classid=={i}?{WIDTH}'h{v:x}:" for i,v in enumerate(data))
    src=src.replace('wire need_a=care[0],need_b=care[5];',
                    'wire [5:0] classid;'+classify()+f"wire [{WIDTH-1}:0] released={choice}{WIDTH}'d0;"
                    'wire need_a=care[0] && !released[0],need_b=care[5] && !released[5];')
    (out/'integrate.v').write_text(src)
    yosys(out,'read_verilog integrate.v; hierarchy -top check; proc; flatten; opt; clean; '
          'check -assert; sat -verify -prove bad 0 -show banks,pc,phase,errors','integrate.log')
    assert 'no model found: SUCCESS' in (out/'integrate.log').read_text()


def run(base,table,root,names,stage='C',jobs=1,route=False,gw=GOWIN):
    gold=(base/'MuraxJtag.v').read_text()
    assert hashlib.sha256(gold.replace('\n','\r\n').encode()).hexdigest()==GOLD
    assert (base/SDC).read_text().count(RF25)==1
    assert 'INS_LOC "murax/system_cpu/' not in (base/SDC.with_suffix('.cst')).read_text()
    cov=Cover(table/'truth.csv',stage)
    verified=masks(table) if stage=='C' else [0]*59
    pending=[]
    for name in names:
        out=root/name
        out.mkdir(parents=True,exist_ok=False)
        shutil.copytree(base/'rtl',out/'rtl')
        for x in ['build_gowin.tcl','MuraxV4.8.44.gprj','gw_jtag.v',*[z.name for z in base.glob('MuraxJtag.v*.bin')]]:
            shutil.copy2(base/x,out/x)
        test=cov.render(gold,name)
        (out/'MuraxJtag.v').write_text(test)
        pending.append((out,test,cov.ports.copy()))

    mapper=Lock()
    def job(entry):
        out,test,ports=entry
        d=e='-'
        try:
            # Avoid colliding ABC scratch names on Windows.
            with mapper:
                d=map_semantic(test,out,ports)
            validate(gold,test,out,verified)
            e='pass'
            if route:
                build(out,gw)
            status='pass'
        except (ValueError,AssertionError,subprocess.CalledProcessError) as err:
            status=str(err)[:95]
        summary=[out.name,d,e,status]
        print(summary,flush=True)
        with (out/'steps.csv').open('w',newline='') as f:
            csv.writer(f).writerow(summary)
        return status=='pass'
    with ThreadPoolExecutor(jobs) as pool:
        return all(list(pool.map(job,pending)))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for arg in ('base','table','root'):
        p.add_argument(arg,type=Path)
    p.add_argument('names',nargs='+')
    p.add_argument('--stage',choices=['B','C'],default='C')
    p.add_argument('--route',action='store_true')
    p.add_argument('--jobs',type=int,default=1)
    p.add_argument('--gw',default=GOWIN)
    if not run(**vars(p.parse_args())):
        raise SystemExit(1)
