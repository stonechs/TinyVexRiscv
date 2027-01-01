"""PC13 V6.1.7. Semantic stage analysis, joint optimization and state recoding."""
from collections import Counter,defaultdict
from functools import lru_cache
from pathlib import Path
import csv,json,re,shutil,subprocess,sys
from state6_timing import Net,CPU,BASE,PNR,SDC,bits,STATE
from word_audit import audit
from rvc_dc_route import GOWIN
from joint8 import physical
from rtl_d_care import yosys,Diagram
from rvc_f2 import E_PROFILE
from dc8_domain import domain
from phase_mapped import observe
from rvc_care import env

REF=Path('build/ref')
RUN=Path('build/D2/runs')
WORK=Path('build/phase617')
RSP='murax/system_instructionRspValid'
BANKS=[f'system_instructionRam_io_loaderRead[{i}]' for i in range(32)]

def expanded(folder):
    v=Net((folder/PNR/'MuraxV4.vo').read_text())
    pc,=[p['Q'] for n,(k,p) in v.cells.items() if n.startswith(BASE+'_1_') and k.startswith('DFF')]
    bank=set(BANKS)|{pc}
    state=set(v.q)|{RSP}|{p['Q'] for n,(k,p) in v.cells.items() if k.startswith('DFF') and n.startswith(STATE+'_phase617')}
    @lru_cache(None)
    def mask(w):
        if w in bank:return 1
        if w in state:return 2
        if w in ('GND','VCC'):return 0
        if w not in v.logic:return 4
        n,p,t=v.logic[w]
        if t is None:return 4
        result=0
        for x in p:result|=mask(x)
        return result
    g={w:n for w,(n,p,t) in v.logic.items() if mask(w) in (1,3)}
    assert all(v.cells[n][0].startswith('LUT') for n in g.values())
    inside=set(g.values())
    u=defaultdict(list)
    for n,(kind,p) in v.cells.items():
        if n not in inside:
            for pin,bus in p.items():
                if pin not in ('O','F','Q','COUT','SUM','DO'):
                    for q in bits(bus):
                        if q in g:u[q].append(n+'/'+pin)
    return v,pc,g,dict(u)

def route(key):
    dest=RUN/key
    dest.mkdir(exist_ok=True,parents=True)
    for f in ['MuraxV4.8.44.gprj','gw_jtag.v','build_gowin.tcl']:
        shutil.copyfile(REF/f,dest/f)
    shutil.copytree(REF/'rtl',dest/'rtl',dirs_exist_ok=True)
    if key in 'AB':shutil.copyfile(REF/'F2.v',dest/'F2.v')
    with (dest/'gowin.log').open('w') as log:
        subprocess.run([GOWIN,'build_gowin.tcl'],cwd=dest,stdout=log,stderr=subprocess.STDOUT,check=True)
    audit(dest,REF/'audit')
    folder=dest/'audit'
    v,pc,g,u=expanded(folder)
    levels=physical(folder)
    assert max(map(max,levels))<=8
    print('extended',len(g),len(u),'RF',levels,flush=True)
    if key in 'AB':
        v0=expanded(REF/'audit')[0]
        assert v.cells==v0.cells and v.logic==v0.logic

def prepare(key):
    out=WORK/key
    cone=expanded(REF/'audit')
    v,pc,g,u=cone
    print('model',len(g),len(u),flush=True)
    observe(REF/'audit',out,True,len(u),rf_effects=True,custom_cone=cone)
    src=(out/'mapped.v').read_text().replace('wire ex=!rsp &&','wire ex=')
    src=domain(src,'C' if key=='B' else 'A',out,profile=E_PROFILE)
    # An expanded boundary can change a physical CE even outside its useful
    # stage. Compare every sink on its clock edge, including disabled writes.
    guard='supported && (id || reachable)' if key=='B' else 'supported'
    src=src.split('    assign bad=')[0]+f"""
    assign bad=(phase==0 && !rsp && (pc_diff || write_diff)) ||
      (({guard}) && (((id || ex) && (read_diff || state_diff || acc_diff || io_diff)) ||
                     ((fetch || ex) && (write_diff || pc_diff))));
    endmodule
"""
    src=src.replace('    assign bad=',"""    wire load = op==3 || k==2 || k==18;
    wire store_op = op==35 || k==6 || k==22;
    wire [4:0] count = phase[4:0];
    wire first_ex = phase==4;
    wire serial_ex = phase[5];
    wire redirect_mem = mem && phase[0];
    assign bad=""")
    (out/'mapped.v').write_text(src)
    yosys(out,'read_verilog mapped.v; hierarchy -top check; proc; flatten; opt; check -assert; '
          'write_smt2 -stbv mapped.smt2; sat -verify -set flips 0 -prove bad 0','prep.log')

def masks(key):
    out=WORK/key
    width=69
    proc=subprocess.Popen(['z3','-in','-smt2'],cwd=out,env=env(),text=True,
                          stdin=subprocess.PIPE,stdout=subprocess.PIPE)
    def send(line):print(line,file=proc.stdin,flush=True)
    send('(set-logic QF_BV)\n'+(out/'mapped.smt2').read_text())
    send('(declare-fun s () |check_s|)(assert (|check_h| s))(assert (|check_n bad| s))')
    dc=[]
    for event in range(6):
        send(f'(push 1)(assert (= (|check_n eventno| s) (_ bv{event} 3)))')
        free=0
        def visit(candidates):
            nonlocal free
            mask=free|sum(1<<i for i in candidates)
            reject=(1<<width)-1-mask
            send(f'(push 1)(assert (= (bvand (|check_n flips| s) (_ bv{reject} {width})) (_ bv0 {width})))(check-sat)(pop 1)')
            r=proc.stdout.readline().strip()
            assert r in ('sat','unsat'),r
            if r=='unsat':free=mask
            elif len(candidates)>1:
                mid=len(candidates)//2
                visit(candidates[:mid])
                visit(candidates[mid:])
        visit(list(range(width)))
        send('(pop 1)')
        print(key,event,'free',free.bit_count(),flush=True)
        dc.append(free)
    send('(exit)')
    assert proc.wait()==0
    (out/'dc.json').write_text(json.dumps(dc))

def summary(keys):
    rows=[]
    for key in keys:
        d=RUN/key/'audit'
        v,pc,g,u=expanded(d)
        report=(d/PNR/'MuraxV4.rpt.txt').read_text()
        timing=(d/PNR/'MuraxV4.tr').read_text()
        data=next(csv.DictReader((d/'data.csv').read_text().splitlines()))
        depth=physical(d)
        assert max(map(max,depth))<=8
        assert not any(k.startswith(('MULT','PADD','ALU54')) for k,p in v.cells.values())
        cpu=Counter(k[:3] for n,(k,p) in v.cells.items() if n.startswith(CPU))
        assert 'Timing Path Constraint[' in timing
        def num(pattern):return int(re.search(pattern,report)[1])
        data.update(name=key,expanded=len(g),boundary=len(u),depth=max(map(max,depth)),
                    ff=num(r'Register\s*\|\s*(\d+)'),cpu_alu=cpu['ALU'],alu=num(r'(\d+) ALU,'),
                    cpu_ram=cpu['SDP'],ram=num(r'BSRAM\s*\|\s*(\d+)'))
        for metric in ['cpu_','']:
            data[metric+'sum']=sum(int(data[metric+part]) for part in ['lut','alu','mux'])
        for k in ('Setup','Hold'):
            data[k]=int(re.search(r'Numbers of '+k+r' Violated Endpoints>:(\d+)',timing)[1])
        print(key,*[data[n] for n in 'expanded boundary cpu_lut lut cpu_cls cls cpu_ff ff cpu_sum sum depth rf_slack fmax Setup Hold'.split()])
        rows.append(data)
    with (WORK/'metrics.csv').open('w',newline='') as fp:
        writer=csv.DictWriter(fp,fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Python assertions required')
    if sys.argv[1]=='report':
        summary(sys.argv[2:] or list('ABCDEF'))
    else:
        for stage in sys.argv[1:]:
            assert stage in ('A','B')
            prepare(stage)
            masks(stage)
            route(stage)
