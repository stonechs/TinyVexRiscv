"""Read the refined table back and prove coverage and joint safety with Glucose."""
from split_dc import *
from collections import Counter

def check(groups=None,prefix='fine'):
    a=Audit('glucose42')
    s=a.s
    truth=readcsv(prefix+'_truth')
    base=readcsv('truth')
    if groups is None:groups=list(refined())
    seen=[-1]*len(pins)
    stats=Counter()
    for k,(j,c,n,free) in enumerate(groups):
        key=s.both(a.keys[j],predicate(s,a.w,c))
        assert s.sat(key) and not s.sat(key,seen[j])
        seen[j]=-s.both(-seen[j],-key)
        assert seed[j]<=free and not a.unsafe(key,free)
        for direction in [0,1]:
            r=truth[2*k+direction]
            original=base[2*j+direction]
            assert list(r.values())[:6]==list(original.values())[:6]
            assert r['W条件']==describe(c)
            assert int(r['物理输入数'])==n*(65536 if j<42 else 1)
            assert r['新增X']==names(free-seed[j])
            z=''.join(list(r.values())[11:])
            assert len(z)==86 and maskvals(z)==free
            if direction:
                assert z==previous
                for col in ('行内86位依赖','行内控制依赖'):
                    dep=truth[2*k][col]
                    assert r[col]=='X'+dep[17:]+dep[1:17]
            previous=z
        if j<42:
            words=[v for v in members(j) if accepts(v,c)]
            assert len(words)==n
            for v in words:
                expected=vec[v][1]
                for bit,ch in enumerate(z):
                    if ch=='X':continue
                    actual=int(ch) if ch in '01' else (v>>(109-ord(ch.lower()))&1)^ch.isupper()
                    assert int(expected[bit])==actual
            # Maximal at every word, even when the other X values vary together.
            packed=[sum((v>>i&1)<<q for q,v in enumerate(words)) for i in range(16)]
            for i in set(bits)-free:
                left=(1<<n)-1
                while left:
                    trial=key if left==(1<<n)-1 else s.allowed(a.w,[v for q,v in enumerate(words) if left>>q&1])
                    assert a.unsafe(trial,free|{i}),(j,c,i)
                    hit=left&a.replay(packed)
                    assert hit
                    left^=hit
        else:
            assert not free.intersection(range(54,86))
            for i in set(range(54))-free:assert a.unsafe(key,free|{i})
            # Every retained native symbol agrees with its actual b300 output.
            for field in fields:
                actual=r['分离后Y' if field=='Y' else 'BR_F3' if field=='F3' else field]
                old=pins[j][field]
                if old=='Dnz':
                    nonzero=-s.join(-b for b in a.w[7:12])
                    assert actual in '01' and not s.sat(key,nonzero if actual=='0' else -nonzero)
                elif actual!='X':assert all(x=='X' or x==y for x,y in zip(actual,old,strict=True))
        kind='C' if j<42 else 'R'
        stats[kind+' groups']+=1
        stats[kind+' changed']+=n*(free!=seed[j])
        for part,b in [('Y',set(range(54,86))),('control',set(range(54)))]:
            stats[kind+' '+part+' extra']+=n*len((free-seed[j])&b)
    for key,cover in zip(a.keys,seen,strict=True):assert not s.sat(key,-cover)
    rest=truth[2*len(groups):]
    for r,o in zip(rest,base[166:],strict=True):
        assert all(r[key]==v for key,v in o.items() if key!='行内数据依赖')
    assert sum(int(r['物理输入数']) for r in truth)==1<<33
    print('Glucose PASS',len(truth),stats)
if __name__=='__main__':check()
