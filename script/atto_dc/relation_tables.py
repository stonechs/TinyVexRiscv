"""Publish physical rows, stage masks, optimality witnesses and input projections."""
from relation import *
from support_dc import fmt

alphabet = 'ABCDEFGHIJKLMNOPQRSTuvwxy0000011'
stages = ['base','A','B','C','ABC']
opnames = {3:'LOAD',15:'FENCE',19:'OP-IMM',35:'STORE',51:'OP',99:'BRANCH',103:'JALR',115:'SYSTEM'}
def identity(j):
    if j<83:
        return pins[j]['组'],pins[j]['指令']
    op = j-83
    return f'R00-{op:02X}',opnames.get(op,'CUSTOM' if op in (11,43,91,123) else 'OTHER')

def symbols(j,c):
    if j>=83:
        return alphabet[:-7]+format(j-83,'07b')+'0'+'@'*53
    z = ''
    for name,width in fields.items():
        word = pins[j][name]
        if word=='Dnz':
            assert c[0][0]==span(11,7)
            word = str(int(c[0][2]))
        z += word if len(word)==width else '@'*width
    assert len(z)==86
    return z

def conflicts(edges):
    return ' '.join('+'.join(map(str,e)) for e in edges)

def publish():
    def get(name):
        return json.loads((out/(name+'.json')).read_text())
    rows,deps,groups = get('new_e'),get('deps'),groups_all()
    source = readcsv('native_truth')
    truth,summary = [],[]
    for k,((j,c,n,m),r,dep) in enumerate(zip(groups,rows,deps,strict=True)):
        key = f'G{k+1:03d}'
        ident = identity(j)
        summary.append([key,*ident,n,*[textmask(set(r[s])) for s in stages],
                        ';'.join(names(t) for t in r['D']),names(r['E']),
                        *[conflicts(r.get(s+'proof',[])) for s in ('B','C','ABC')]])
        z = symbols(j,c)
        masked = ''.join('X' if i in r['ABC'] else z[85-i] for i in reversed(bits))
        values = []
        for width in fields.values():
            values.append(masked[:width])
            masked = masked[width:]
        for side in range(2):
            def route(x):
                return x[16:]+x[:16] if side else x
            if j<83:
                prefix = list(source[2*k+side].values())[:8]
            else:
                prefix = [*ident,str(side)+route(z[:32]),'不匹配 R01..R41','all','all',f'W[6:0]=={j-83}',n]
            truth.append([key,*prefix,*['X'+route(x) for x in dep],names(r['E']),*values])
    for old in source[2*439:-2]:
        assert old['组'].startswith('X')
        truth.append([old['组'],*list(old.values())])
    assert sum(int(r[8]) for r in truth)==2**33
    head = list(source[0])
    head[10] = 'E取反位'
    save('relation_truth',['编号']+head,truth)
    save('relation_stages',['编号','组','指令','W数',*stages,'D候选','E取反位','B冲突','C冲突','ABC冲突'],summary)
    use = get('new_use')
    stats = []
    for a,b in zip(get('abc'),get('new_final'),strict=True):
        assert a[:3]==b[:3]
        joint = b[5]
        if a[0]=='C+R+R00' and str(labels.index(a[1])) in use:
            joint = fmt(set(range(33))-set(use[str(labels.index(a[1]))]),33)
            assert joint.count('K')==b[3]
        stats.append([*a[:4],b[3],a[5],*b[4:],joint])
    save('relation_support','域 输出 基线 ABC E ABC同时省略 E单独省略 E同时省略 E冲突差分位 E共享选取'.split(),stats)

if __name__=='__main__':
    publish()
