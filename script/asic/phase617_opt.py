"""BDD reachability, LUT4 refitting and joint sharing on the V6.1.7 extended cone."""
from phase617 import *
from dc8_domain import REACH
from rtl_d_model import Cut
from rtl_d_mapped import mapped,aliases
from dc8_search import rank,remove
from f2_joint import coalesce
from f2_windows import cascade

def events(m):
    out=WORK/'B'
    model=out/'events.v'
    model.write_text("""module care(input [31:0] banks, input half,rsp,input [5:0] phase, output [5:0] use_event);
    wire [15:0] h=half?banks[31:16]:banks[15:0];
    wire [5:0] phase_next=0;
    """+E_PROFILE+REACH+"""
    wire id=(phase==0 || phase==2 || phase==3) && rsp;
    assign use_event = {phase==0 && !rsp,
      !rsp && phase==3 && supported && reachable,
      !rsp && phase==2 && supported,
      phase[5] && supported && reachable, phase==4 && supported, id && supported};
endmodule
""")
    yosys(out,'read_verilog events.v; synth -top care -noabc; aigmap; write_json events.json','events.log')
    j=json.loads((out/'events.json').read_text())['modules']['care']
    ports=j['ports']
    b=m.b
    vals={'0':0,'1':1}
    for p,names in [('banks',BANKS),('half',[m.pc]),('phase',m.v.q),('rsp',[RSP])]:
        for x,w in zip(ports[p]['bits'],names,strict=True):
            vals[x]=m.inputs[m.keys[w]]
    gates={c['connections']['Y'][0]:c for c in j['cells'].values()}
    def val(x):
        if x not in vals:
            c=gates[x]
            t={'$_AND_':8,'$_NOT_':1}[c['type']]
            vals[x]=b.lut(t,tuple(val(c['connections'][p][0]) for p in ('AB' if t==8 else 'A')))
        return vals[x]
    return [val(x) for x in ports['use_event']['bits']]

class PhaseCut(Cut):
    def __init__(self):
        self.ref=REF/'audit'
        v,self.pc,self.g,self.u=expanded(self.ref)
        self.v=v
        self.o=sorted(self.u)
        self.rf=[i for i,w in enumerate(self.o) if any('/ADB' in k for k in self.u[w])]
        assert len(self.rf)==10 and len(self.o)==69
        self.outputs=[f'o{i}' for i in range(len(self.o))]
        self.names=dict(zip(self.o,self.outputs))
        self.keys={w:f'b{i}' for i,w in enumerate(BANKS)}
        self.keys.update({w:f's{i}' for i,w in enumerate(v.q+[RSP])})
        self.keys[self.pc]='half'
        self.unchanged=set()
        self.b=b=Diagram()
        self.x=x=[b.node(i+8,0,1) for i in range(32)]
        half=b.node(7,0,1)
        self.inputs={f'b{i}':b.lut(0xca,(x[i],x[i^16],half)) for i in range(32)}
        self.inputs['half']=half
        self.inputs.update({f's{i}':b.node(i,0,1) for i in range(7)})
        self.aux=set()
        def key(w):
            if w in self.g:return self.names.get(w,w)
            if w not in self.keys:
                n,p,t=v.logic[w]
                assert all(q in v.q for q in p)
                self.keys[w]='aux'+str(len(self.aux))
                self.aux.add(self.keys[w])
                self.inputs[self.keys[w]]=b.lut(t,tuple(self.inputs[key(q)] for q in p))
            return self.keys[w]
        self.net={key(w):([key(q) for q in v.logic[w][1]],v.logic[w][2]) for w in self.g}
        self.y=[]
        self.y=self.evaluate(self.net)[2]
        guards=events(self)
        masks=json.loads((WORK/'B/dc.json').read_text())
        self.care=[]
        for i,w in enumerate(self.o):
            care=0
            for dc,guard in zip(masks,guards,strict=True):
                if not dc>>i&1:care=b.lut(14,(care,guard))
            self.care.append(care)
        self.dc=[b.lut(1,(c,)) for c in self.care]
        print('model',rank(self,self.net),'bdd',len(b.nodes),flush=True)
    def check(self,y,mode=1):
        if not self.y:return []
        changed=[]
        for i,(a,z,c) in enumerate(zip(self.y,y,self.care,strict=True)):
            if a!=z:
                assert not self.b.lut(8,(self.b.lut(6,(a,z)),c)),i
                changed.append(i)
        return changed
    def prune(self,net):
        @lru_cache(None)
        def independent(q):
            if q in self.inputs:return q.startswith('b') or q=='half'
            return all(independent(w) for w in net[q][0])
        assert all(independent(f'o{i}') for i in self.rf)
        return super().prune(net)

def emit(m,net,key):
    dest=RUN/key
    dest.mkdir(exist_ok=True,parents=True)
    (dest/'net.json').write_text(json.dumps(net))
    print('result',key,rank(m,net),aliases(m,net),flush=True)
    mapped(m,net,dest/'raw.v')
    text=re.sub(r'\\\S+',lambda r:r[0].replace('/','__H__'),(dest/'raw.v').read_text())
    (dest/'F2.v').write_text(text)

if __name__=='__main__':
    m=PhaseCut()
    key=sys.argv[1]
    if key=='C':
        net=remove(m,m.net,limit=65)
    elif key=='D':
        net=json.loads((RUN/'C/net.json').read_text())
        vals=m.evaluate(net)[0]
        initial=rank(m,net)[0]
        focus={w for w in net if m.b.deps(vals[w]) & set(range(7))}
        print('mixed roots',len(focus),flush=True)
        net=coalesce(m,net,focus=focus)
        print('shared',rank(m,net),flush=True)
        net=cascade(m,net,focus=focus)
        print('factored',rank(m,net),flush=True)
        if rank(m,net)[0]<initial:
            net=remove(m,net,-1,100)
    else:raise ValueError(key)
    emit(m,net,key)
