"""J. Search local control substitutions with explicit data leaves and whole-sink SAT."""
from phase617_probe import *

def care_terms(m):
    cats=classify(m)
    guard=events(m)
    b=m.b
    @lru_cache(None)
    def cat(mask):
        r=0
        for j,c in enumerate(cats):
            if mask>>j&1:r=b.lut(14,(r,c))
        return r
    def region(row):
        acc=0
        for g,mask in zip(guard,row,strict=True):
            acc=b.lut(14,(acc,b.lut(8,(g,cat(mask)))))
        return acc
    return {w:region(r) for w,r in json.loads((PROBE/'masks.json').read_text()).items()}

def descendants(uses,w):
    skip={w}
    todo=[w]
    while todo:
        for x in uses[todo.pop()]:
            if x is not None and x not in skip:
                skip.add(x)
                todo.append(x)
    return skip

def rewrite(m,raw,*,amount=False,feedback=False):
    b=m.b
    care=care_terms(m)
    v=Net(raw)
    if amount:
        # Expose the low five RS2 bits, sign, and pipeline boundary bits
        # together so that equivalent mux expressions become available.
        names=[f'murax/system_cpu_storeSource[{i}]' for i in range(5)]
        names+=[CPU+'RegFilePlugin_regFile_spinal_port0[31]',CPU+'FazyPipeline_lane[0]']
        if feedback:
            names.extend(CPU+f'FazyPipeline_upper[{j}]' for j in (1,11,29))
            names.extend(['murax/system_cpu_storeSource[31]',CPU+'n4911_113'])
            for w in list(m.keys):
                if w in m.v.logic and w not in v.logic:
                    del m.keys[w]
        for i,w in enumerate(names):
            assert w not in m.keys
            if w in v.logic:assert feedback and w==CPU+'n4911_113'
            m.keys[w]='data'+str(i)
            m.inputs[m.keys[w]]=b.node(48+i,0,1)
    locked=protected(v)
    uses=load_map(v)
    targets=sorted((w for w in care if w in v.logic and None not in uses[w] and w not in locked),
                   key=lambda w:(len(uses[w]),w))
    print('candidates',len(targets),flush=True)
    # Per-node probe masks only propose rewrites. A fresh comparison with
    # V6.1.7 is necessary after every removal, including multi-fanout cases.
    for i,w in enumerate(targets):
        if i%20==0:print('progress',i,flush=True)
        if not uses[w] or None in uses[w] or locked.intersection(uses[w]):continue
        vals,depth=context(m,v)
        skip=descendants(uses,w)
        if feedback:
            # Selection dependencies can pass through dedicated muxes.
            deps=defaultdict(set)
            for dst,(_,pins,_) in v.logic.items():
                for src in pins:deps[src].add(dst)
            skip=descendants(deps,w)
        _,orig,init=v.logic[w]
        if any(x.startswith('loader') for x in orig):continue
        edits={w:None}
        for q in sorted(set(uses[w])):
            n,p,t=v.logic[q]
            if not n.startswith(CPU) and not n.startswith('murax/'):break
            leaves=list(dict.fromkeys(x for x in orig+p if x not in vals and x!=w))
            if any(x.startswith('loader') for x in leaves):break
            data={x:b.node(40+j,0,1) for j,x in enumerate(leaves)}
            vv=vals|data
            vv[w]=b.lut(init,tuple(vv[k] for k in orig))
            y=b.lut(t,tuple(vv[k] for k in p))
            alt=b.lut(t,tuple(vv[k] if k!=w else b.lut(1,(vv[k],)) for k in p))
            # When the old consumer is invariant to w, preserve that invariant.
            c=b.lut(8,(care.get(q,1),b.lut(14,(care[w],b.lut(9,(alt,y))))))
            local=set(p+orig)
            pool=set(vv)-skip-{'VCC','GND'}
            pool=sorted(pool,key=lambda k:(k not in local,depth.get(k,0),k))
            fit=refit(b,y,c,pool,vv,75)
            if b.lut.cache_info().currsize>260000:b.lut.cache_clear()
            if not fit:break
            edits[q]=fit
        else:
            trial=write_candidate(raw,v,edits)
            print('try',w,len(edits)-1,flush=True)
            out=PROBE/('feedback' if feedback else 'amount' if amount else 'trial')/str(i)
            nv=Net(trial)
            try:prove(m.v,nv,out)
            except subprocess.CalledProcessError:
                if 'proof did fail' not in (out/'sinks.log').read_text():raise
                print('reject',w,flush=True)
                continue
            raw=trial
            v=nv
            uses=load_map(v)
            (out/'edits.json').write_text(json.dumps(edits))
            (out.parent/'partial.v').write_text(raw)
            print('accept',w,flush=True)
    return raw

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    m=PhaseCut()
    feedback='--feedback' in sys.argv
    amount=feedback or '--amount' in sys.argv
    raw=(RUN/('L' if feedback else 'J' if amount else 'H')/'F2.v').read_text().replace('__H__','/')
    export('M' if feedback else 'L' if amount else 'J',rewrite(m,raw,amount=amount,feedback=feedback))
