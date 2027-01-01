"""Reproject each output and each row after the conditional masks are fixed."""
from split_dc import *
from support_dc import project,fmt

def run_projection(groups=None,prefix='fine',source='support'):
    if groups is None:groups=list(refined())
    s=Sat()
    def side():
        z=s.load('b300')
        w=[s.ports[f'w[{i}]'] for i in range(32)]
        key=domain(s,w,normal)
        native=s.both(w[0],w[1])
        fallback=s.both(native,s.join(-k for k in key[42:]))
        keys=[s.both(key[j],predicate(s,w,c)) for j,c,_,_ in groups]
        half=s.new()
        phys=[s.mux(half,w[i^16],w[i]) for i in range(32)]+[half]
        def care(mode,i):
            if i==53:return -native if mode=='C' else 1
            terms=[k for k,(j,_,_,free) in zip(keys,groups) if (mode!='C' or j<42) and i not in free]
            if mode.endswith('R00'):terms.append(fallback)
            return -s.join(-k for k in terms)
        return w,phys,[z[f'z[{i}]'] for i in bits],keys,care
    a,p,u,ca,left=side()
    b,q,v,cb,right=side()
    diff=[s.xor(x,y) for x,y in zip(p,q)]
    logical=[s.xor(x,y) for x,y in zip(a,b)]
    changed=[s.xor(x,y) for x,y in zip(u,v)]
    stats=[]
    for row in readcsv(source):
        mode=row['域']
        i=labels.index(row['输出'])
        bad=s.join([left(mode,i),right(mode,i),changed[i]])
        ind,drop,why=project(s,bad,diff)
        old=int(row['保留数'])
        count=33-len(drop)
        assert count<=old
        if count<old:print(mode,labels[i],old,count,flush=True)
        stats.append([mode,labels[i],old,count,count-old,fmt(ind,33),fmt(drop,33),';'.join(why)])
    save(prefix+'_support','域 输出 原保留数 保留数 变化 单独省略S_H_L 同时省略S_H_L 冲突差分位'.split(),stats)
    truth=readcsv('truth')
    header=list(truth[0])
    data=[]
    for k,(j,c,num,free) in enumerate(groups):
        def support(ids):
            different=-s.join(-changed[i] for i in ids if i not in free)
            bad=s.join([ca[k],cb[k],different])
            _,drop,_=project(s,bad,logical[:16 if j<42 else 32])
            return fmt(drop,16 if j<42 else 32).rjust(32,'X')
        ctl=support(range(54))
        allpins=support(bits) if j<42 else ''.join('K' if x not in '01' else 'X' for x in pins[j]['Y'])
        # Native Y is exact. Extra predicates can correlate or fix input variables.
        if j>=42 and c:allpins=support(bits)
        for side_index in (0,1):
            row=truth[2*j+side_index]
            def route(pattern):
                return 'X'+(pattern[16:]+pattern[:16] if side_index else pattern)
            out=[]
            for col in header[8:]:
                word=row[col]
                if word=='Dnz':
                    assert c[0][0]==span(11,7)
                    word=str(int(c[0][2]))
                out.extend(word)
            assert len(out)==86
            masked=''.join('X' if i in free else out[85-i] for i in reversed(bits))
            assert maskvals(masked)==free
            values=[]
            for width in fields.values():
                values.append(masked[:width])
                masked=masked[width:]
            data.append([*list(row.values())[:6],describe(c),num*(65536 if j<42 else 1),
                         route(allpins),route(ctl),names(free-seed[j]),*values])
    for row in truth[166:]:
        dep='X'*33 if row['组'].startswith('X') else 'K'*33
        data.append([*list(row.values())[:6],'all',int(row['物理输入数']),dep,dep,'',*list(row.values())[8:]])
    assert sum(r[7] for r in data)==1<<33
    save(prefix+'_truth',header[:6]+['W条件','物理输入数','行内86位依赖','行内控制依赖','新增X']+header[8:],data)
    print('PASS',len(data),len(stats))
if __name__=='__main__':run_projection()
