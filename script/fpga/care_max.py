"""Incrementally maximize independent consumer freedoms, with a joint miter."""
import argparse
import csv
from pathlib import Path
import shutil
import subprocess
import time
from care_joint import PORTS, WIDTH, span, miter, yosys
from rvc_care import env

# The compressed classes partition both legal and reserved encodings.
# Native uses all 32 major opcodes, including unsupported values.
SHORT = {
    'spn': 'k==0 && h!=0','lw':'k==2','sw':'k==6','addi':'k==8','jal':'k==9',
    'li':'k==10','sp':'k==11 && h[11:7]==2','lui':'k==11 && h[11:7]!=2',
    'srl':'k==12 && h[11:10]==0','sra':'k==12 && h[11:10]==1',
    'andi':'k==12 && h[11:10]==2',
    **{n:f'k==12 && h[11:10]==3 && h[6:5]=={i}' for i,n in enumerate(('sub','xor','or','and'))},
    'j':'k==13','beq':'k==14','bne':'k==15','sll':'k==16','lwsp':'k==18',
    'swsp':'k==22','brk':"h==16'h9002",'jr':'k==20 && h[6:2]==0 && !h[12]',
    'jalr':'k==20 && h[6:2]==0 && h[12] && h[11:7]!=0',
    'mv':'k==20 && h[6:2]!=0 && !h[12]', 'add':'k==20 && h[6:2]!=0 && h[12]'}
NAMES = ['invalid'] + list(SHORT) + [f'n{i*4+3:02x}' for i in range(32)]


def classify():
    return """
    wire [15:0] h = pc[1]?banks[31:16]:banks[15:0];
    wire [4:0] k = {h[1:0],h[15:13]};
    assign classid = h[1:0]==3 ? 6'd"""+str(len(SHORT)+1)+" + {1'b0,h[6:2]} : "+''.join(
        f"({term}) ? 6'd{i+1} : " for i,term in enumerate(SHORT.values()))+"6'd0;\n"


def search(base,out,backend='z3',first=0,end=len(NAMES)):
    out.mkdir(exist_ok=True,parents=True)
    rtl=(base/'MuraxJtag.v').read_text()
    for img in base.glob('MuraxJtag.v*.bin'):
        shutil.copy2(img,out)
    src=miter(rtl,rtl,None,True,True).replace('output bad);','output bad,output [5:0] classid);'+classify())
    (out/'search.v').write_text(src)
    yosys(out,'read_verilog search.v; hierarchy -top check; proc; flatten; opt; clean; check -assert; write_smt2 -stbv search.smt2','smt.log')
    cmds={'z3':['z3','-in'],'yices':['yices-smt2','--incremental']}
    p=subprocess.Popen(cmds[backend],env=env(),stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
    def send(s):
        p.stdin.write(s+'\n')
    def solve():
        send('(check-sat)')
        p.stdin.flush()
        reply=p.stdout.readline().strip()
        if reply not in ('sat','unsat'):
            raise ValueError(reply)
        return reply
    send('(set-logic QF_BV)')
    send((out/'search.smt2').read_text())
    send('(declare-fun s () |check_s|)')
    send('(assert (|check_h| s))')
    send('(assert (|check_n bad| s))')
    tests=0
    def test(mask):
        nonlocal tests
        tests+=1
        send(f'(push 1)\n(assert (= (|check_n relax| s) (_ bv{mask} {WIDTH})))')
        ok=solve()=='unsat'
        send('(pop 1)')
        return ok
    # The global baseline proof uses Yosys SAT.
    with (out/'relax.csv').open('w',newline='') as f:
        w=csv.writer(f)
        w.writerow(['id','class','relax','retained_bits','queries'])
        for i in range(first,end):
            start=time.monotonic()
            send(f'(push 1)\n(assert (= (|check_n classid| s) (_ bv{i} 6)))')
            assert not test((1<<WIDTH)-1)
            kept=0
            offset=0
            count=tests
            for name,width,_ in span():
                field=((1<<width)-1)<<offset
                if test(kept|field):
                    kept|=field
                elif width>1 and name not in ('ra','rb'):
                    for b in range(offset,offset+width):
                        if test(kept|1<<b):
                            kept|=1<<b
                offset+=width
            assert test(kept)
            w.writerow([i,NAMES[i],hex(kept),WIDTH-kept.bit_count(),tests-count])
            f.flush()
            print(i,NAMES[i],WIDTH-kept.bit_count(),tests-count,round(time.monotonic()-start,2),flush=True)
            send('(pop 1)')
    send('(exit)')
    p.stdin.close()
    if p.wait()!=0:
        raise RuntimeError('SMT error')


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('base',type=Path)
    ap.add_argument('out',type=Path)
    ap.add_argument('--backend',choices=['z3','yices'],default='z3')
    ap.add_argument('--first',type=int,default=0)
    ap.add_argument('--end',type=int,default=len(NAMES))
    a=ap.parse_args()
    search(a.base,a.out,a.backend,a.first,a.end)
