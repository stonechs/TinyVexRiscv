"""Derive per-net observability by perturbing one live signal at a time."""
from phase617_cross import *

PROBE=WORK/'probe'
def compute():
    folder=RUN/'H/audit'
    v,pc,g,u=expanded(folder)
    uses=load_map(v)
    locked=protected(v)
    roots=[w for w,(n,p,t) in v.logic.items()
           if n.startswith(CPU) and v.cells[n][0].startswith('LUT') and w not in locked
           and None not in uses[w] and (w not in g or w in u)]
    # Probe the control source and low-fanout consumers up to their D/CE boundary.
    names=sorted(set(roots)|{q for w in roots if len(uses[w])<=3 for q in uses[w]})
    print('roots',len(roots),'probes',len(names),flush=True)
    prove(v,expanded(folder)[0],PROBE,probes={w:i for i,w in enumerate(names)})
    proc=subprocess.Popen(['z3','-in','-smt2'],env=env(),cwd=PROBE,text=True,stdin=subprocess.PIPE,stdout=subprocess.PIPE)
    def send(x):print(x,file=proc.stdin,flush=True)
    send('(set-logic QF_BV)\n'+(PROBE/'probes.smt2').read_text())
    send('(declare-fun s () |compare_s|)(assert (|compare_h| s))(assert (|compare_n bad| s))')
    def test(condition):
        send(f'(push 1)(assert {condition})(check-sat)(pop 1)')
        r=proc.stdout.readline().strip()
        assert r in ('sat','unsat'),r
        return r=='sat'
    masks={}
    for i,w in enumerate(names):
        send(f'(push 1)(assert (= (|compare_n probe| s) (_ bv{i} 8)))')
        row=[]
        for event in range(6):
            cond=f'(= (|compare_n evt| s) (_ bv{event} 3))'
            if not test(cond):
                row.append(0)
                continue
            # Boot includes arbitrary words. In other events refine by operation.
            if event==5:
                row.append((1<<len(CLASSES))-1)
                continue
            send(f'(push 1)(assert {cond})')
            candidates={2:[2,3,4,5],4:[6,7]}.get(event,range(len(CLASSES)))
            assert not test('(not (or '+' '.join(f'(= (|compare_n category| s) (_ bv{j} 4))' for j in candidates)+'))')
            row.append(sum(1<<j for j in candidates if test(f'(= (|compare_n category| s) (_ bv{j} 4))')))
            send('(pop 1)')
        send('(pop 1)')
        masks[w]=row
        if i%10==0 or i+1==len(names):
            print(i+1,w,row,flush=True)
            (PROBE/'progress.json').write_text(json.dumps(masks))
    send('(exit)')
    assert proc.wait()==0
    (PROBE/'masks.json').write_text(json.dumps(masks))

if __name__=='__main__':
    compute()
