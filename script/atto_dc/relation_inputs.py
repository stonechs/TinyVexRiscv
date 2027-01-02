"""Two-copy projections after exchange. Row-constant XOR cancels inside one row."""
from relation import *
from support_dc import project,fmt

def side(s,groups,rows):
    z = s.load('b300')
    w = [s.ports[f'w[{i}]'] for i in range(32)]
    keys = keys_for(s,w,domain(s,w,normal),groups)
    half = s.new()
    phys = [s.mux(half,w[i^16],w[i]) for i in range(32)]+[half]
    def care(mode,i):
        if i==53:
            return -s.both(w[0],w[1]) if mode=='C' else 1
        limit = {'C':42,'C+R':83,'C+R+R00':300}[mode]
        return -s.join(-k for k,(j,*_),r in zip(keys,groups,rows) if j<limit and i not in r['ABC'])
    zz = [s.xor(z[f'z[{i}]'],-s.join(-k for k,r in zip(keys,rows) if i in r.get('E',[]))) for i in bits]
    return w,phys,zz,keys,care

def measure(groups,rows,stage):
    s = Sat()
    a,p,u,ca,left = side(s,groups,rows)
    b,q,v,cb,right = side(s,groups,rows)
    diff = [s.xor(x,y) for x,y in zip(p,q)]
    logical = [s.xor(x,y) for x,y in zip(a,b)]
    changed = [s.xor(x,y) for x,y in zip(u,v)]
    stats = []
    for row in readcsv('native_support'):
        mode = row['域']
        i = labels.index(row['输出'])
        bad = s.join([left(mode,i),right(mode,i),changed[i]])
        ind,drop,why = project(s,bad,diff)
        stats.append([mode,labels[i],int(row['保留数']),33-len(drop),fmt(ind,33),fmt(drop,33),';'.join(why)])
        if i==0: print(mode,sum(t[3] for t in stats[-86:]),flush=True)
    (out/(stage+'.json')).write_text(json.dumps(stats))
    if stage=='abc':
        deps = []
        for k,(j,c,n,m) in enumerate(groups):
            def support(ids):
                bad = s.join([ca[k],cb[k],-s.join(-changed[i] for i in ids if i not in rows[k]['ABC'])])
                width = 16 if j<42 else 32
                _,drop,_ = project(s,bad,logical[:width])
                return fmt(drop,width).rjust(32,'X')
            deps.append([support(bits),support(ctl)])
        (out/'deps.json').write_text(json.dumps(deps))
if __name__=='__main__':
    measure(groups_all(),json.loads((out/'steps.json').read_text()),'abc')
