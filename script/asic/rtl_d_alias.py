"""D6 extended resubstitution, shared drivers, then logical RF depth reduction."""
from rtl_d_model import Cut,Path,refit,search,store,json


def read(key):
    return json.loads(Path('build/'+key+'.json').read_text())


def share(m,key,net):
    # Try direct reuse of an existing driver. Prove the whole vector, including
    # effects at all sinks of both outputs, before saving a one-wire alias.
    v,d,y=m.evaluate(net)
    for w in m.outputs:
        if any(w in pins for pins,_ in net.values()):continue
        for q in m.outputs:
            if w==q:continue
            diff=m.b.lut(6,(v[w],v[q]))
            if m.b.lut(8,(m.care[int(w[1:])],diff)):continue
            trial=net.copy()
            trial[w]=([q],2)
            trial=m.prune(trial)
            print(key,w,'->',q,'LUT',len(trial)+33)
            if (w,q)==('o39','o42'):
                store('build/'+key+'x.json',trial)
                return
    raise ValueError('Expected driver pair missing')


def rf_candidates(m,net):
    v,d,y=m.evaluate(net)
    aliases={w for w,(pins,t) in net.items() if len(pins)==1 and t==2}
    rf=set('o'+str(i) for i in m.rf)
    for q in sorted(net,key=d.get,reverse=True):
        if q in rf:rf.update(net[q][0])
    fits=[]
    for q in sorted(net,key=lambda k:(-d[k],k)):
        if q not in rf or d[q]<=1:continue
        c=m.sensitivity(net,y,q)
        pool=sorted((r for r in v if d[r]<d[q] and r not in aliases),key=lambda r:(d[r],r))
        found=set()
        def walk(skip):
            alt=refit(m.b,v[q],c,[r for r in pool if r not in skip],v,300)
            if not alt:return
            pins=tuple(sorted(alt[0]))
            if pins in found:return
            found.add(pins)
            if set(pins)!=set(net[q][0]) and max(d[r] for r in pins)+1<d[q]:
                tmp=net.copy()
                tmp[q]=alt
                try:tmp=m.prune(tmp)
                except AssertionError:return
                score=(len(tmp),max(d[r] for r in pins)+1-d[q],
                       sum(d[r] for r in pins)-sum(d[r] for r in net[q][0]),q)
                fits.append((score,tmp))
            if len(skip)<2:
                for r in alt[0]:walk(skip|{r})
        walk(set())
    return sorted(fits,key=lambda s:s[0])


def rf_alternatives(m,net):
    seen=set()
    for j,(score,tmp) in enumerate(rf_candidates(m,net)):
        if score[-1] in seen:continue
        seen.add(score[-1])
        print('rf',j,score,tmp[score[-1]])
        store('build/d6rf'+str(j)+'.json',tmp)


if __name__=='__main__':
    m=Cut('mapped','joint')
    base,more=read('d6'),read('d6more')
    # Isolate the n142/n147 pair from the n207 and o56 merge.
    partial=more.copy()
    for q in ['murax/system_cpu/c4_new_n206','murax/system_cpu/c4_new_n207','o56']:
        partial[q]=base[q]
    m.evaluate(partial)
    store('build/d6a.json',partial)
    for name,z in [('d6',base),('d6a',partial),('d6more',more)]:share(m,name,z)
    final=search(m,read('d6morex'),2,15,400)
    assert len(final)==137 and final['o39']==[['o42'],2]
    store('build/d6f.json',final)
    rf_alternatives(m,final)
