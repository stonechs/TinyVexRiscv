"""Find a jointly safe don't-care mask at the existing shared fields, not at new ports."""
import csv
from pathlib import Path
import shutil
import subprocess
import sys

from care_joint import miter,WIDTH,yosys
from care_max import classify,NAMES
from rvc_care import env
from mux_space import FIELD,read_gold


def observer(gold):
    src=miter(gold,gold)
    # Cut the shared expansion only in the proof harness. No independent
    # RF/imm replacements: every consumer sees the same perturbed value.
    pre,body=src.split('module trial(',1)
    key='  assign '+FIELD+' = '
    rhs=next(l for l in body.splitlines() if l.startswith(key))
    expr=rhs[len(key):-1]
    body=body.replace(rhs,key+'(('+expr+' & ~{enable[24:0],7\'d0}) | {(noise[24:0] & enable[24:0]),7\'d0});')
    old='assign execute_FazySrc_split = '
    assert body.count(old)==1
    body=body.replace(old,old+'enable[25] ? noise[25] : ')
    body=body.replace('.enable(care)',".enable({"+str(WIDTH-26)+"'d0,relax})")
    return (pre+'module trial('+body).replace('output bad);','input [25:0] relax,output [5:0] classid,output bad);'+classify())


def search(out,backend):
    cmd=['z3','-in'] if backend=='z3' else ['yices-smt2','--incremental']
    p=subprocess.Popen(cmd,env=env(),stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
    def send(s):
        p.stdin.write(s+'\n')
    send('(set-logic QF_BV)')
    send((out/'shared.smt2').read_text())
    send('(declare-fun s () |check_s|)\n(assert (|check_h| s))\n(assert (|check_n bad| s))')
    def safe(mask):
        send(f'(push 1)\n(assert (= (|check_n relax| s) (_ bv{mask} 26)))\n(check-sat)')
        p.stdin.flush()
        r=p.stdout.readline().strip()
        if r not in ('sat','unsat'):
            raise RuntimeError(r)
        send('(pop 1)')
        return r=='unsat'
    data=[]
    for i,n in enumerate(NAMES):
        send(f'(push 1)\n(assert (= (|check_n classid| s) (_ bv{i} 6)))')
        mask=0
        for b in range(26):
            if safe(mask|1<<b):
                mask|=1<<b
        assert safe(mask)
        data.append(mask)
        send('(pop 1)')
    send('(exit)')
    p.stdin.close()
    assert p.wait()==0
    return data


def certify(base,out,backend):
    out.mkdir(exist_ok=False,parents=True)
    for f in base.glob('MuraxJtag.v*.bin'):
        shutil.copy2(f,out)
    src=observer(read_gold(base))
    (out/'shared.v').write_text(src)
    prep='hierarchy -top check; proc; flatten; opt; clean; check -assert; '
    yosys(out,'read_verilog shared.v; '+prep+'write_smt2 -stbv shared.smt2','extract.log')
    data=search(out,backend)
    expr=''.join(f"classid=={i} ? 26'd{mask} : " for i,mask in enumerate(data))+"26'd0"
    src=src.replace('input [25:0] relax,','').replace('wire need_a=',f'wire [25:0] relax={expr};\nwire need_a=')
    (out/'verify.v').write_text(src)
    yosys(out,'read_verilog verify.v; '+prep+'sat -verify -prove bad 0 -show banks,pc,phase,errors,noise','verify.log')
    assert 'no model found: SUCCESS' in (out/'verify.log').read_text()
    with (out/'free.csv').open('w',newline='') as f:
        w=csv.writer(f)
        w.writerow(['class','free_inst','free_split'])
        for name,mask in zip(NAMES,data):
            w.writerow([name,hex((mask<<7)&0xffffffff),mask>>25])
    print(backend,len(data),'joint masks checked')


if __name__=='__main__':
    certify(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3] if len(sys.argv)>3 else 'z3')
