"""Observe the original mask controls AND downstream selectors on each capture edge."""
import csv
import itertools
from pathlib import Path
import shutil
import subprocess
import sys
from mux_space import read_gold,IDS,LABEL,NATIVE,signal,SCALAR,locations,edit
from care_ports import line
from care_max import NAMES
from phase_proof import model,yosys
from rvc_care import env

GROUPS=IDS+[0]+list(NATIVE)
SOURCES=[('execute_FazySrc_', 'useA left rs pc im fill pick upperFill pcAdd sub invert'),
         ('execute_FazyAlu_', 'lo hi'),
         ('execute_FazyShift_', 'reverse right high drain more'),
         ('memory_FazyDBus_', 'lb slt fill ext pick selectUpper'),
         ('execute_', 'DOUBLE TARGET_PENDING')]
BACK=[p+n for p,l in SOURCES for n in l.split()]
# Five-bit fanouts are perturbed as a whole bus by arbitrary fresh data.
LANES=['FazyRegFile_first','FazyRegFile_second','lastStageRegFileWrite_payload_address',
       'execute_FazySrc_lowImm','execute_FazyShift_firstAmount','execute_FazyShift_nextCount']
LABELS=[(LABEL|NATIVE)[i] for i in GROUPS]+BACK+LANES
N=len(LABELS)
EVENT=['ID','EX','iteration','MEM','redirect','bootstrap']


def instrument(gold):
    patch={i:f'(({locations(gold,i)[0][1]}) ^ flips[{j}])' for j,i in enumerate(GROUPS)}
    text=edit(gold,patch)
    for j,sig in enumerate(BACK+LANES,len(GROUPS)):
        orig=line(text,sig)
        src=f'({orig} ^ flips[{j}])' if sig in BACK else f'(flips[{j}] ? free5 : {orig})'
        text=text.replace(f'  assign {sig} = {orig};',f'  assign {sig} = {src};')
    src=model(gold,text,True)
    src=src.replace('module trial(',f'module trial(input [{N-1}:0] flips,input [4:0] free5,')
    src=src.replace('trial m1(', 'trial m1(.flips(flips),.free5(free5),')
    src=src.replace('module check(',f'module check(input [{N-1}:0] flips,input [4:0] free5, output [2:0] eventno,output [5:0] classid,')
    src=src.replace('wire [5:0] classid;',"""assign eventno=id ? 0 : (phase==4 ? 1 :
       (phase[5] && serial0 ? 2 : (mem ? (phase[0]?4:3) : (fetch ? 5:7))));""")
    # For a single selector inversion, select its unperturbed value from
    # the reference. Distinguish required 0, required 1 and data-dependent.
    controls=[signal(i) if i<=0 or i in SCALAR else signal(i)+'[0]' for i in GROUPS]+BACK
    width=len(controls)
    src=src.replace('module reference(',f'module reference(output [{width-1}:0] values0,')
    src=src.replace('    endmodule','    assign values0={'+','.join(reversed(controls))+'}; endmodule',1)
    src=src.replace('module check(','module check(output polarity,')
    src=src.replace('reference m0(',f'wire [{width-1}:0] controls; assign polarity=|(controls & flips[{width-1}:0]); reference m0(.values0(controls),')
    return src


def generate(base,out,backend):
    out.mkdir(exist_ok=False,parents=True)
    for img in base.glob('MuraxJtag.v*.bin'):
        shutil.copy2(img,out)
    (out/'model.v').write_text(instrument(read_gold(base)))
    yosys(out,'read_verilog model.v; hierarchy -top check; proc; flatten; opt; clean; '
          'check -assert; write_smt2 -stbv phase.smt2','export.log')
    cmd=['z3','-in'] if backend=='z3' else ['yices-smt2','--incremental']
    p=subprocess.Popen(cmd,env=env(),stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
    def send(s):
        p.stdin.write(s+'\n')
    def check(value,polarity=None):
        send(f'(push 1)(assert (= (|check_n flips| s) (_ bv{value} {N})))')
        if polarity is not None:
            send('(assert (= (|check_n polarity| s) '+('true' if polarity else 'false')+'))')
        send('(check-sat)')
        p.stdin.flush()
        result=p.stdout.readline().strip()
        if result not in ('sat','unsat'):
            raise RuntimeError(result)
        send('(pop 1)')
        return result=='sat'
    send('(set-logic QF_BV)')
    send((out/'phase.smt2').read_text())
    send('(declare-fun s () |check_s|)(assert (|check_h| s))(assert (|check_n bad| s))')
    observed=[set() for _ in LABELS]
    with (out/'usage.csv').open('w',newline='') as f:
        w=csv.writer(f)
        w.writerow(['event','class',*LABELS])
        for ev,event in enumerate(EVENT):
            send(f'(push 1)(assert (= (|check_n eventno| s) (_ bv{ev} 3)))')
            assert not check(0)
            live=[i for i in range(N) if check(1<<i)]
            print(event,len(live),flush=True)
            for j,name in enumerate(NAMES):
                if name in ('brk','n73'): continue
                send(f'(push 1)(assert (= (|check_n classid| s) (_ bv{j} 6)))')
                row=['X']*N
                for i in live:
                    if i>=N-len(LANES):
                        row[i]='D' if check(1<<i) else 'X'
                    else:
                        row[i]=''.join(str(b) for b in (0,1) if check(1<<i,b)) or 'X'
                    if row[i]!='X':
                        observed[i].add((event,name))
                send('(pop 1)')
                w.writerow([event,name,*row])
            send('(pop 1)')
            f.flush()
    send('(exit)')
    p.stdin.close()
    assert p.wait()==0
    with (out/'summary.csv').open('w',newline='') as f:
        w=csv.writer(f)
        w.writerow(['control',*EVENT])
        for label,s in zip(LABELS,observed):
            w.writerow([label,*[sum(e==ev for e,_ in s) for ev in EVENT]])
    with (out/'pairs.csv').open('w',newline='') as f:
        w=csv.writer(f)
        w.writerow(['a','b','common_events','common_rows'])
        for i,j in itertools.combinations(range(N),2):
            x,y=observed[i],observed[j]
            w.writerow([LABELS[i],LABELS[j],len({e for e,_ in x}&{e for e,_ in y}),len(x&y)])


if __name__=='__main__':
    generate(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3] if len(sys.argv)>3 else 'z3')
