"""C. Compare ABC mapping of ON cubes before and after Espresso on identical settings."""
from pathlib import Path
import csv
import sys
import subprocess
import shutil
from espresso_pla import model, read, cover
from rvc_care import env
from symbol_fit import parse

FLOWS={
    'plain':'if -K 4',
    'area':'dch; if -K 4 -a; mfs2; lutpack',
    'fast':'dch; if -K 4; mfs2',
    'resub':'dc2; dch; if -K 4 -a; mfs2; lutpack',
    'rewrite':'balance; rewrite; refactor; balance; rewrite -z; balance; if -K 4 -a; mfs2; lutpack',
    'factor':'if -K 4 -a; mfs2; lutpack',
}

def write_sop(m,rows,src,shared):
    lines=['.model decode','.inputs '+' '.join(m.inputs),'.outputs '+' '.join(m.outputs)]
    sums=[[] for w in m.outputs]
    for idx,(p,y) in enumerate(rows):
        if '1' not in y:continue
        if shared:
            a=[f'b{i}' for i,ch in enumerate(p) if ch!='-']
            lines+=['.names '+' '.join(a+[f'n{idx}']),p.replace('-','')+' 1']
        for i,v in enumerate(y):
            if v=='1':sums[i].append(f'n{idx}' if shared else p)
    for name,terms in zip(m.outputs,sums):
        if name=='o69':
            lines+=['.names b13 o69','0 1']
        elif not shared:
            lines+=['.names '+' '.join([*m.inputs,name])]+[p+' 1' for p in terms]
        else:
            while len(terms)>1:
                new=[]
                for j in range(0,len(terms),2):
                    if j+1==len(terms):new.append(terms[j]);break
                    w='z'+str(len(lines))
                    lines+=[f'.names {terms[j]} {terms[j+1]} {w}','1- 1','-1 1']
                    new.append(w)
                terms=new
            lines+=[f'.names {terms[0]} {name}','1 1']
    src.write_text('\n'.join(lines+['.end','']))

def normalize(path):
    from word_local import save
    net=parse(path)
    # ABC sometimes keeps constant pseudo-nets in a cut. Cofactor them out.
    while any(not p for p,t in net.values()):
        const={k:t for k,(p,t) in net.items() if not p}
        assert not any(k.startswith('o') for k in const)
        for k in const:del net[k]
        for k,(p,t) in net.items():
            if not any(q in const for q in p):continue
            a=[q for q in p if q not in const]
            tt=0
            for j in range(1<<len(a)):
                idx=sum((const[q] if q in const else j>>a.index(q)&1)<<i for i,q in enumerate(p))
                tt|=((t>>idx)&1)<<j
            net[k]=a,tt
    save(net,path)
    return net

def stats(m,path):
    net=normalize(path)
    assert net['o69']==(['b13'],1)
    assert all(1<=len(a)<=4 for a,t in net.values())
    vals,d,y=m.evaluate(net)
    assert set(net)==set(vals)-set(m.inputs)
    return [len(net)-1,len(net)+33,max(d.values()),max(d[f'o{i}'] for i in m.rf),len(m.check(y,1))]

def run(profile,name,style,keys):
    m=model(profile)
    assert profile in ('pins','guard','strict')
    out=Path('build',profile)
    rows=read(out/(name+'.pla'))
    cover(m,rows,name=='input')
    tag=name+'_'+style
    src=out/(tag+'.blif')
    write_sop(m,rows,src,style=='shared')
    with (out/(tag+'.csv')).open('w',newline='') as f:
        wr=csv.writer(f)
        wr.writerow('key core total depth rf_depth changed'.split())
        for key in keys:
            target=tag+'_'+key
            cmd=f'read_blif {src.name}; strash; {FLOWS[key]}; write_blif {target}.blif; cec {src.name} {target}.blif'
            p=subprocess.run([shutil.which('yosys-abc'),'-s','-c',cmd],cwd=out,env=env(),
                             stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=180)
            (out/(target+'.log')).write_text(p.stdout)
            if 'Networks are equivalent' not in p.stdout:raise ValueError(target)
            row=[target,*stats(m,out/(target+'.blif'))]
            wr.writerow(row)
            f.flush()
            print(*row,flush=True)

if __name__=='__main__':
    run(*sys.argv[1:4],sys.argv[4:] or list(FLOWS))
