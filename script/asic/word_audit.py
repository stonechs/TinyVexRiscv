"""Route and audit an exact fixed-boundary replacement on the original primitive design."""
import re
import shutil
import subprocess
from word_map import Model,parse,Path,sys
from word_net import extract,PNR,CPU
from word_route import run,SDC
from rvc_dc_route import measure,check

def compose(m,ref,net,gate,dest):
    raw=(ref/PNR/'MuraxV4.vo').read_text()
    # Replace LUTs in the cone only. Keep their original output wires and pin loads.
    seen=set()
    def strip(match):
        if match[1] not in m.g.values():return match[0]
        seen.add(match[1])
        return ''
    raw=re.sub(r'^LUT[1-4] \\?(\S+)\s+\([^;]+;\ndefparam \\?\1\s*\.INIT=[^;]+;\n',strip,raw,flags=re.M)
    assert seen==set(m.g.values()),len(seen)
    def lit(w):
        return '\\'+re.sub(r'(\[\d+\])$',r' \1',w)+' ' if '/' in w else w
    banks=[f'system_instructionRam_io_loaderRead[{i}]' for i in range(32)]
    cells=[]
    wires=[]
    def cell(k,p,t):
        assert 1<=len(p)<=4,(k,p)
        if re.fullmatch(r'o\d+',k):
            wire=m.o[int(k[1:])]
            driver=m.g[wire]
        else:
            wire=CPU+'word_'+k
            wires.append('wire '+lit(wire)+';')
            driver=wire+'_s'
        args=[f'\t.I{i}({lit(w)})' for i,w in enumerate(p)]
        args.append('\t.F('+lit(wire)+')')
        cells.append(f'LUT{len(p)} {lit(driver)} (\n'+',\n'.join(args)+
                     f"\n);\ndefparam {lit(driver)}.INIT={1<<len(p)}'h{t:x};")
        return wire
    net=net.copy()
    # Fold the single bit-13 inverter into the swap LUT and permute its users.
    assert net.pop('o69')==(['b13'],1)
    actual={}
    if gate:
        lo=cell('lo',[banks[0],banks[1],m.pc],8)
        hi=cell('hi',[banks[16],banks[17],m.pc],128)
    for i in range(32):
        if gate and i>=16:
            wire=cell(f'b{i}',[banks[i],lo,banks[i-16],hi],0xf888)
        elif i==13:
            wire=cell('o69',[banks[13],banks[29],m.pc],0x35)
            actual['o69']=wire
        else:wire=cell(f'b{i}',[banks[i],banks[i^16],m.pc],0xca)
        actual[f'b{i}']=wire
    def visit(k):
        if k in actual:return actual[k]
        p,t=net[k]
        if 'b13' in p:
            mask=1<<p.index('b13')
            t=sum(((t>>(j^mask))&1)<<j for j in range(1<<len(p)))
        actual[k]=cell(k,[visit(w) for w in p],t)
        return actual[k]
    for i in range(73):visit(f'o{i}')
    assert len(cells)==len(net)+32+2*gate
    dest.write_text(raw.replace('endmodule','\n'.join(wires+cells)+'\nendmodule',1))
    return len(cells)

def audit(folder,base):
    out=folder/'audit'
    (out/PNR).mkdir(parents=True,exist_ok=False)
    for fn in ['MuraxV4.vo','MuraxV4.rpt.txt','MuraxV4.tr','MuraxV4_tr_content.html']:
        s=(folder/PNR/fn).read_text()
        if fn.endswith('.vo'):
            s=re.sub(r'(?<![\\\w])(\w*__H__\w+)',r'\\\1 ',s)
        (out/PNR/fn).write_text(s.replace('__H__','/'))
    shutil.copyfile(folder/PNR/'MuraxV4.db',out/PNR/'MuraxV4.db')
    (out/SDC).parent.mkdir(exist_ok=True,parents=True)
    for f in [SDC,SDC.with_suffix('.cst')]:
        s=(folder/f).read_text().replace('__H__','/')
        assert s==(base/f).read_text()
        (out/f).write_text(s)
    subprocess.run([sys.executable,'-B',Path(__file__).with_name('cls_audit.py'),out/PNR,out/'cls.csv'],check=True)
    stats=measure(out)
    return stats

def verify(m,out,count,mode):
    v,pc,g,u,b,fn,y=extract(out,m.b,count)
    assert sorted(u)==m.o and all(sorted(u[w])==sorted(m.u[w]) for w in u)
    assert pc==m.pc
    changed=m.check(y,mode)
    def outside(v,g):
        return {n:(k,{p:w for p,w in pins.items() if k!='SP' or p!='DO'})
                for n,(k,pins) in v.cells.items() if n not in set(g.values())}
    assert outside(v,g)==outside(m.v,m.g)
    # Only unused DO bits on the SP instances may acquire fresh wire names.
    from state6_timing import bits
    def loads(model):
        return {q for _,pins in model.cells.values() for pin,arg in pins.items()
                if pin not in ('DO','F','Q','COUT','SUM','O') for q in bits(arg)}
    a,b=loads(v),loads(m.v)
    for n,(kind,p) in v.cells.items():
        if kind=='SP':
            for x,y in zip(bits(p['DO']),bits(m.v.cells[n][1]['DO']),strict=True):
                assert x==y or (x not in a and y not in b),(n,x,y)
    print('changed pins',changed,'external loads',sum(map(len,u.values())))
    return changed

if __name__=='__main__':
    base,ref,table,folder=map(Path,sys.argv[1:5])
    m=Model(ref,table)
    count,mode=204,0
    if len(sys.argv)>5:
        blif=Path(sys.argv[5])
        mode=int(blif.stem[1])
        source=folder.with_suffix('.v')
        count=compose(m,ref,parse(blif),int(blif.stem[3]),source)
        run(base,folder,source)
    stats=audit(folder,base)
    verify(m,folder/'audit',count,mode)
    check(folder/'audit',16,'rvc',True)
