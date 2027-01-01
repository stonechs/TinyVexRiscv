"""Display routing patterns separately from within-row data dependencies."""
from sat_io import *
from tables import fit,normal,vec,unpack
controls=readcsv('controls')
lookup={(r['组'],r['S']):r for r in readcsv('inputs')}
joint=readcsv('joint')
local=readcsv('local')
rows=[]
total=0
for j,r in enumerate(controls):
    tag=r['组']
    extra=r['追加条件']
    if j<len(joint):
        m=joint[j]
        route=local[j]
        assert (tag,extra)==(m['组'],m['追加条件'])==(route['组'],route['追加条件'])
        assert maskvals(parts(r))==maskvals(m['联合86'][32:])
        n=int(m['W取值数'])*(65536 if tag.startswith('C') else 1)
        if tag.startswith('C'):
            ws=[w for w in normal[tag] if all(w>>int(i)&1==int(b) for i,b in re.findall(r'W(\d+)=(\d)',extra))]
            # Express dependent aliases using retained wires only (e.g. C.AND rs1=rs2).
            q=fit([vec[w][1] for w in ws],ws,route['行内同时省略'])
            out=''.join('X' if c=='X' else v for v,c in zip(q,m['联合86'],strict=True))
            assert '?' not in out
            for w in ws:
                for c,u in zip(out,vec[w][1],strict=True):
                    if c in '01X':assert c in ('X',u)
                    else:assert int(u)==((w>>(109-ord(c.lower())))&1)^c.isupper()
            signals=list(unpack(out).values())
        else:
            signals=[m['分离后Y']]+list(r.values())[3:]
    else:
        n=int(lookup[tag,'0']['物理输入数'])
        signals=['X'*32 if tag[0]=='X' else 'W[31:0]']+list(r.values())[3:]
    for side in '01':
        item=lookup[tag,side]
        if j<len(joint):dep=route['S'+side+'数据依赖']
        elif tag[0]=='X':dep='X'*33
        else:dep=item['输入33位']
        rows.append([tag,r['指令'],item['输入33位'],item['原条件'],item['细分条件'],extra,n,dep,*signals])
        total+=n
assert total==1<<33 and len(rows)==236
save('truth','组 指令 物理匹配 原条件 细分条件 追加条件 物理输入数 行内数据依赖 分离后Y'.split()+list(controls[0])[3:],rows)
print('PASS',len(rows),total)
