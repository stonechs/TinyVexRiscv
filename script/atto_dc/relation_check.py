"""Read back the published CSV without any relation build intermediates."""
from relation_tables import *
from relation_d import unsafe_flip
from relation_inputs import side

def certify(a,key,domain,proof,free):
    assert free<=domain
    edges = [set(map(int,e.split('+'))) for e in proof.split()]
    for e in edges:
        assert e<=domain and a.unsafe(key,e)
    # Independent exact hitting set bound after removing forced vertices.
    forced = {next(iter(e)) for e in edges if len(e)==1}
    edges = [e for e in edges if not e&forced]
    @lru_cache(None)
    def cover(todo):
        if not todo:return 0
        return 1+min(cover(tuple(k for k in todo if i not in edges[k])) for i in edges[todo[0]])
    assert len(free)==len(domain)-len(forced)-cover(tuple(range(len(edges))))

def parse(t):
    return {labels.index(name) for name in t.split()}

def verify():
    groups = groups_all()
    data = readcsv('relation_truth')
    steps = readcsv('relation_stages')
    src = readcsv('native_truth')
    assert len(data)==2*len(groups)+68 and len(groups)==len(steps)
    assert sum(int(r['物理输入数']) for r in data)==1<<33
    for r,old in zip(data[-68:],src[-70:-2],strict=True):
        assert list(r.values())[1:]==list(old.values()) and r['组'].startswith('X')
    a = Audit('glucose42')
    s = a.s
    z = s.load('b300',{f'w[{i}]':v for i,v in enumerate(a.w)})
    keys = keys_for(s,a.w,a.keys,groups)
    seen = -1
    rows = []
    for k,((j,c,n,base),key,r) in enumerate(zip(groups,keys,steps)):
        assert s.sat(key) and not s.sat(key,seen)
        seen = -s.both(-seen,-key)
        assert int(r['W数'])==n and (r['组'],r['指令'])==identity(j)
        masks = {t:maskvals(r[t]) for t in stages}
        assert masks['base']==base
        for t,m in masks.items():
            assert textmask(m)==r[t] and not a.unsafe(key,m)
        assert (base<=masks['A'] and masks['A']&ctl==base) if 42<=j<83 else masks['A']==base
        if j<83:
            assert masks['B']==base
            certify(a,key,allbits if j<42 else ctl,r['C冲突'],masks['C'])
            assert list(src[2*k].values())[6]==describe(c)
            assert maskvals(''.join(list(src[2*k].values())[11:]))==base
        else:
            assert not masks['C']
            if j-83 not in protected:certify(a,key,ctl,r['B冲突'],masks['B'])
        free = masks['ABC']
        alts = [parse(t) for t in r['D候选'].split(';') if t]
        edit = parse(r['E取反位'])
        if j-83 in protected:
            assert not any(masks.values()) and not alts
        else:
            certify(a,key,allbits,r['ABC冲突'],free)
        for t in alts:
            assert len(t)>=2 and not t&free and not unsafe_flip(a,key,free,t)
        assert not edit or edit in alts
        rows.append(dict(ABC=free,E=edit))
        for direction in (0,1):
            line = data[2*k+direction]
            assert line['编号']==r['编号'] and line['E取反位']==r['E取反位']
            assert int(line['物理输入数'])==n*(65536 if j<42 else 1)
            if j<83:
                assert list(line.values())[1:9]==list(src[2*k+direction].values())[:8]
            else:
                pat = alphabet[:-7]+format(j-83,'07b')
                assert line['物理匹配']==str(direction)+(pat[16:]+pat[:16] if direction else pat)
                assert line['W条件']==f'W[6:0]=={j-83}' and line['原条件']=='不匹配 R01..R41'
            word = ''.join(list(line.values())[12:])
            assert len(word)==86 and maskvals(word)==free
            if direction:
                assert word==first
                for col in ['行内86位依赖','行内控制依赖']:
                    dep = data[2*k][col]
                    assert line[col]=='X'+dep[17:]+dep[1:17]
                continue
            first = word
            for i,ch in enumerate(reversed(word)):
                if ch in 'X@':continue
                if ch in '01':lit = 1 if ch=='1' else -1
                elif j<42:lit = a.w[109-ord(ch.lower())]*(-1 if ch.isupper() else 1)
                else:lit = a.w[31-alphabet.index(ch)]
                assert not s.sat(key,s.xor(lit,z[f'z[{i}]'])),(k,i,ch)
    assert not s.sat(-seen,a.w[0],a.w[1])
    assert not s.sat(-seen,-s.join(-x for x in a.keys[:42]))
    print('PASS coverage, values, masks, cardinality, D/E',len(data),flush=True)
    for stage in ['ABC','E']:
        if stage=='ABC':
            current = [dict(ABC=r['ABC']) for r in rows]
        else:current = rows
        s = Sat()
        s.db.delete()
        s.db = Solver(name='glucose42',bootstrap_with=[[1]])
        w,p,u,ca,left = side(s,groups,current)
        v,q,y,cb,right = side(s,groups,current)
        change = [s.xor(x,b) for x,b in zip(u,y)]
        diff = [s.xor(x,b) for x,b in zip(p,q)]
        logical = [s.xor(x,b) for x,b in zip(w,v)]
        for t,old in zip(readcsv('relation_support'),readcsv('native_support'),strict=True):
            mode = t['域']
            i = labels.index(t['输出'])
            assert [mode,t['输出'],t['基线']]==[old['域'],old['输出'],old['保留数']]
            for field in (['ABC同时省略'] if stage=='ABC' else ['E同时省略','E共享选取']):
                mask = t[field]
                assert len(mask)==33 and mask.count('K')==int(t[stage])
                assert not s.sat(left(mode,i),right(mode,i),change[i],*[-d for d,x in zip(diff,mask[::-1]) if x=='K'])
        if stage=='E':
            for k,r in enumerate(rows):
                for col,ids in [('行内86位依赖',bits),('行内控制依赖',ctl)]:
                    mask = data[2*k][col]
                    assert len(mask)==33 and mask[0]=='X'
                    different = -s.join(-change[i] for i in ids if i not in r['ABC'])
                    assert not s.sat(ca[k],cb[k],different,*[-d for d,x in zip(logical,mask[::-1]) if x=='K'])
        print('PASS projections',stage,flush=True)
if __name__=='__main__':
    verify()
