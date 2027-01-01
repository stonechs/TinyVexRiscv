"""Boolean fanout miter of all 73 external nets of the original routed decoder."""
from functools import lru_cache
from pathlib import Path
import csv
import subprocess
import sys
from state6_timing import bits,CPU,BASE,STATE,IR
from rvc_dc_route import cone
from rvc_care import env
from rvc_dc_proof import yosys
from phase_table import EVENT


def observe(base,out,full=False,width=73,*,rf_effects=False,custom_cone=None):
    out.mkdir(parents=True,exist_ok=False)
    v,pc,g,users=custom_cone or cone(base)
    keys=sorted(users)
    assert len(keys)==width and (full or width==73)
    wires=[]
    leaves={'GND':"1'b0",'VCC':"1'b1",'murax/system_instructionRspValid':'rsp',
            'murax/resetCtrl_systemReset':"1'b0",'loader_status[4]':"1'b0",pc:'half'}
    leaves.update({w:f'phase[{i}]' for i,w in enumerate(v.q)})
    leaves.update({f'system_instructionRam_io_loaderRead[{i}]':f'banks[{i}]' for i in range(32)})
    changed = {}
    if rf_effects:
        # After issue the RAMs retain their read value until the next issue.
        # A changed address permits any new value, even at x0.
        for kind, ports in v.cells.values():
            if kind != 'SDPB':
                continue
            ids = [keys.index(q) for q in bits(ports['ADB']) if q in users]
            assert len(ids) == 5
            condition = '('+' | '.join(f'flips[{i}]' for i in ids)+')'
            for q in bits(ports['DO']):
                assert q not in changed and q not in leaves
                changed[q] = condition
        assert len(changed) == 64
    @lru_cache(None)
    def pair(w):
        # Only perturb external fanout. Internal selector sharing remains intact.
        if w in leaves: return (leaves[w],)*2
        if w not in v.logic:
            leaves[w]=f'other[{len(leaves)}]'
            if w in changed:
                alt = f'other[{len(leaves)}]'
                leaves['alternate/'+w] = alt
                return leaves[w], f'({changed[w]} ? {alt} : {leaves[w]})'
            return (leaves[w],)*2
        n,p,t=v.logic[w]
        parents=[pair(x) for x in p]
        if t is None:
            # Other ALU modes belong to the independent timer counter.
            assert all(a==b for a,b in parents),n
            leaves[w]=f'other[{len(leaves)}]'
            return (leaves[w],)*2
        def gate(args):
            name=f'w{len(wires)}'
            wires.append("wire "+name+" = ("+str(1<<len(p))+"'h"+format(t,'x')+" >> {"+','.join(reversed(args))+"});")
            return name
        orig=gate([a for a,b in parents])
        if w in users: alt=f'({orig} ^ flips[{keys.index(w)}])'
        elif w in g or all(a==b for a,b in parents): alt=orig
        else: alt=gate([b for a,b in parents])
        return orig,alt

    obs={k:[] for k in ['read','write','pc','state','acc','io']}
    def compare(name,ce,signals):
        a,b=pair(ce)
        if a!=b: obs[name].append(f'({a}^{b})')
        for signal in signals:
            for bit in bits(signal):
                x,y=pair(bit)
                if x!=y:
                    obs[name].append(f'({a} && ({x}^{y}))')
    for n,(kind,p) in v.cells.items():
        if kind=='SDPB':
            compare('read',p['CEB'],[p['ADB']])
            compare('write',p['CEA'],[p['ADA'],p['DI']])
        if kind.startswith('DFF') and n.startswith('murax/'):
            if n.startswith(BASE) or n.startswith('murax/system_instructionRspValid'): role='pc'
            elif n.startswith(STATE): role='state'
            elif n.startswith(CPU): role='acc'
            else: role='io'
            compare(role,p.get('CE','VCC'),[p['D']])
        if kind=='SP':
            role='pc' if n.startswith(IR) else 'io'
            compare(role,p['CE'],[p['AD'],p['WRE']])
            if role=='io':
                a,_=pair(p['CE'])
                b,_=pair(p['WRE'])
                for x,y in map(pair,bits(p['DI'])):
                    if x!=y: obs[role].append(f'({a} && {b} && ({x}^{y}))')
    if rf_effects:
        # Use original state transition for the independent reachability proof.
        state = {p['Q']:p for k,p in v.cells.values() if k == 'DFFCE' and p['Q'] in v.q}
        next_bits = [f"({pair(state[q]['CE'])[0]} ? {pair(state[q]['D'])[0]} : phase[{i}])"
                     for i,q in enumerate(v.q)]
        wires.append('wire [5:0] phase_next = {' + ','.join(reversed(next_bits)) + '};')
        if custom_cone is None:
            obs['read'] = []
    for key,terms in obs.items():
        wires.append('wire '+key+'_diff = '+(' || '.join(terms) or "1'b0")+';')
    top=f"""module check(input [{len(leaves)}:0] other, input [{width-1}:0] flips,input [31:0] banks,
    input [5:0] phase,input rsp,half,output bad,output [2:0] eventno);
    wire [15:0] h=half?banks[31:16]:banks[15:0];
    """+'\n'.join(wires)+"""
    wire id=(phase==0 || phase==2 || phase==3) && rsp;
    wire mem=!rsp && (phase==2 || phase==3);
    wire fetch=!rsp && (mem || phase==0);
    wire ex=!rsp && (phase==4 || phase[5]);
    assign eventno=id ? 0 : (ex ? (phase[5]?2:1) : (mem ? (phase[0]?4:3) : (fetch?5:7)));
    assign bad=(h!=16'h9002 && h[6:0]!=7'h73) &&
       ((id && (read_diff || state_diff)) || (ex && (acc_diff || state_diff || io_diff)) ||
        (mem && write_diff) || (fetch && pc_diff));
    endmodule
    """
    if full:
        top=top.replace("h!=16'h9002 && h[6:0]!=7'h73","1'b1")
        assert "assign bad=(1'b1)" in top
        import json
        (out/'leaves.json').write_text(json.dumps(leaves))
        (out/'mapped.v').write_text(top)
        return
    (out/'mapped.v').write_text(top)
    yosys(out,'read_verilog mapped.v; hierarchy -top check; proc; flatten; opt; check -assert; '
          'write_smt2 -stbv mapped.smt2','mapped.log')
    with (out/'queries.smt2').open('w') as f:
        print('(set-logic QF_BV)',(out/'mapped.smt2').read_text(),file=f)
        print('(declare-fun s () |check_s|)(assert (|check_h| s))(assert (|check_n bad| s))',file=f)
        for i in range(6):
            print(f'(push 1)(assert (= (|check_n eventno| s) (_ bv{i} 3)))',file=f)
            for j in range(-1,73):
                print(f'(push 1)(assert (= (|check_n flips| s) (_ bv{0 if j<0 else 1<<j} 73)))(check-sat)(pop 1)',file=f)
            print('(pop 1)',file=f)
    results=[]
    for cmd in [['yices-smt2','--incremental'],['z3','-smt2']]:
        data=subprocess.check_output(cmd+['queries.smt2'],cwd=out,env=env(),text=True).splitlines()
        assert len(data)==6*74 and set(data)=={'sat','unsat'} and set(data[::74])=={'unsat'}
        results.append(data)
    assert results[0]==results[1]
    with (out/'mapped.csv').open('w',newline='') as f:
        writer=csv.writer(f)
        writer.writerow(['wire','pins',*EVENT])
        for j,key in enumerate(keys):
            writer.writerow([key,len(users[key]),*['1' if data[i*74+1+j]=='sat' else 'X' for i in range(6)]])
    print('mapped',len(keys),[data[i*74:(i+1)*74].count('sat') for i in range(6)])


if __name__=='__main__':
    observe(Path(sys.argv[1]),Path(sys.argv[2]))
