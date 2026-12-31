"""Map real RTL fields onto a LUT4 dictionary, pruning unreachable entries."""
from pathlib import Path
from word_map import parse
from mux_space import Z,FIELD

def map_rtl(t,key,change):
    net=parse(Path(__file__).with_name('rtl_c_seed.blif'))
    # Exact matches (including polarities) of the expanded instruction.
    fields='zero zero ~o2 ~new_n285 ~o1 ~o71 ~o3 o24 o25 o26 o4 o5 ~o0 o68 o6 o7 o8 o9 o10 o11 o12 o13 o14 o15 o16 o17 o18 o19 o20 o21 o22 o23'.split()
    # "zero" names bit 0 (also drives bit 1), not a constant.
    net['zero']=(['b0','b12','b13','o61'],43695)
    roots={FIELD:fields,'execute_SHORT_INST':['~o64']}
    if 'i' in key:
        roots['execute_FazySrc_lowImm']='o40 o41 o42 o43 o44'.split()
    if 'm' in key:
        roots.update(FazyPipeline_mul=['o38'],FazyPipeline_isLoad=['o58'],
                     memory_FazyDBus_slt=['o62'],memory_FazyDBus_lb=['o72'],
                     memory_FazyDBus_ext=['o59'],memory_FazyDBus_fill=['o61'])
    if 'a' in key:
        roots.update(execute_FazyAlu_hi=['o33'],execute_FazyAlu_lo=['o34'],
                     execute_FazySrc_shifting=['o50'],execute_FazyShift_shift=['o50'],
                     execute_FazySrc_signedMul=['o60'])
    if 'r' in key:
        net['regop']=(['b5','b6','o45','o49'],240)
        net['indirect']=(['b3','b6','o2','o46'],1280)
        roots.update(execute_FazySrc_regOperand=['regop'],execute_FazySrc_indirect=['indirect'])
    if 'f' in key:
        # Transfer two local cuts from the earlier fast network only.
        # Preserve the strict load size cone. Prove the resulting uses in context.
        net['new_n256']=(['o69','o64','b14','b0'],17440)
        net['new_n161']=(['b15','o2','new_n198','b0'],45100)
    if 's' in key:
        net=shrink(net,roots)
    return emit(t,net,roots,change,Z,'_zz_execute_NATIVE_6')

def emit(t,net,roots,change,low,high):
    flip={s[1:] for a in roots.values() for s in a if s.startswith('~')}
    assert not any(s in flip for a in roots.values() for s in a)
    body={}
    def name(w):
        if w.startswith('b') and w[1:].isdigit():
            j=int(w[1:])
            return (low if j<16 else high)+f'[{j}]'
        q='c4_'+w
        if w in body:return q
        p,f=net[w]
        n=len(p)
        x=sum(1<<i for i,u in enumerate(p) if u in flip)
        y=sum((((f>>(j^x))&1)^(w in flip))<<j for j in range(1<<n))
        pins=','.join(f'.I{i}({name(v)})' for i,v in enumerate(p))
        body[w]=f"  wire {q};\n  LUT{n} #(.INIT({1<<n}'h{y:x})) c4m_{w} (.F({q}),{pins});\n"
        return q
    for k,a in roots.items():
        v=[name(s.lstrip('~')) for s in reversed(a)]
        t=change(t,k,v[0] if len(v)==1 else '{'+','.join(v)+'}')
    anchor='  assign '+FIELD+' = '
    return t.replace(anchor,''.join(body.values())+anchor)

def shrink(net,roots):
    from word_net import Diagram
    from symbol_fit import Symbolic,search
    class Exact:
        evaluate=Symbolic.evaluate
        sensitivity=Symbolic.sensitivity
        def check(self,y,_):
            if hasattr(self,'old'):
                assert y==self.old
    m=Exact()
    m.b=b=Diagram()
    x=[b.node(i,0,1) for i in range(32)]
    nt=b.lut(8,tuple(x[:2]))
    m.inputs={f'b{i}':v if i<16 else b.lut(8,(v,nt)) for i,v in enumerate(x)}
    m.outputs=list(dict.fromkeys(s.lstrip('~') for a in roots.values() for s in a))
    m.care=[1]*len(m.outputs)
    vals,_,m.old=m.evaluate(net)
    net={k:f for k,f in net.items() if k in vals}
    print('decompression mapping',len(net),flush=True)
    return search(m,net,-3,1,50)
