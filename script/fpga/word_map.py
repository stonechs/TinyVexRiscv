"""Map the same 73 nets with PC[1] outside the truth table. Work from normalized bits."""
import re
import shutil
import subprocess
from word_net import extract, Path, sys, csv, lru_cache, SHORT
from rvc_care import env
from rvc_dc import classify
from care_max import NAMES

class Model:
    def __init__(self,ref,table):
        v,pc,g,u,b,fn,y=extract(ref)
        self.v,self.pc,self.g,self.u,self.b,self.fn,self.y=v,pc,g,u,b,fn,y
        self.o=sorted(u)
        self.x=[b.node(i,0,1) for i in range(32)]
        self.nt=b.lut(8,tuple(self.x[:2]))
        self.ct=b.lut(7,tuple(self.x[:2]))
        rows=list(csv.DictReader(table.open()))
        assert [r['class'] for r in rows]==NAMES
        masks=[int(r['joint'],16) for r in rows]
        ids=[NAMES.index(classify(h)) if h&3!=3 else 27+((h>>2)&31) for h in range(65536)]
        def build(a):
            if len(set(a))==1:return a[0]
            return b.node(16-(len(a).bit_length()-1),build(a[::2]),build(a[1::2]))
        self.dc=[build([(masks[j]>>i)&1 for j in ids]) for i in range(73)]
        assert sum(1 for r in y if max(b.deps(r))>=16)==37
        print('compressed/native joint DC cells',sum((b.vector(d)&SHORT).bit_count() for d in self.dc),
              sum((b.vector(d)&~SHORT).bit_count() for d in self.dc))
        self.rf=[i for i,w in enumerate(self.o) if any('/ADB' in p for p in u[w])]

    def check(self,y,mode):
        b=self.b
        diff=[b.lut(6,(p,q)) for p,q in zip(self.y,y,strict=True)]
        for i,d in enumerate(diff):
            assert b.lut(2,(d,self.dc[i] if mode else 0))==0,i
            assert all(k<16 for k in b.deps(b.lut(8,(y[i],self.ct)))),i
        return [i for i,d in enumerate(diff) if d]

    def export(self,path,gate,mode,split):
        b=self.b
        inputs=[f'b{i}' for i in range(32)]
        outputs=[f'o{i}' for i in range(73)]
        lines=['.model decode','.inputs '+' '.join(inputs),'.outputs '+' '.join(outputs),
               '.names zero','.names one','1']
        # Every expression is keyed by its canonical truth function.
        names={0:'zero',1:'one'}
        for i,n in enumerate(self.x):
            if gate and i>=16:n=b.lut(8,(n,self.nt))
            names[n]=inputs[i]
        def emit(t,ins):
            n=b.lut(t,ins)
            if n not in names:
                w=f'z{len(names)}'
                lines.append('.names '+' '.join([names[i] for i in ins]+[w]))
                for j in range(1<<len(ins)):
                    if t>>j&1: lines.append(format(j,f'0{len(ins)}b')[::-1]+' 1')
                names[n]=w
            return n
        nt=emit(8,tuple(self.x[:2]))
        lookup={f'system_instructionRam_io_loaderRead[{i}]':i for i in range(32)}
        @lru_cache(None)
        def visit(w,kind):
            if w in (self.pc,'GND','VCC'):return int(w=='VCC')
            if w in lookup:
                i=lookup[w]
                if kind=='n' and i<2:return 1
                if kind=='c' and i>=16:return 0
                return emit(8,(nt,self.x[i])) if gate and i>=16 and kind!='n' else self.x[i]
            _,p,t=self.v.logic[w]
            args=tuple(visit(q,kind) for q in p)
            if gate and kind=='n':
                # Native cofactors may use gated upper data on the native domain.
                args=tuple(emit(8,(nt,n)) if n not in names else n for n in args)
            return emit(t,args)
        original=[visit(w,'a') for w in self.o]
        assert original==self.y
        # Project care backwards per LUT pin, including reconvergence.
        @lru_cache(None)
        def simplify(w,care):
            n=visit(w,'a')
            if not care:return 0
            if b.lut(8,(n,care))==0:return 0
            if b.lut(2,(care,n))==0:return 1
            if w not in self.g:return n
            _,p,t=self.v.logic[w]
            a=list(visit(q,'a') for q in p)
            for i in range(len(p)):
                a0=a[:];a0[i]=0
                a1=a[:];a1[i]=1
                sensitive=b.lut(6,(b.lut(t,tuple(a0)),b.lut(t,tuple(a1))))
                a[i]=simplify(p[i],b.lut(8,(care,sensitive)))
            return emit(t,tuple(a))
        chosen=[]
        for i,w in enumerate(self.o):
            care=b.lut(1,(self.dc[i],)) if mode else 1
            if split:
                c=simplify(w,b.lut(8,(care,self.ct))) if mode else visit(w,'c')
                n=simplify(w,b.lut(8,(care,nt))) if mode else visit(w,'n')
                r=emit(0xca,(c,n,nt))
            else:r=simplify(w,care) if mode else original[i]
            if any(k>=16 for k in b.deps(b.lut(8,(r,self.ct)))):
                r=original[i]
            chosen.append(r)
            lines.extend([f'.names {names[r]} o{i}','1 1'])
        self.check(chosen,mode)
        path.write_text('\n'.join(lines+['.end','']))

def parse(path):
    nodes={}
    for line in path.read_text().replace(chr(92)+'\n',' ').splitlines():
        s=line.split()
        if not s or s[0].startswith('#'):continue
        if s[0]=='.names':
            w=s[-1];args=s[1:-1]
            nodes[w]=(args,0)
            first=True
        elif not s[0].startswith('.'):
            inv=s[-1]=='0'
            t=(1<<(1<<len(args)))-1 if first and inv else nodes[w][1]
            for j in range(1<<len(args)):
                if not args or all(a=='-' or int(a)==(j>>i&1) for i,a in enumerate(s[0])):
                    t=t&~(1<<j) if inv else t|(1<<j)
            nodes[w]=(args,t)
            first=False
    return nodes

def run(ref,table,out):
    out.mkdir(exist_ok=False,parents=True)
    m=Model(ref,table)
    flows=['dch; if -K 4 -a; mfs2; lutpack','dch; if -K 4; mfs2',
           'dc2; dch; if -K 4 -a; mfs2; lutpack','balance; rewrite; refactor; balance; rewrite -z; balance; if -K 4 -a; mfs2; lutpack',
           'if -K 4 -a; mfs2; lutpack','dch; if -K 4 -a; mfs2; mfs2 -a; lutpack']
    with (out/'stats.csv').open('w',newline='') as f:
        wr=csv.writer(f)
        wr.writerow('key lut depth rf_depth swap total'.split())
        for mode in (0,1):
            for gate in (0,1):
                for split in (0,1):
                    name=f'd{mode}g{gate}s{split}'
                    m.export(out/(name+'.blif'),gate,mode,split)
                    for j,flow in enumerate(flows):
                        target=name+str(j)
                        cmd=f'read_blif {name}.blif; strash; {flow}; write_blif {target}.blif; cec {name}.blif {target}.blif'
                        p=subprocess.run([shutil.which('yosys-abc'),'-s','-c',cmd],cwd=out,env=env(),stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
                        (out/(target+'.log')).write_text(p.stdout)
                        assert 'Networks are equivalent' in p.stdout,target
                        net=parse(out/(target+'.blif'))
                        @lru_cache(None)
                        def depth(w):
                            return 1+max([depth(q) for q in net[w][0]] or [-1]) if w in net else 0
                        cost=sum(bool(a) for a,t in net.values())
                        row=[target,cost,max(map(depth,net)),max(depth(f'o{i}') for i in m.rf),32+2*gate,cost+32+2*gate]
                        wr.writerow(row)
                        print(*row,flush=True)
                        f.flush()

if __name__=='__main__':
    run(*map(Path,sys.argv[1:]))
