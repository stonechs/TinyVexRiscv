"""Replace D's state DFFCE bank, then absorb the change of coordinates into its LUT users."""
from phase617 import *
from itertools import combinations,product

def lit(w):
    if '/' not in w:return w
    return '\\'+re.sub(r'(\[\d+\])$',r' \1',w)+' '

def lut(n,w,p,t):
    a=[f'\t.I{i}({lit(q)})' for i,q in enumerate(p)]
    a.append(f'\t.F({lit(w)})')
    return f'LUT{len(p)} {lit(n)} (\n'+',\n'.join(a)+f"\n);\ndefparam {lit(n)}.INIT={1<<len(p)}'h{t:x};\n"

def truth(n,fn):
    return sum(int(fn(*[(x>>i)&1 for i in range(n)]))<<x for x in range(1<<n))

def value(t,p,values):
    return t>>sum(values[q]<<i for i,q in enumerate(p))&1

def decode(x):
    cnt,ex,phase=x&31,(x>>5)&1,(x>>6)&1
    redirect=(x>>7)&1 if SIZE==8 else cnt&1
    return (32+cnt if phase else 4) if ex else (2+redirect if phase else 0)

def assign(wires,number):
    return {q:number>>i&1 for i,q in enumerate(wires)}

def admissible(x):
    # Bits 4:3 have no phase overload. Common CE naturally clears both
    # outside serial EX. E bit zero carries redirect on a MEM transition.
    s=decode(x)
    return (x&24)==(s&24) and (SIZE==8 or (x&1)==(s&1))

def represent(v):
    return v.q+[v.cells[STATE+'_phase617_'+q][1]['Q'] for q in ['phase','redirect'][:SIZE-6]]

def encode(key):
    global SIZE
    SIZE={'E':7,'F':8}[key]
    dest=RUN/key
    dest.mkdir(exist_ok=True,parents=True)
    raw=(RUN/'D/F2.v').read_text().replace('__H__','/')
    v=Net(raw)
    old=[v.cells[v.state[i]][1] for i in range(6)]
    ce,=set(p['CE'] for p in old)
    d=[p['D'] for p in old]
    prefix=CPU+'phase617_'
    cnt=[prefix+'count'+str(i) for i in range(5)]
    ex,phase,redir=[prefix+q for q in ['ex','phase','redirect']]
    phys=cnt+[ex,phase]+([redir] if SIZE==8 else [])
    decl=list(phys)
    cells=[]
    def gate(name,p,func):
        w=prefix+name
        decl.append(w)
        cells.append(lut(w+'_s',w,p,truth(len(p),func)))
        return w
    exd=gate('ex_d',[d[5],d[2]],lambda run,e:run|e)
    pd=gate('phase_d',[d[5],d[1]],lambda run,m:run|m)
    cc=gate('cnt_ce',[ce,d[5]],lambda we,run:we&run)
    def reg(n,w,data,en):
        p=dict(old[0],D=data,CE=en,Q=w)
        args=',\n'.join(f'\t.{k}({lit(q)})' for k,q in p.items())
        cells.append(f"DFFCE {lit(n)} (\n{args}\n);\ndefparam {lit(n)}.INIT=1'b0;\n")
    for i in range(5):
        reg(v.state[i],cnt[i],d[i],ce if i>=3 or (i==0 and SIZE==7) else cc)
    reg(v.state[5],ex,exd,ce)
    reg(STATE+'_phase617_phase',phase,pd,ce)
    if SIZE==8:
        red_ce=gate('redirect_ce',[ce,d[5],d[1]],lambda we,run,m:we&(1-run)&m)
        reg(STATE+'_phase617_redirect',redir,d[0],red_ce)
    # Unconstrained data in registers held by a disabled CE is intentional.
    envs=[]
    for x in range(1<<SIZE):
        if not admissible(x):continue
        envs.append(assign(phys,x)|assign(v.q,decode(x)))
    def fit(w,p,t,available):
        others=[q for q in p if q not in v.q]
        sub=[q for q in p if q in v.q]
        rows={tuple(row[q] for q in sub) for row in envs}
        fn={a:truth(len(others),lambda *xs:value(t,p,dict(zip(sub,a))|dict(zip(others,xs)))) for a in rows}
        targets=[fn[tuple(row[q] for q in sub)] for row in envs]
        pool=phys+available
        # Keep the non-state pins stable. First try direct FFs, then retain
        # shared phase terms only if a four-input fit requires them.
        for cost in range(5):
            for n in range(5-len(others)):
                for choice in combinations(pool,n):
                    if sum(q in available for q in choice)!=cost:continue
                    seen={}
                    for row,y in zip(envs,targets):
                        j=sum(row[q]<<i for i,q in enumerate(choice))
                        if seen.setdefault(j,y)!=y:break
                    else:
                        if others or choice:
                            return others+list(choice),sum(y<<(j<<len(others)) for j,y in seen.items())
        raise ValueError(w)

    direct={}
    for n,(kind,p) in v.cells.items():
        if kind.startswith('DFF'):continue
        if not set(v.q).intersection(p.values()):continue
        assert kind.startswith('LUT'),(n,kind)
        w=p['F']
        direct[n]=(w,*fit(w,*v.logic[w][1:],v.q))
    live={q for w,p,t in direct.values() for q in p if q in v.q}
    for i,q in enumerate(v.q):
        if q not in live:continue
        p=[ex,phase]+([cnt[i]] if i<5 else [])
        if i==0 and SIZE==8:p.append(redir)
        pats={sum(row[k]<<j for j,k in enumerate(p)):row[q] for row in envs}
        t=sum(bit<<x for x,bit in pats.items())
        assert all(value(t,p,row)==row[q] for row in envs)
        cells.append(lut(prefix+'adapter_'+str(i),q,p,t))
    print('live adapters',len(live),'changed consumers',len(direct),flush=True)
    def replace(m):
        if m[1] in v.state.values():return ''
        if m[1] not in direct:return m[0]
        return lut(m[1],*direct[m[1]])
    raw=re.sub(r'^(?:DFFCE|LUT[1-4]) \\?(\S+)\s+\([^;]+;\ndefparam \\?\1\s*\.INIT=[^;]+;\n',replace,raw,flags=re.M)
    declarations='\n'.join('wire '+lit(q)+';' for q in decl)
    raw=raw.replace('endmodule',declarations+'\n'+''.join(cells)+'endmodule',1)
    model=Net(raw)
    assert represent(model)==phys
    (dest/'F2.v').write_text(re.sub(r'\\\S+',lambda m:m[0].replace('/','__H__'),raw))
    verify(v,model)

def verify(v,z):
    # Independent cut proof. Every original consumer is checked on all physical
    # states x arbitrary non-state data. The state D cone is checked separately
    # on every legal next state and either CE value, including inactive counts.
    phys=represent(z)
    new={n for n in z.cells if n not in v.cells}
    def solve(w,values):
        if w in values:return values[w]
        n,p,t=z.logic[w]
        assert n in new,n
        return value(t,p,{q:solve(q,values) for q in p})
    assert set(v.cells)<=set(z.cells)
    changed=0
    for n,(kind,p) in v.cells.items():
        k,pp=z.cells[n]
        if n in v.state.values():continue
        assert k==kind or (k.startswith('LUT') and kind.startswith('LUT'))
        if not kind.startswith('LUT'):
            if kind=='SP':
                assert {i:a for i,a in p.items() if i!='DO'}=={i:a for i,a in pp.items() if i!='DO'}
                assert all(a==b or all(a not in pin.values() and b not in pin.values()
                           for nv in (v,z) for _,pin in nv.cells.values()) for a,b in zip(bits(p['DO']),bits(pp['DO']),strict=True))
            else:assert p==pp,n
            continue
        w=p['F']
        assert pp['F']==w
        _,a,t=v.logic[w]
        if set(a).isdisjoint(v.q):
            assert v.logic[w]==z.logic[w],n
            continue
        changed+=1
        data=[q for q in a if q not in v.q]
        for x in range(1<<SIZE):
            if not admissible(x):continue
            before=assign(v.q,decode(x))
            after=assign(phys,x)
            for y in range(1<<len(data)):
                others=assign(data,y)
                t0=value(t,a,before|others)
                _,args,init=z.logic[w]
                t1=value(init,args,{q:solve(q,after|others) for q in args})
                assert t0==t1,(n,x,y)
    orig=[v.cells[v.state[i]][1] for i in range(6)]
    ce,=set(p['CE'] for p in orig)
    ds=[p['D'] for p in orig]
    regs={p['Q']:p for k,p in z.cells.values() if k=='DFFCE' and p['Q'] in phys}
    assert len(regs)==SIZE
    assert all((p['CLK'],p['CLEAR'])==(orig[0]['CLK'],orig[0]['CLEAR']) for p in regs.values())
    assert decode(0)==0 and admissible(0)
    live=[0,2,3,4,*range(32,64)]
    samples=[x for x in range(1<<SIZE) if admissible(x)]
    for d,we in product(live,[0,1]):
        data=assign(ds,d)|{ce:we}
        mux=[solve(regs[q]['D'],data) if solve(regs[q]['CE'],data) else None for q in phys]
        for x in samples:
            nxt=sum((x>>j&1 if bit is None else bit)<<j for j,bit in enumerate(mux))
            assert admissible(nxt) and decode(nxt)==(d if we else decode(x))
    print('verified',SIZE,'FF',changed,'consumer LUTs,',len(live)*2*len(samples),'transitions',flush=True)

if __name__=='__main__':
    key=sys.argv[1]
    SIZE={'E':7,'F':8}[key]
    if '--check' not in sys.argv:
        encode(key)
        route(key)
    verify(expanded(RUN/'D/audit')[0],expanded(RUN/key/'audit')[0])
