"""G. Refine joint observability by instruction class without changing the F2-E contract."""
from phase617_opt import *
from phase617_check import check

OUT=WORK/'classes'
# Use a priority partition. All words, including unsupported boot data, map
# to exactly one bucket. The actual contract stays in B's observation miter.
CLASSES=['load','store','mul','mulh','regshift','immshift','branch','jump',
         'upper','regalu','immalu','compressed_alu','other']
SPLIT="""
    wire [3:0] cls = (op==3 || k==2 || k==18) ? 0 :
        (op==35 || k==6 || k==22) ? 1 :
        mul ? (f3==0 ? 2 : 3) : regshift ? 4 : immshift ? 5 :
        (op==99 || k==14 || k==15) ? 6 : branch ? 7 :
        (op==55 || op==23 || k==11) ? 8 : op==51 ? 9 : op==19 ? 10 :
        h[1:0]!=3 ? 11 : 12;
"""

def compute():
    OUT.mkdir(exist_ok=True)
    raw=(WORK/'B/mapped.v').read_text()
    raw=raw.replace('output bad,','output [3:0] category,output bad,')
    raw=raw.replace('    assign bad=',SPLIT+'    assign category=cls;\n    assign bad=')
    (OUT/'class.v').write_text(raw)
    yosys(OUT,'read_verilog class.v; hierarchy -top check; proc; flatten; opt; check -assert; '
          'write_smt2 -stbv class.smt2','class.log')
    parent=json.loads((WORK/'B/dc.json').read_text())
    proc=subprocess.Popen(['z3','-in','-smt2'],cwd=OUT,env=env(),text=True,
                          stdin=subprocess.PIPE,stdout=subprocess.PIPE)
    def send(line):print(line,file=proc.stdin,flush=True)
    send('(set-logic QF_BV)\n'+(OUT/'class.smt2').read_text())
    send('(declare-fun s () |check_s|)(assert (|check_h| s))(assert (|check_n bad| s))')
    full=(1<<69)-1
    result=[]
    for event,seed in enumerate(parent):
        send(f'(push 1)(assert (= (|check_n eventno| s) (_ bv{event} 3)))')
        row=[]
        for k in range(len(CLASSES)):
            send(f'(push 1)(assert (= (|check_n category| s) (_ bv{k} 4)))')
            def allowed(mask):
                send(f'(push 1)(assert (= (bvand (|check_n flips| s) (_ bv{full^mask} 69)) (_ bv0 69)))(check-sat)(pop 1)')
                r=proc.stdout.readline().strip()
                assert r in ('sat','unsat'),r
                return r=='unsat'
            free=seed
            def add(candidates):
                nonlocal free
                test=free|sum(1<<i for i in candidates)
                if allowed(test):free=test
                elif len(candidates)>1:
                    mid=len(candidates)//2
                    add(candidates[:mid])
                    add(candidates[mid:])
            add([i for i in range(69) if not free>>i&1])
            assert allowed(free)
            row.append(free)
            send('(pop 1)')
        send('(pop 1)')
        print('phase',event,'old',seed.bit_count(),'free',[x.bit_count() for x in row],flush=True)
        result.append(row)
    send('(exit)')
    assert proc.wait()==0
    (OUT/'masks.json').write_text(json.dumps(result))

def classify(m):
    raw=(WORK/'B/events.v').read_text().replace('output [5:0] use_event','output [3:0] category')
    raw=raw.split('    assign use_event')[0]+SPLIT+'    assign category=cls;\nendmodule\n'
    (OUT/'category.v').write_text(raw)
    yosys(OUT,'read_verilog category.v; synth -top care -noabc; aigmap; write_json category.json','category.log')
    j=json.loads((OUT/'category.json').read_text())['modules']['care']
    b=m.b
    ports=j['ports']
    values={'0':0,'1':1}
    for p,names in [('banks',BANKS),('half',[m.pc])]:
        values.update(zip(ports[p]['bits'],[m.inputs[m.keys[q]] for q in names],strict=True))
    gates={c['connections']['Y'][0]:c for c in j['cells'].values()}
    def val(x):
        if x not in values:
            c=gates[x]
            t={'$_AND_':8,'$_NOT_':1}[c['type']]
            values[x]=b.lut(t,tuple(val(c['connections'][p][0]) for p in ('AB' if t==8 else 'A')))
        return values[x]
    code=tuple(map(val,ports['category']['bits']))
    assert b.lut((1<<len(CLASSES))-1,code)==1
    return [b.lut(1<<k,code) for k in range(len(CLASSES))]

def refine(m):
    b=m.b
    guards=events(m)
    cats=classify(m)
    mat=json.loads((OUT/'masks.json').read_text())
    care=[0]*len(m.o)
    with (OUT/'usage.csv').open('w',newline='') as fp:
        writer=csv.writer(fp)
        writer.writerow(['event','class','reachable','free','additional',*m.o])
        for e,(g,row) in enumerate(zip(guards,mat,strict=True)):
            for cls,cat,free in zip(CLASSES,cats,row,strict=True):
                region=b.lut(8,(g,cat))
                new=0
                for i in range(len(m.o)):
                    if not free>>i&1:care[i]=b.lut(14,(care[i],region))
                    elif b.lut(8,(m.care[i],region)):new+=1
                writer.writerow([e,cls,int(bool(region)),free.bit_count(),new,
                                 *['X' if free>>i&1 else '1' for i in range(len(m.o))]])
    assert all(not b.lut(2,(q,p)) for p,q in zip(m.care,care,strict=True))
    print('refined',sum(q!=p for p,q in zip(m.care,care)),flush=True)
    m.care=care
    m.dc=[b.lut(1,(q,)) for q in care]
    return m

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    if not (OUT/'masks.json').exists():compute()
    m=refine(PhaseCut())
    seed=json.loads((RUN/'D/net.json').read_text())
    net=remove(m,seed,limit=85)
    emit(m,net,'G')
    route('G')
    check('G')
