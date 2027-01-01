"""GE-aware multi-level decomposition of free and shared decoder functions."""
from functools import lru_cache
import json
import re

from ge_decode import HEAD, RUNS, setup, emit, prove
from ge_map import library
from rtl_d_windows import windows


def weights():
    text=library('saed32').read_text()
    def area(cell):
        part=text.split('cell ('+cell+'_RVT) {',1)[1]
        return float(re.search(r'\barea\s*:\s*([.\d]+)',part)[1])
    unit=area('NAND2X0')
    return [area(c)/unit for c in ('INVX0','AND2X1','OR2X1','MUX21X1','XOR2X1')]


def fit_engine():
    inv,and2,or2,mux,xor=weights()

    @lru_cache(None)
    def solve(ids,on,off):
        # on/off are mandatory minterms. Leave the remaining rows free,
        # including rows excluded by the current correlations of the pins.
        if not on:
            return 0,"1'b0"
        if not off:
            return 0,"1'b1"
        n=len(ids)
        best=(1e6,'')
        for i,k in enumerate(ids):
            var=f'@{k}@'
            sub=ids[:i]+ids[i+1:]
            def cof(bits):
                a=b=0
                for j in range(1<<(n-1)):
                    u=(j>>i<<(i+1))|(j&((1<<i)-1))
                    a|=((bits>>u)&1)<<j
                    b|=((bits>>(u+(1<<i)))&1)<<j
                return a,b
            l,h=cof(on)
            a,z=cof(off)
            if not ((l|h)&(a|z)):
                best=min(best,solve(sub,l|h,a|z))
            ca,x=solve(sub,l,a)
            cb,y=solve(sub,h,z)
            if x==y:
                candidate=ca,x
            elif (x,y)==("1'b0","1'b1"):
                return 0,var
            elif (x,y)==("1'b1","1'b0"):
                candidate=inv,'~'+var
            elif x=="1'b0":
                candidate=cb+and2,f'({var} & {y})'
            elif y=="1'b0":
                candidate=ca+and2+inv,f'(~{var} & {x})'
            elif x=="1'b1":
                candidate=cb+or2+inv,f'(~{var} | {y})'
            elif y=="1'b1":
                candidate=ca+or2,f'({var} | {x})'
            else:
                candidate=ca+cb+mux,f'({var} ? {y} : {x})'
            best=min(best,candidate)
            if not ((l|z)&(a|h)):
                c,q=solve(sub,l|z,a|h)
                best=min(best,(c+xor,f'({var} ^ {q})'))
        return best

    def fit(n,on,off):
        assert not on&off
        return solve(tuple(range(n)),on,off)
    return fit


def compress(m,base,*,widen=True,reverse=False):
    net=base.copy()
    fit=fit_engine()
    def price(k):
        p,t=net[k]
        return fit(len(p),t,((1<<(1<<len(p)))-1)^t)
    v,d,y=m.evaluate(net)
    savings=0
    edits=[]
    for w in sorted(net,key=lambda x:(d[x],x),reverse=reverse):
        if w not in net or w=='o39':
            continue
        care=m.sensitivity(net,y,w)
        options=[((),tuple(net[w][0]))]
        if widen:
            for size in (2,3):
                options.extend((inside,p) for root,inside,p in windows(m,net,size)
                               if root==w and len(p)<=6)
        choices=[]
        for inner,pins in options:
            rows=[care]
            for q in pins:
                rows=[m.b.lut(t,(r,v[q])) for t in (2,8) for r in rows]
            on=sum(1<<i for i,a in enumerate(rows) if m.b.lut(8,(a,v[w])))
            off=sum(1<<i for i,a in enumerate(rows) if m.b.lut(2,(a,v[w])))
            cost,expr=fit(len(pins),on,off)
            gain=sum(price(q)[0] for q in (*inner,w))-cost
            if gain<1e-5 and not inner:
                continue
            if gain< -1e-5:
                continue
            used=sorted({int(i) for i in re.findall(r'@(\d+)@',expr)})
            if not used:
                used=[0]
            usedpins=[pins[i] for i in used]
            # Reconstruct the chosen full function before committing it.
            tbl=truth(expr,used)
            trial={**net,w:(usedpins,tbl)}
            try:
                trial=m.prune(trial)
            except AssertionError:
                continue
            choices.append((gain,len(net)-len(trial),trial))
        if choices:
            gain,_,net=max(choices,key=lambda item:item[:2])
            savings+=gain
            edits.append(w)
            v,d,y=m.evaluate(net)
        if m.b.lut.cache_info().currsize>300000:
            m.b.lut.cache_clear()
    return net,dict(edits=edits,estimated_saving=round(savings),nodes=len(net)-1)


def truth(expr,used):
    # Parse only the generated expression grammar. No evaluation of HDL text.
    tokens=re.findall(r"1'b[01]|@\d+@|[~&^|()?:]",expr)
    mask=(1<<(1<<len(used)))-1
    pos=iter(tokens)
    def parse():
        q=next(pos)
        if q=='~':
            return mask^parse()
        if q.startswith("1'b"):
            return mask if q[-1]=='1' else 0
        if q.startswith('@'):
            i=used.index(int(q[1:-1]))
            return sum(1<<j for j in range(1<<len(used)) if j>>i&1)
        assert q=='('
        x=parse()
        op=next(pos)
        y=parse()
        if op=='?':
            assert next(pos)==':'
            a=(x&y)|((mask^x)&parse())
        else:
            a={'&':x&y,'|':x|y,'^':x^y}[op]
        assert next(pos)==')'
        return a
    result=parse()
    assert next(pos,None) is None
    return result


def render(m,net):
    fit=fit_engine()
    ids={q:f'g{i}' for i,q in enumerate(net)}
    ids.update({f'b{i}':f'banks[{i}]' for i in range(32)})
    ids['half']='half'
    lines=[HEAD,'wire '+','.join(ids[w] for w in net)+';']
    for w,(p,t) in net.items():
        n=len(p)
        _,expr=fit(n,t,((1<<(1<<n))-1)^t)
        assert truth(expr,list(range(n)))==t
        lines.append('assign '+ids[w]+' = '+re.sub(r'@(\d+)@',lambda h:ids[p[int(h[1])]],expr)+';')
    lines.extend(f'assign y[{i}] = {ids[q]};' for i,q in enumerate(m.outputs))
    return '\n'.join(lines+['endmodule',''])


def make(key):
    assert key in ('E0','E1','E','Er','Efull')
    m,_=setup('E')
    net=json.loads((RUNS/'dcShort.json').read_text())
    if key=='Efull':
        # Keep the F2 functions exact. Only internal pin correlations remain free.
        m.y=m.evaluate(net)[2]
        m.care=[1]*len(m.y)
        m.dc=[0]*len(m.y)
    meta={}
    if key!='E0':
        net,meta=compress(m,net,widen=key!='E1',reverse=key=='Er')
    print(key,meta,flush=True)
    out=emit(m,key,render(m,net))
    (out/'network.json').write_text(json.dumps(net))
    (out/'choices.json').write_text(json.dumps(meta))
    prove(m,out)


if __name__=='__main__':
    import sys
    if not __debug__:
        raise RuntimeError('Enable assertions')
    make(sys.argv[1])
