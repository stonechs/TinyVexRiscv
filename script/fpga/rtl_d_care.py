"""D1-D3. Exact single and ordered joint observability on the current cuts."""
from pathlib import Path
import csv,json,re,sys
from symbol_care import Diagram,Observer,Solver,count,yosys
from phase_mapped import observe
from rvc_dc_route import cone,PNR
from mux_space import FIELD

ROOT=Path('../asic612-rtl-c/build/notable')
BASE=ROOT/'v612-mul-lutifs'
REF=Path('build/rtl_runs/d1')

def prepare(stage,out,ref=REF):
    if stage=='mapped':
        names=sorted(cone(ref)[3])
        observe(ref,out,True,len(names))
        v=(out/'mapped.v').read_text()
        # Conservative: include arbitrary iteration counts, both EX response values.
        v=v.replace('wire ex=!rsp && (phase==4 || phase[5]);','wire ex=(phase==4 || phase[5]);')
        assert 'wire ex=(phase==4 || phase[5]);' in v
    else:
        out.mkdir(parents=True,exist_ok=False)
        v=(BASE/'phase.v').read_text()
        # Same C4 design on both sides. Perturb only the field sinks.
        alt=v.split('module raw1(')[1].split('module check(')[0]
        v='module raw0('+alt+'module raw1(input [36:0] delta,'+alt+'module effects(input [36:0] flips,'+v.split('module check(')[1]
        a,z=v.split('module raw1(')
        for k,expr in [(FIELD,'{delta[30:0],delta[0]}'),('execute_SHORT_INST','delta[31]'),
                       ('execute_FazySrc_lowImm','delta[36:32]')]:
            z,n=re.subn(r'(  assign '+k+r' = [^;]+);',r'\1 ^ '+expr+';',z)
            assert n==1
        v=a+'module raw1('+z.replace('raw1 u1(','raw1 u1(.delta(flips),')
        v+="""
module check(input [140:0] other,input [36:0] flips,input [31:0] banks,
             input [5:0] phase,input rsp,half,output bad,output [2:0] eventno);
wire [12:0] pc={other[11:1],half,other[0]};
assign eventno=phase==4?1:phase[5]?2:rsp?0:phase==2?3:phase==3?4:5;
effects e(.banks(banks),.pc(pc),.phase(phase),.rsp(rsp),.opA(other[43:12]),
 .opB(other[75:44]),.acc(other[107:76]),.loadData(other[139:108]),
 .pending(other[140]),.flips(flips),.bad(bad));
endmodule
"""
        names=['inst[1:0]']+[f'inst[{i}]' for i in range(2,32)]+['short']+[f'lowImm[{i}]' for i in range(5)]
    (out/'mapped.v').write_text(v)
    (out/'names.json').write_text(json.dumps(names))
    yosys(out,'read_verilog mapped.v; hierarchy -top check; proc; flatten; opt; clean; check -assert; '
          'write_smt2 -stbv mapped.smt2; techmap; opt; aigmap; write_json graph.json','prep.log')

def immediate(b):
    from state6_timing import Net
    from functools import lru_cache
    v=Net((BASE/PNR/'MuraxV4.vo').read_text())
    pc,=[p['Q'] for n,(k,p) in v.cells.items() if 'system_cpu/FazyFetch_base_1_' in n and k.startswith('DFF')]
    @lru_cache(None)
    def fn(w):
        if w in (pc,'GND','VCC'):return int(w=='VCC')
        if w.startswith('system_instructionRam_io_loaderRead['):return b.node(int(w.split('[')[1][:-1]),0,1)
        _,p,t=v.logic[w]
        return b.lut(t,tuple(map(fn,p)))
    return [fn('murax/system_cpu/c4_o'+str(i)) for i in [40,41,42,43,44,*range(17,24)]+[23]*20]

def project(out,mode,imm_fn=immediate,operand_bits=None,*,witness_limit=None,order=None,engine=None):
    names=json.loads((out/'names.json').read_text())
    b=Diagram()
    ob=Observer(out,b,None)
    if engine:
        ob.engine = engine(ob)
    width=len(names)
    imm=imm_fn(b)
    sources=operand_bits or [list(range(i,i+32)) for i in [12,44,76]]
    mapped=(out/'leaves.json').is_file()
    if mapped and operand_bits is None:
        leaves=json.loads((out/'leaves.json').read_text())
        def idx(prefix,j):
            k,=[v for w,v in leaves.items() if w.endswith(prefix+f'[{j}]')]
            return int(k[6:-1])
        sources=[[idx('RegFilePlugin_regFile_spinal_port0',j) for j in range(32)],
                 [idx('system_cpu_storeSource',j) for j in range(32)],
                 [idx('FazyPipeline_lane',j) if j<2 else idx('FazyPipeline_upper',j-2) for j in range(32)]]
    def solver():return Solver(out,b,width,len(ob.ports['other']))
    z=solver()
    def vec(f):return f'(_ bv{f} {width})'
    assert z.query(f'(= flips {vec(0)})') is None
    result=[0]*width
    prev=0
    def solve(cond,c):
        loops=0
        while True:
            witness=z.query(f'(and {cond} (not {z.expr(c)}))')
            if witness is None:return c,loops
            if witness_limit and loops>=witness_limit:
                # A remaining witness is never a don't-care. Freeze the output
                # on all words if projection exceeds the per-pin search budget.
                print('conservative',i,loops,flush=True)
                return 1,loops
            other,phase,rsp,half,flips,word=witness
            if flips&prev:flips=ob.trim(*witness,prev)
            if loops>=4 and loops%6:
                attempt=(loops-4)%7
                ix=attempt//2%3
                if mapped and phase&32:
                    ix=2
                    bits=([0]+imm[:-1]) if (loops//2)%2 else (imm[1:]+imm[-1:])
                else:
                    ix=0 if mapped and attempt<4 else ix
                    bits=imm
                ob.vary=(sources[ix],bits)
                d=ob.project(other,phase,rsp,half,flips,word,1 if attempt%2==0 else -1)
            else:
                d=ob.project(other,phase,rsp,half,flips)
            f=flips&prev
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
            if loops%10==0:print('witness',i,loops,phase,hex(word),count(b,c),flush=True)
    def restrict(z,i):
        z.send(f'(assert (=> (= ((_ extract {i} {i}) flips) #b1) (not {z.expr(result[i])})))')
    def dump(key):
        nodes=[None,None]
        cache={0:0,1:1}
        def shrink(n):
            if n not in cache:
                i,l,h=b.nodes[n]
                triple=i,shrink(l),shrink(h)
                cache[n]=len(nodes)
                nodes.append(triple)
            return cache[n]
        (out/(key+'.json')).write_text(json.dumps(dict(names=names,care=list(map(shrink,result)),nodes=nodes),separators=(',',':')))
    def load():
        obj=json.loads((out/'single.json').read_text())
        ids=[0,1]
        for i,l,h in obj['nodes'][2:]:ids.append(b.node(i,ids[l],ids[h]))
        return [ids[x] for x in obj['care']]
    for key in mode.split(','):
        if key=='joint':alone=load()
        with (out/(key+'.csv')).open('w',newline='') as f:
            wr=csv.writer(f,lineterminator='\n')
            wr.writerow(['index','name','dc_words','witnesses','ID','EX','ITER','MEM','REDIRECT','BOOT'])
            indices = list(range(width)) if order is None or key == 'single' else order
            assert sorted(indices) == list(range(width))
            for i in indices:
                name = names[i]
                one=f'(= flips {vec(1<<i)})'
                if key=='single':
                    care,n=solve(one,0)
                    phasehits=['' for _ in range(6)]
                else:
                    phasehits=['used' if z.query(f'(and {one} (= (|check_n eventno| s) (_ bv{j} 3)))') else 'X' for j in range(6)]
                    mask=((1<<width)-1)^prev
                    care,n=solve(f'(= (bvand flips {vec(mask)}) {vec(1<<i)})',alone[i])
                result[i]=care
                if key=='joint':
                    restrict(z,i)
                    prev|=1<<i
                row=[i,name,2**32-count(b,care),n,*phasehits]
                print(key,*row,flush=True)
                wr.writerow(row)
                f.flush()
        if key=='joint':
            z.close()
            z=solver()
            for i in range(width):restrict(z,i)
            assert z.query('true') is None
            print('joint UNSAT',flush=True)
        dump(key)
    z.close()

if __name__=='__main__':
    stage,mode=sys.argv[1:]
    out=Path('build')/stage
    if not (out/'graph.json').is_file():prepare(stage,out)
    project(out,mode)
