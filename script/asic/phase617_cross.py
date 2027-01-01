"""H. Fit downstream LUTs together with decoder roots. Never move RF mux pins."""
from phase617_class import *
from phase617_sinks import prove
from phase617_state import lut
from symbol_fit import refit
from state6_timing import RF

def load_map(v):
    uses=defaultdict(list)
    for name,(kind,p) in v.cells.items():
        for pin,s in p.items():
            if pin not in ('DO','F','O','Q','SUM','COUT'):
                for w in bits(s):uses[w].append(p['F'] if kind.startswith('LUT') else None)
    return uses

def write_candidate(raw,v,edits):
    byname={v.logic[q][0]:q for q in edits}
    seen=set()
    def edit(match):
        n=match[1]
        if n not in byname:return match[0]
        q=byname[n]
        seen.add(q)
        if not edits[q]:return ''
        return lut(n,q,*edits[q])
    text=re.sub(r'^LUT[1-4] \\?(\S+)\s+\([^;]+;\ndefparam \\?\1\s*\.INIT=[^;]+;\n',edit,raw,flags=re.M)
    assert seen==set(edits)
    return text

def export(key,raw):
    d=RUN/key
    d.mkdir(exist_ok=True,parents=True)
    (d/'F2.v').write_text(re.sub(r'\\\S+',lambda m:m[0].replace('/','__H__'),raw))
    route(key)
    view=d/'audit'
    prove(expanded(REF/'audit')[0],expanded(view)[0],view)

def protected(v):
    guard=set()
    def trace(w):
        if w in guard:return
        guard.add(w)
        if w in v.logic:
            for q in v.logic[w][1]:trace(q)
    for n,(kind,p) in v.cells.items():
        if kind=='SDPB' and n.startswith(RF):
            for w in bits(p['ADB']):trace(w)
    return guard

def context(m,v):
    vals={w:m.inputs[q] for w,q in m.keys.items()}
    vals.update({'GND':0,'VCC':1})
    depths=dict.fromkeys(vals,0)
    def calc(q):
        if q not in vals:
            if q not in v.logic:return False
            n,p,t=v.logic[q]
            if not v.cells[n][0].startswith('LUT') or not all(map(calc,p)):return False
            vals[q]=m.b.lut(t,tuple(vals[x] for x in p))
            depths[q]=1+max(map(depths.get,p))
        return True
    for q in v.logic:calc(q)
    return vals,depths

def search(m,raw):
    v=Net(raw)
    locked=protected(v)
    val,d=context(m,v)
    uses=load_map(v)
    b=m.b
    mask=dict(zip(m.o,m.care))
    ordered=sorted((q for q in m.o if q in val and q not in locked and None not in uses[q]),
                   key=lambda q:(len(uses[q]),q))
    print('cross-boundary candidates',len(ordered),flush=True)
    for i,w in enumerate(ordered):
        v=Net(raw)
        val,d=context(m,v)
        uses=load_map(v)
        if not uses[w] or None in uses[w] or locked.intersection(uses[w]):continue
        if not any(q not in val for q in uses[w]):continue
        skip={w}
        for r in sorted(val,key=d.get):
            if r in v.logic and skip.intersection(v.logic[r][1]):skip.add(r)
        pool=set(val)-skip-{'VCC','GND'}
        edits={w:None}
        for q in sorted(set(uses[w]),key=lambda q:q in val):
            _,p,t=v.logic[q]
            data=list(dict.fromkeys(k for k in p if k not in val))
            vv=val|{k:b.node(40+j,0,1) for j,k in enumerate(data)}
            y=b.lut(t,tuple(vv[k] for k in p))
            if q in val:
                # Be conservative about propagation to downstream internal LUTs.
                care=mask.get(q,1)
            else:
                alt=b.lut(t,tuple(vv[k] if k!=w else b.lut(1,(vv[k],)) for k in p))
                care=b.lut(14,(mask[w],b.lut(9,(alt,y))))
            local=set(p)|set(v.logic[w][1])
            choices=data+sorted(pool,key=lambda k:(k not in local,d[k],k))
            fit=refit(b,y,care,choices,vv,90)
            if not fit:break
            edits[q]=fit
            if b.lut.cache_info().currsize>300000:b.lut.cache_clear()
        else:
            new=write_candidate(raw,v,edits)
            print('trial',w,len(edits)-1,flush=True)
            out=WORK/'cross'/str(i)
            try:prove(m.v,Net(new),out)
            except subprocess.CalledProcessError:
                if 'proof did fail' not in (out/'sinks.log').read_text():raise
                continue
            raw=new
            (out/'edits.json').write_text(json.dumps(edits))
            print('accepted',w,flush=True)
    return raw

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    m=refine(PhaseCut())
    raw=(RUN/'G/F2.v').read_text().replace('__H__','/')
    export('H',search(m,raw))
