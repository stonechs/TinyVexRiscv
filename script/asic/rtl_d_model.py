"""D-stage cut models. 37 RTL roots first, then 57 actual mapped outputs."""
from pathlib import Path
from functools import lru_cache
from collections import Counter
import json,re,sys
from rtl_d_care import BASE,REF,ROOT,cone,Diagram
from symbol_fit import Symbolic,refit,search
from mux_space import Z,FIELD
from care_ports import line

def store(path,net):
    Path(path).write_text(json.dumps(net,separators=(',',':')))

class Cut(Symbolic):
    def __init__(self,stage,mode,*,out=None,rtl=None):
        b=self.b=Diagram()
        x=self.x=[b.node(i,0,1) for i in range(32)]
        self.nt=b.lut(8,tuple(x[:2]))
        self.ct=b.lut(7,tuple(x[:2]))
        self.inputs={f'b{i}':v if i<16 else b.lut(8,(v,self.nt)) for i,v in enumerate(x)}
        out=out or Path('build')/stage
        self.stage=stage
        if stage=='rtl':self.fields(rtl)
        else:self.pins()
        self.outputs=[f'o{i}' for i in range(len(self.o))]
        assert len(self.o)==len(set(self.o))
        self.names={v:f'o{i}' for i,v in enumerate(self.o)}
        self.net={self.names.get(w,w):([self.names.get(q,q) for q in p],t) for w,(p,t) in self.net.items()}
        self.y=[]
        _,_,self.y=self.evaluate(self.net)
        if mode=='exact':self.care=[1]*len(self.o)
        else:
            obj=json.loads((out/(mode+'.json')).read_text())
            if stage=='mapped':assert obj['names']==self.o
            ids=[0,1]
            for i,l,h in obj['nodes'][2:]:ids.append(b.node(i,ids[l],ids[h]))
            self.care=[ids[n] for n in obj['care']]
        self.dc=[b.lut(1,(a,)) for a in self.care]
        assert len(self.care)==len(self.o)
        self.evaluate(self.net)
    def check(self,y,mode=1):
        if not self.y:return []
        return super().check(y,mode)
    def fields(self,rtl=None):
        t=rtl or (BASE/'MuraxJtag.v').read_text()
        args=lambda k:re.findall(r'c4_\w+',line(t,k))[::-1]
        self.o=args(FIELD)[1:]+args('execute_SHORT_INST')+args('execute_FazySrc_lowImm')
        assert len(self.o)==37 and args(FIELD)[0]==self.o[0]
        self.rf=list(range(14,24))
        self.net={}
        for n,f,w,ports in re.findall(r"LUT(\d) #\(\.INIT\(\d+'h([a-f0-9]+)\)\) c4m_\w+ \(\.F\((c4_\w+)\),(.+)\);",t):
            args=re.findall(r'\.I\d\(([^)]+)\)',ports)
            assert len(args)==int(n)
            self.net[w]=([k if k.startswith('c4_') else 'b'+k.split('[')[1][:-1] for k in args],int(f,16))
        assert len(self.net)==t.count(" c4m_")>0
    def pins(self):
        self.v,self.pc,self.g,self.u=cone(REF)
        self.o=sorted(self.u)
        assert len(self.o)==57 and len(self.g)==181
        self.rf=[i for i,w in enumerate(self.o) if any('/ADB' in k for k in self.u[w])]
        self.keys={}
        for w in self.g:
            match=re.search(r'/_zz_execute_(?:NATIVE_6|SHORT_INST)\[(\d+)\]$',w)
            if match:self.keys[w]='b'+match[1]
        assert set(self.keys.values())==set(self.inputs)
        self.net={}
        for w,n in self.g.items():
            if w in self.keys or re.search('_zz_execute_NATIVE_6_18_s[12]$',n):continue
            _,args,f=self.v.logic[w]
            self.net[w]=([self.keys.get(k,k) for k in args],f)
        assert len(self.net)==147
        self.unchanged=set(self.g)-set(self.net)
        self.net={w:self.net[w] for w in sorted(self.net)}
    def prune(self,net):
        v,d,y=self.evaluate(net)
        return {w:f for w,f in net.items() if w in v}

def isolated(m,single):
    # Replace one root at a time. Reject any change to another field in D1.
    best=m.net
    for i,w in enumerate(m.outputs):
        if m.care[i]==1:continue
        net=m.net if single else best
        vals,d,y=m.evaluate(net)
        downstream={w}
        for q in sorted(net,key=d.get):
            if downstream.intersection(net[q][0]):downstream.add(q)
        pool=[k for k in vals if k not in downstream and d[k]<d[w]+1]
        pool.sort(key=lambda k:(k not in m.outputs,d[k],k))
        alt=refit(m.b,vals[w],m.care[i],pool,vals,90)
        if not alt:continue
        tmp=dict(net)
        tmp[w]=alt
        try:
            result=m.prune(tmp)
            changed=m.check(m.evaluate(result)[2])
        except AssertionError:continue
        if single and any(j!=i for j in changed):continue
        if len(result)<len(best):
            print('root',i,len(result),changed,flush=True)
            best=result
    return best

def render(m,net,rtl=None,low=Z,high='_zz_execute_NATIVE_6'):
    t=rtl or (BASE/'MuraxJtag.v').read_text()
    keys={f'b{i}':(low if i<16 else high)+f'[{i}]' for i in range(32)}
    keys.update(zip(m.outputs,m.o))
    def name(k):return keys.get(k,k)
    def repl(r):
        k=r[1]
        w=m.names.get(k,k)
        if w not in net:return ''
        if net[w]==m.net[w]:return r[0]
        args,f=net[w]
        pins=','.join(f'.I{i}({name(q)})' for i,q in enumerate(args))
        n=len(args)
        return f"  wire {k};\n  LUT{n} #(.INIT({1<<n}'h{f:x})) c4m_{k[3:]} (.F({k}),{pins});\n"
    t,n=re.subn(r'^  wire (c4_\w+);\n  LUT\d #.*? c4m_.*?;\n',repl,t,flags=re.M)
    assert n==len(m.net) and t.count(' c4m_')==len(net)
    return t

if __name__=='__main__':
    key=sys.argv[1]
    m=Cut('rtl','single' if key=='d1' else 'joint')
    assert render(m,m.net)==(BASE/'MuraxJtag.v').read_text()
    net=isolated(m,key=='d1')
    store('build/'+key+'.json',net)
    Path('build/'+key+'.v').write_text(render(m,net))
    print(key,len(net),m.check(m.evaluate(net)[2]))
