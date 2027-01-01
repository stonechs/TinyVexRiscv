"""Bit-parallel negative screening. Only concrete distinctions exclude a divisor set."""
import json,random
from functools import lru_cache
from phase617 import yosys

def patterns(rng,count):
    for i in range(count//4):
        op=rng.choice([3,19,23,35,51,55,99,103,111,51,51,19])
        f=rng.choice({3:[0,1,2,4,5],35:[0,1,2],99:[0,1,4,5,6,7],103:[0]}.get(op,range(8)))
        word=(rng.getrandbits(32)&~0x707f)|op|(f<<12)
        if op==51 or (op==19 and f in (1,5)):
            word&=0x1ffffff
            if op==51 and rng.randrange(3)==0:word=(word&~0x7000)|(rng.randrange(4)<<12)|(1<<25)
            elif f==5 and rng.randrange(2):word|=1<<30
        if i%3==0:
            word=rng.getrandbits(32)
            if i%6==0:word=(word&~0xffff)|rng.choice([0x8082,0x9006,0x8c21,0x6141,0x4511,0x4582,0x0406,0x810d,0xc226])
        half=rng.randrange(2)
        if half:word=(word>>16)|((word&65535)<<16)
        s=rng.choice([0,1,2,3,4,15,29,30,31,rng.randrange(32)])
        for phase,rsp in [(rng.choice([0,2,3]),1),(4,rng.randrange(2)),(32+s,0),(rng.choice([0,2,2,2,3]),0)]:
            yield word,half,phase,rsp

class Samples:
    def __init__(self,folder,index,probes,count=8192):
        if not (folder/'sim.json').exists():
            yosys(folder,'read_verilog trace.v; hierarchy -top compare; proc; flatten; opt; techmap; opt; '
                  'aigmap; opt_clean; write_json sim.json','sim.log')
        graph=json.loads((folder/'sim.json').read_text())['modules']['compare']
        ports={k:p['bits'] for k,p in graph['ports'].items()}
        gates={}
        for c in graph['cells'].values():
            typ=c['type']
            assert typ in ('$_AND_','$_NOT_')
            p=c['connections']
            gates[p['Y'][0]]=tuple(p[x][0] for x in 'AB' if x in p)
        rng=random.Random(617)
        self.all=allbits=(1<<count)-1
        signals={'0':0,'1':allbits}
        for k,values in zip(('banks','half','phase','rsp'),zip(*patterns(rng,count))):
            for j,b in enumerate(ports[k]):
                signals[b]=sum(1<<i for i,x in enumerate(values) if x>>j&1)
        for b in ports['other']:signals[b]=rng.getrandbits(count)
        probe=set(ports['probe'])
        order=[]
        @lru_cache(None)
        def visit(x):
            if x in signals:return False
            if x in probe:return True
            args=gates[x]
            live=list(map(visit,args))
            if any(live):
                order.append((x,*args))
                return True
            signals[x]=signals[args[0]]^allbits if len(args)==1 else signals[args[0]]&signals[args[1]]
            return False
        assert not any(map(visit,ports['taps']))
        self.values={q:signals[ports['taps'][j]] for q,j in index.items()}
        end=ports['bad'][0]
        assert visit(end)
        def simulate(number):
            for i,b in enumerate(ports['probe']):signals[b]=allbits if number>>i&1 else 0
            for gate in order:
                if len(gate)==2:signals[gate[0]]=signals[gate[1]]^allbits
                else:signals[gate[0]]=signals[gate[1]]&signals[gate[2]]
            return signals[end]
        assert simulate(1023)==0
        self.masks={w:simulate(j) for w,j in probes.items()}
        print('screen',count,len(order),len(self.masks),flush=True)
    def conflict(self,q,pins,pool):
        # In each LUT input row, seek two observable, opposite outputs.
        rows=[self.masks[q]]
        for w in pins:
            v=self.values[w]
            rows=[y for x in rows for y in (x&v,x&~v) if y]
        result=[]
        for row in rows:
            a=row&self.values[q]
            b=row&~self.values[q]
            if not a or not b:continue
            # Shrink to a pair that agrees on as many nearby nodes as possible.
            for w in pool[:28]:
                v=self.values[w]
                if a&v and b&v:a&=v;b&=v
                elif a&~v and b&~v:a&=~v;b&=~v
            i=(a&-a).bit_length()-1
            j=(b&-b).bit_length()-1
            result.append(sum(1<<k for k,w in enumerate(pool) if ((self.values[w]>>i)^(self.values[w]>>j))&1))
        return result
