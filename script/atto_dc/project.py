"""Project cared output columns onto physical input subsets using a two-copy miter."""
from sat_io import *
from tables import normal
from consumer import aig
import json,time
aig('b300','b300.v')
rows=readcsv('pins')
kept=[set(json.loads((work/f'row{j}.json').read_text())['keep']) for j in range(len(rows))]
s=Sat()
def side():
    z=s.load('b300')
    w=[s.ports[f'w[{i}]'] for i in range(32)]
    classes=domain(s,w,normal)
    native=s.both(w[0],w[1])
    fallback=s.both(native,s.join(-i for i in classes[42:]))
    half=s.new()
    phys=[s.mux(half,w[i^16],w[i]) for i in range(32)]+[half]
    return w,phys,[z[f'z[{i}]'] for i in bits],classes,fallback
a,p,u,ca,oa=side()
b,q,v,cb,ob=side()
diff=[s.xor(x,y) for x,y in zip(p,q)]
logical=[s.xor(x,y) for x,y in zip(a,b)]
changed=[s.xor(x,y) for x,y in zip(u,v)]
def project(bad,delta):
    def conflict(ignored):
        return s.sat(bad,*[-d for j,d in enumerate(delta) if j not in ignored])
    assert not conflict(set())
    if not s.sat(bad):return set(range(len(delta))),set(range(len(delta))),[]
    singles={i for i in range(len(delta)) if not conflict({i})}
    from functools import lru_cache
    examples=[]
    constraints=[]
    while True:
        # A difference forces at least one retained coordinate. Solve this
        # lower bound exactly, then try to refute it with a fresh SAT pair.
        @lru_cache(None)
        def cover(todo):
            if not todo:return ()
            e=min(todo,key=lambda j:len(constraints[j]))
            return min((tuple(sorted((i,)+cover(tuple(k for k in todo if i not in constraints[k]))))
                        for i in sorted(constraints[e])),key=lambda t:(len(t),t))
        drop=singles-set(cover(tuple(range(len(constraints)))))
        if not conflict(drop):break
        witness=s.selected(delta)
        for i in sorted(witness):
            if i in witness and conflict(witness-{i}):witness=s.selected(delta)
        assert len(witness)>1 and witness<=drop
        constraints.append(witness)
        examples.append('+'.join(str(i) for i in sorted(witness)))
    return singles,drop,examples
def fmt(free,n):
    return ''.join('X' if i in free else 'K' for i in reversed(range(n)))
def care(keys,jset,bit):
    return -s.join(-keys[j] for j in jset if bit not in kept[j])
stats=[]
start=time.time()
for mode,group in [('C',range(42)),('C+R',range(83)),('C+R+R00',range(83))]:
    for i in reversed(bits):
        ac=care(ca,group,i)
        bc=care(cb,group,i)
        if mode.endswith('R00'):
            ac=-s.both(-ac,-oa)
            bc=-s.both(-bc,-ob)
        if i==53: # SHORT remains defined even for unsupported compressed opcodes.
            ac=-s.both(-ac,s.both(a[0],a[1]))
            bc=-s.both(-bc,s.both(b[0],b[1]))
        bad=s.join([ac,bc,changed[i]])
        ind,drop,why=project(bad,diff)
        # For C with a fixed orientation the selected halfword is sufficient.
        stats.append([mode,labels[i],fmt(ind,33),fmt(drop,33),33-len(drop),';'.join(why)])
    print(mode,round(time.time()-start,1),flush=True)
save('support','域 输出 单独省略S_H_L 同时省略S_H_L 保留数 冲突差分位'.split(),stats)
local=[]
for j,r in enumerate(rows):
    anydiff=-s.join(-changed[i] for i in bits if i not in kept[j])
    bad=s.join([ca[j],cb[j],anydiff])
    n=16 if j<42 else 32
    ind,drop,why=project(bad,logical[:n])
    fixed=readcsv('inputs')
    pat=next(x['L15至0'] if n==16 else x['H15至0']+x['L15至0']
             for x in fixed if x['组']==r['组'] and x['S']=='0')
    def template(m):
        return ''.join(c if c in '01' or n-1-k not in m else 'X' for k,c in enumerate(pat))
    joint=template(drop).rjust(32,'X')
    local.append([r['组'],r['指令'],r['追加条件'],pat,template(ind),template(drop),n-len(drop),
                  '0'+joint,'1'+joint[16:]+joint[:16],';'.join(why)])
save('local','组 指令 追加条件 W模式 行内单独省略 行内同时省略 保留变量数 S0数据依赖 S1数据依赖 冲突差分位'.split(),local)
