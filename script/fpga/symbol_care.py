"""Exact symbolic projection of downstream observability, independent of opcode classes."""
import csv
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
from functools import lru_cache
from phase_mapped import observe, yosys, env
from word_net import Diagram, extract

def prepare(ref,out):
    observe(ref,out,True)
    yosys(out,'read_verilog mapped.v; hierarchy -top check; proc; flatten; opt; check -assert; '
          'write_smt2 -stbv mapped.smt2; techmap; opt; write_json graph.json','prep.log')

class Observer:
    def __init__(self,out,b,ref):
        self.b=b
        if ref is not None:
            *_,roots=extract(ref,b)
            self.imm=[roots[k] for k in [40,41,42,43,44,17,18,19,20,21,22,23]+[23]*20]
        self.graph=json.loads((out/'graph.json').read_text())['modules']['check']
        self.ports={p:d['bits'] for p,d in self.graph['ports'].items()}
        self.order=[]
        sources={q for p in self.graph['ports'].values() if p['direction']=='input' for q in p['bits']}
        drv={}
        for cell in self.graph['cells'].values():
            if cell['type']=='$scopeinfo':continue
            kind=cell['type'][2:-1]
            t={'MUX':0xca,'AND':8,'OR':14,'XOR':6,'NOT':1}[kind]
            pins=cell['connections']
            drv[pins['Y'][0]]=t,tuple(pins[k][0] for k in 'ABS' if k in pins)
        def walk(w):
            if w in sources or w in ('0','1'):return
            t,p=drv[w]
            for q in p:walk(q)
            self.order.append((w,t,p))
            sources.add(w)
        walk(self.ports['bad'][0])

    def trim(self,other,phase,rsp,half,flips,word,prev):
        # Removing irrelevant flips makes each witness valid on a wider domain.
        a={'0':0,'1':1}
        for k,v in [('other',other),('phase',phase),('rsp',rsp),('half',half)]:
            a.update({q:v>>i&1 for i,q in enumerate(self.ports[k])})
        for i,q in enumerate(self.ports['banks']):
            a[q]=word>>(i^(16*half))&1
        def bad(f):
            a.update({q:f>>i&1 for i,q in enumerate(self.ports['flips'])})
            for w,t,p in self.order:
                j=a[p[0]]
                if len(p)>1:j+=2*a[p[1]]
                if len(p)>2:j+=4*a[p[2]]
                a[w]=t>>j&1
            return a[self.ports['bad'][0]]
        for i in range(len(self.ports["flips"])):
            if flips&prev&(1<<i) and bad(flips^(1<<i)):flips^=1<<i
        return flips

    def project(self,other,phase,rsp,half,flips,word=None,sign=1):
        # A witness fixes the environment only. Leave all 32 word bits symbolic.
        tmp=getattr(self,"tmp",None) or Diagram()
        a={'0':0,'1':1}
        for k,v in [('other',other),('phase',phase),('rsp',rsp),('half',half),('flips',flips)]:
            a.update({q:v>>i&1 for i,q in enumerate(self.ports[k])})
        for i,q in enumerate(self.ports['banks']):
            a[q]=tmp.node(i^(16*half),0,1)
        if word is not None:
            # Pick an input-dependent arbitrary operand instead of enumerating
            # every immediate that can hit an equality test or bus address.
            @lru_cache(None)
            def clone(n):
                if n<2:return n
                i,l,h=self.b.nodes[n]
                return tmp.node(i,clone(l),clone(h))
            def bit(n):
                while n>=2:
                    i,l,h=self.b.nodes[n]
                    n=h if word>>i&1 else l
                return n
            if hasattr(self,'vary'):
                ids,imm=self.vary
            elif phase&32:
                ids=[54,95,207,201,196,193,188,183,178,173,168,165,161,159,155,151,147,143,
                     139,135,131,129,125,121,117,113,109,105,101,87,53,52]
                imm=self.imm[1:]+[self.imm[-1]] if flips>>67&1 else [0]+self.imm[:-1]
            else:
                ids=list(range(56,87))+[51]
                imm=self.imm
            im=sum(bit(q)<<i for i,q in enumerate(imm))
            reg=sum(((other>>q)&1)<<i for i,q in enumerate(ids))
            bias=reg-sign*im+int(sign<0)
            carry=0
            for i,q in enumerate(ids):
                r=clone(imm[i])
                if sign<0:r=tmp.lut(1,(r,))
                args=(r,(bias>>i)&1,carry)
                a[self.ports['other'][q]]=tmp.lut(0x96,args)
                carry=tmp.lut(0xe8,args)
        if hasattr(self,'engine'):
            return self.engine.run(self.b,tmp,a)
        for w,t,p in self.order:
            a[w]=tmp.lut(t,tuple(a[q] for q in p))
        @lru_cache(None)
        def copy(n):
            if n<2:return n
            j,l,h=tmp.nodes[n]
            return self.b.node(j,copy(l),copy(h))
        result=copy(a[self.ports['bad'][0]])
        self.tmp=tmp
        if tmp.lut.cache_info().currsize>200000:
            tmp.lut.cache_clear()
            self.tmp=None
        copy.cache_clear()
        return result

class Solver:
    def __init__(self,out,b,width=73,other=348):
        self.b=b
        self.cache={0:'false',1:'true'}
        self.p=subprocess.Popen(['z3','-in'],env=env(),stdin=subprocess.PIPE,
                                stdout=subprocess.PIPE,text=True)
        self.send('(set-logic QF_BV)')
        self.send((out/'mapped.smt2').read_text())
        self.send('(declare-fun s () |check_s|)(assert (|check_h| s))(assert (|check_n bad| s))')
        for k,n in [('phase',6),('rsp',1),('half',1),('other',other),('flips',width),('banks',32)]:
            term=f'(|check_n {k}| s)'
            if n==1:term=f'(ite {term} #b1 #b0)'
            self.send(f'(define-fun {k} () (_ BitVec {n}) {term})')
        self.send('(define-fun word () (_ BitVec 32) (ite (= half #b0) banks '
                  '(concat ((_ extract 15 0) banks) ((_ extract 31 16) banks))))')

    def send(self,s):
        self.p.stdin.write(s+'\n')

    def read(self):
        self.p.stdin.flush()
        r=self.p.stdout.readline().strip()
        if not r or r.startswith('(error'):raise ValueError(r)
        return r

    def expr(self,n):
        if n not in self.cache:
            i,l,h=self.b.nodes[n]
            a,z=self.expr(l),self.expr(h)
            self.send(f'(define-fun d{n} () Bool (ite (= ((_ extract {i} {i}) word) #b1) {z} {a}))')
            self.cache[n]=f'd{n}'
        return self.cache[n]

    def query(self,condition):
        self.send(f'(push 1)(assert {condition})(check-sat)')
        result=self.read()
        ret=None
        if result=='sat':
            self.send('(get-value (other phase rsp half flips word))')
            s=self.read()
            while s.count('(')!=s.count(')'):s+=' '+self.read()
            ret=[int(x[2:],16 if x[1]=='x' else 2) for x in re.findall(r'#[bx][a-f0-9]+',s)]
            assert len(ret)==6,s
        else:assert result=='unsat',result
        self.send('(pop 1)')
        return ret

    def close(self):
        self.send('(exit)')
        self.p.stdin.close()
        assert self.p.wait()==0

def count(b,n):
    @lru_cache(None)
    def rec(x,k):
        if x<2:return x<<(32-k)
        i,l,h=b.nodes[x]
        return (rec(l,i+1)+rec(h,i+1))<<(i-k)
    return rec(n,0)

def project(ref,out,order):
    # Pin the external-wire and arbitrary-environment numbering to this netlist.
    raw=(out/'mapped.v').read_text().replace('\n','\r\n').encode()
    assert hashlib.sha256(raw).hexdigest()=='a69ace50d4b48ef832759af11cdd484ca42ea951b5f9ea0800d7efde07ce8ea7'
    b=Diagram()
    ob=Observer(out,b,ref)
    z=Solver(out,b)
    assert z.query('(= flips (_ bv0 73))') is None
    result=[0]*73
    prev=0
    def solve(cond,c):
        loops=0
        prefer=i>=61
        while True:
            query=f'(and {cond} (not {z.expr(c)}))'
            witness=z.query(f'(and {query} (= ((_ extract 5 5) phase) #b0))') if prefer else None
            if witness is None:
                prefer=False
                witness=z.query(query)
            if witness is None:return c,loops
            other,phase,rsp,half,flips,word=witness
            if joint:flips=ob.trim(*witness,prev)
            if loops%5==4:print('step',i,joint,loops+1,len(b.nodes),hex(word),phase,count(b,c),flush=True)
            if loops>=5 and loops%3:
                d=ob.project(other,phase,rsp,half,flips,word,1 if loops%3==1 else -1)
            else:d=ob.project(other,phase,rsp,half,flips)
            # When projecting joint freedoms, keep the old flips legal on each word.
            f=flips&prev if joint else 0
            while f:
                k=(f&-f).bit_length()-1
                d=b.lut(2,(d,result[k]))
                f&=f-1
            q=d
            while q>=2:
                j,l,h=b.nodes[q]
                q=h if word>>j&1 else l
            assert q==1
            cc=b.lut(14,(c,d))
            assert cc!=c
            c=cc
            loops+=1
    alone=[0]*73
    log=(out/(order+'.csv')).open('w',newline='')
    wr=csv.writer(log)
    wr.writerow(['index','care_support','joint_support','independent_dc','joint_dc','single_steps','joint_steps'])
    for i in [46]+[k for k in range(73) if k!=46]:
        if i==61:
            # Start the last fanout group with a fresh SAT context.
            z.close()
            z=Solver(out,b)
            for k in [46]+[j for j in range(61) if j!=46]:
                z.send(f'(assert (=> (= ((_ extract {k} {k}) flips) #b1) (not {z.expr(result[k])})))')
        joint=False
        seed=0
        if i in (46,67):
            for phase in [3,4,32,33,63]:
                for data in (0,(1<<348)-1):
                    seed=b.lut(14,(seed,ob.project(data,phase,0,0,1<<i)))
        # Before the individual check earlier flip constraints are vacuous.
        one,n=solve(f'(= flips (_ bv{1<<i} 73))',seed)
        alone[i]=one
        joint=True
        mask=((1<<73)-1)^prev
        care,t=solve(f'(= (bvand flips (_ bv{mask} 73)) (_ bv{1<<i} 73))',one)
        result[i]=care
        z.send(f'(assert (=> (= ((_ extract {i} {i}) flips) #b1) (not {z.expr(care)})))')
        prev|=1<<i
        row=[i,len(b.deps(one)),len(b.deps(care)),2**32-count(b,one),2**32-count(b,care),n,t]
        wr.writerow(row)
        log.flush()
        print(*row,len(b.nodes),flush=True)
    assert z.query('true') is None
    z.close()
    log.close()
    obj={'nodes':b.nodes,'care':result,'single':alone}
    (out/(order+'.json')).write_text(json.dumps(obj,separators=(',',':')))

if __name__=='__main__':
    ref,out=map(Path,sys.argv[1:3])
    if not out.exists():prepare(ref,out)
    project(ref,out,sys.argv[3])
