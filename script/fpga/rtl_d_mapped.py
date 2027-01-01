"""Replace only the logical contents and fanins of the D1 decoder LUTs."""
from rtl_d_model import *
from word_audit import run,audit,check
from word_proof import prove
from phase_stats import stats
from rvc_dc_route import PNR,CPU
from state6_timing import bits
import csv

def aliases(m,net):
    return {m.o[i]:m.o[int(net[q][0][0][1:])] for i,q in enumerate(m.outputs)
            if len(net[q][0])==1 and net[q][1]==2 and net[q][0][0] in m.outputs}

def mapped(m,net,dest):
    m.evaluate(net)
    reverse={v:k for k,v in (m.names|m.keys).items()}
    def lit(w):
        return '\\'+re.sub(r'(\[\d+\])$',r' \1',w)+' ' if '/' in w else w
    text=(m.ref/PNR/'MuraxV4.vo').read_text()
    shared=aliases(m,net)
    seen=set()
    names={m.g[wire]:wire for wire in m.g if wire not in m.unchanged}
    def edit(match):
        if match[1] not in names:return match[0]
        wire=names[match[1]]
        w=m.names.get(wire,wire)
        seen.add(w)
        if w not in net or wire in shared:return ''
        p,t=net[w]
        if tuple(p)==tuple(m.net[w][0]) and t==m.net[w][1]:return match[0]
        args=[f'\t.I{i}({lit(reverse.get(q,q))})' for i,q in enumerate(p)]
        args.append('\t.F('+lit(wire)+')')
        driver=lit(match[1])
        return f'LUT{len(p)} {driver} (\n'+',\n'.join(args)+f"\n);\ndefparam {driver}.INIT={1<<len(p)}'h{t:x};\n"
    text=re.sub(r'^LUT[1-4] \\?(\S+)\s+\([^;]+;\ndefparam \\?\1\s*\.INIT=[^;]+;\n',edit,text,flags=re.M)
    assert seen==set(m.net) and set(net)<=seen
    for old,new in shared.items():
        assert text.count(lit(old))==1+len(m.u[old]),(old,text.count(lit(old)))
        text=text.replace('('+lit(old)+')','('+lit(new)+')')
        assert text.count(lit(old))==1
    dest.write_text(text)

def verify(m,d,net,model=Path('build/mapped/mapped.v'),*,strict=True,timing=None):
    v,pc,g,u=cone(d)
    shared=aliases(m,net)
    names=[shared.get(w,w) for w in m.o]
    assert pc==m.pc and len(g)==len(net)+len(m.unchanged)-len(shared),(len(g),len(net))
    assert sorted(u)==sorted(set(names))
    for w in u:
        assert sorted(u[w])==sorted(p for k,q in zip(m.o,names) if q==w for p in m.u[k])
    def outside(v,g):
        inside=set(g.values())
        return {n:(k,{p:w for p,w in pins.items() if k!='SP' or p!='DO'})
                for n,(k,pins) in v.cells.items() if n not in inside}
    gold=outside(m.v,m.g)
    for _,p in gold.values():
        for k,w in p.items():p[k]=shared.get(w,w)
    assert outside(v,g)==gold
    def loads(v):
        return {q for _,pins in v.cells.values() for pin,arg in pins.items()
                if pin not in ('DO','F','Q','COUT','SUM','O') for q in bits(arg)}
    a,z=loads(v),loads(m.v)
    for n,(k,p) in v.cells.items():
        if k=='SP':
            for x,y in zip(bits(p['DO']),bits(m.v.cells[n][1]['DO']),strict=True):
                assert x==y or (x not in a and y not in z),(n,x,y)
    @lru_cache(None)
    def fn(w,h):
        if w==pc:return h
        if w in ('VCC','GND'):return int(w=='VCC')
        if w.startswith('system_instructionRam_io_loaderRead['):
            return m.x[int(w.split('[')[1][:-1])^(16*h)]
        _,p,t=v.logic[w]
        return m.b.lut(t,tuple(fn(q,h) for q in p))
    for h in (0,1):
        assert [fn(w,h) for w in names]==m.evaluate(net)[2]
    prove(m.ref,model,d,'symbolic',len(m.o),shared)
    (d/'phase.log').write_bytes((d/'sat.log').read_bytes())
    row=stats(d, timing=timing)
    row[0]=d.parent.name
    assert row[1]==len(g)
    print(*row,flush=True)
    with (d.parent/'metrics.csv').open('w',newline='') as f:
        csv.writer(f).writerow(row)
    if strict and timing is None:check(d,16,'rvc',True)
    return row

def route(key):
    m=Cut('mapped','exact' if key in ('control','d3') else 'joint')
    net=m.net if key=='control' else json.loads(Path('build/'+key+'.json').read_text())
    folder=Path('build/runs')/key
    folder.parent.mkdir(exist_ok=True)
    src=folder.with_suffix('.v')
    mapped(m,net,src)
    run(REF,folder,src)
    audit(folder,REF)
    verify(m,folder/'audit',net)

if __name__=='__main__':route(sys.argv[1])
