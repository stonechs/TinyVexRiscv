"""A. Export a joint F/D/R cover. B. Minimize all 73 columns in one Espresso run."""
from pathlib import Path
import subprocess
import sys
from symbol_fit import Symbolic

TABLE=Path('docs/asic_reports/asic_v6.1.2_symbol/care.json')

def export(m,path):
    rows={}
    b=m.b
    def walk(n,pat):
        if n==0:return
        if n==1:
            row=rows.setdefault(''.join(pat),['~']*73)
            assert row[i]=='~'
            row[i]=tag
            return
        j,l,h=b.nodes[n]
        pat[j]='0'
        walk(l,pat)
        pat[j]='1'
        walk(h,pat)
        pat[j]='-'
    for i,(v,c,d) in enumerate(zip(m.y,m.care,m.dc)):
        for tag,n in [('1',b.lut(8,(v,c))),('0',b.lut(2,(c,v))),('-',d)]:
            walk(n,['-']*32)
    with path.open('w',newline='\n') as f:
        f.write(f'.i 32\n.o 73\n.type fdr\n.p {len(rows)}\n')
        for pat,row in rows.items():
            print(pat,''.join(row),file=f)
        f.write('.e\n')

def read(path):
    data=[]
    for line in path.read_text().splitlines():
        line=line.strip()
        if not line or line.startswith(('#','.')):continue
        pat,row=line.split()
        assert len(pat)==32 and len(row)==73
        assert set(pat)<=set('01-') and set(row)<=set('01-~')
        data.append((pat,row))
    assert data
    return data

def cover(m,rows,full=False):
    b=m.b
    groups={tag:[0]*73 for tag in ('10-' if full else '1')}
    for pat,row in rows:
        term=1
        for i in range(31,-1,-1):
            if pat[i]=='1':term=b.node(i,0,term)
            if pat[i]=='0':term=b.node(i,term,0)
        for i,tag in enumerate(row):
            if tag in groups:groups[tag][i]=b.lut(14,(groups[tag][i],term))
    if full:
        for i,(v,c,d) in enumerate(zip(m.y,m.care,m.dc)):
            assert (groups['1'][i],groups['0'][i],groups['-'][i])==(b.lut(8,(v,c)),b.lut(2,(c,v)),d),i
    else:
        for i,(a,y,d) in enumerate(zip(groups['1'],m.y,m.dc)):
            assert b.lut(2,(b.lut(6,(a,y)),d))==0,i
    on=[(p,r) for p,r in rows if '1' in r]
    stats=[len(rows),len(on),sum(32-p.count('-') for p,r in on),sum(r.count('1') for p,r in on),
           sum(r.count('1')>1 for p,r in on)]
    print('rows, ON cubes, input literals, output links, shared ON cubes:',*stats,flush=True)
    return groups['1']

def espresso(exe,src,dst,options):
    with dst.open('wb') as f,dst.with_suffix('.log').open('wb') as log:
        subprocess.run([exe,*options,src],stdout=f,stderr=log,timeout=480,check=True)

def model(profile):
    m=Symbolic(Path('build/ref'),TABLE)
    assert profile in ('all','pins','guard','strict')
    exact={'all':[], 'pins':[31,69], 'guard':[31,39,49,55,63,69], 'strict':range(73)}[profile]
    for i in exact:
        m.care[i]=1
        m.dc[i]=0
    return m

if __name__=='__main__':
    m=model(sys.argv[1])
    out=Path('build')/sys.argv[1]
    out.mkdir(exist_ok=True)
    src=out/'input.pla'
    if len(sys.argv)==2:
        export(m,src)
        cover(m,read(src),True)
    else:
        dst=out/(sys.argv[2]+'.pla')
        espresso(Path('build/esp/espresso.exe'),src,dst,sys.argv[3:])
        cover(m,read(dst))
