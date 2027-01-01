"""Find correlated two-bit recodings that a rectangular X mask cannot represent."""
from sat_io import *
from tables import normal
import json
s=Sat()
bad=s.load('audit')['bad']
w=[s.ports[f'w[{i}]'] for i in range(32)]
f=[s.ports[f'flip[{i}]'] for i in bits]
rows=readcsv('pins')
keys=domain(s,w,normal)
tests=0
out=[]
for j,(key,r) in enumerate(zip(keys,rows)):
    d=json.loads((work/f'row{j}.json').read_text())
    mandatory=sorted(map(int,d['single']))
    kept=set(d['keep'])
    for i,k in itertools.combinations(mandatory,2):
        tests+=1
        fixed=[-v for b,v in enumerate(f) if b not in (i,k)]
        if s.sat(key,bad,f[i],f[k],*fixed):continue
        together=not s.sat(key,bad,f[i],f[k],*[-f[b] for b in bits if b not in kept|{i,k}])
        out.append([r['组'],r['指令'],r['追加条件'],labels[i],labels[k],int(together)])
    if j%10==0:print(j,tests,len(out),flush=True)
save('paired','组 指令 追加条件 位一 位二 兼容联合掩码'.split(),out)
print('PASS',tests,len(out))
