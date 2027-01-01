"""Replay the actual placed cone in the downstream SAT model, including state-only fanins."""
from phase617 import *
from rtl_d_mapped import aliases
from phase617_opt import PhaseCut

def circuit(v,inputs,outputs,name):
    ids=dict(inputs)
    terms=[]
    def walk(w):
        if w not in ids:
            n,p,t=v.logic[w]
            assert t is not None
            a=','.join(map(walk,reversed(p)))
            ids[w]=f'a{len(terms)}'
            terms.append(f"wire {ids[w]}=({1<<len(p)}'h{t:x} >> "+'{'+a+'});')
        return ids[w]
    y=','.join(map(walk,reversed(outputs)))
    return '\n'.join(terms)+'\nassign '+name+'={'+y+'};\n'

def check(key):
    out=RUN/key/'audit'
    m=PhaseCut()
    v,pc,g,u=expanded(out)
    net=json.loads((RUN/key/'net.json').read_text())
    merge=aliases(m,net)
    new=[merge.get(w,w) for w in m.o]
    def outside(v,exclude,remap):
        exterior={}
        for n,(k,p) in v.cells.items():
            if n in exclude:continue
            pp={pin:remap.get(w,w) for pin,w in p.items()}
            if k=='SP':
                pp['DO']=tuple(x if x in used else None for x in bits(pp['DO']))
            exterior[n]=(k,pp)
        return exterior
    used={q for z in (v,m.v) for _,p in z.cells.values() for pin,s in p.items()
          if pin not in ('DO','F','Q','COUT','SUM','O') for q in bits(s)}
    inside=set(m.g.values())
    a=outside(m.v,inside,merge)
    b=outside(v,inside,{})
    assert a==b,[q for q in set(a)|set(b) if a.get(q)!=b.get(q)][:10]
    assert pc==m.pc and v.q==m.v.q
    ids=dict(zip(BANKS,[f'banks[{i}]' for i in range(32)]))
    ids.update({w:f'phase[{i}]' for i,w in enumerate(v.q)})
    ids.update({RSP:'rsp',pc:'half'})
    def emit(v,outs,name):
        return (f'module {name}(input [31:0] banks,input [5:0] phase,input half,rsp,output [68:0] y);\n'
                +circuit(v,ids,outs,'y')+'endmodule\n')
    src=(WORK/'B/mapped.v').read_text()
    width=re.search(r'module check\(input \[(\d+):0\] other',src)[1]
    src+=emit(m.v,m.o,'gold')+emit(v,new,'trial')
    src+=f"""module compare(input [{width}:0] other,input [31:0] banks,input [5:0] phase,input half,rsp, output bad);
    wire [68:0] a,b;
    gold g(banks,phase,half,rsp,a);
    trial t(banks,phase,half,rsp,b);
    check c(.other(other),.flips(a^b),.banks(banks),.phase(phase),.rsp(rsp),.half(half),.bad(bad));
endmodule
"""
    (out/'compare.v').write_text(src)
    yosys(out,'read_verilog compare.v; hierarchy -top compare; proc; flatten; opt; check -assert; '
          'sat -verify -prove bad 0','phase.log')
    assert 'SUCCESS!' in (out/'phase.log').read_text()
    print(key,'post-route SAT PASS')

if __name__=='__main__':
    key=sys.argv[1]
    if '--route' in sys.argv:route(key)
    check(key)
