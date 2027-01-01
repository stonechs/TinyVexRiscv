"""Search legal LUT deletions on the full c20 bank cut under projected masks."""
import argparse
import json

from auto_c_fields import unpack
from dc8_care import RUNS, WORK
from joint8 import context, save, metrics
from rtl_d_mapped import aliases
from symbol_fit import refit
from symbol_care import count


def setup(stage, kind='joint'):
    m, _, _ = context('D2')
    start = json.loads((RUNS/'c20.json').read_text())
    m.y = m.evaluate(start)[2]
    obj = json.loads((WORK/stage/(kind+'.json')).read_text())
    assert obj['names'] == m.o
    m.care = unpack(m.b, obj, 'care')
    m.dc = [m.b.lut(1,(q,)) for q in m.care]
    return m, start


def rank(m, net):
    _, d, _ = m.evaluate(net)
    rf = [d[f'o{i}'] for i in m.rf]
    return (len(net)-len(aliases(m,net)),max(rf),sum(rf),sum(d[w] for w in m.outputs),
            sum(len(a) for a,t in net.values()))


def drivers(m, net):
    return {m.names[k] for k in aliases(m,net)}


def compatible(m, net, score):
    try:
        trial = m.prune(net)
        omit = drivers(m,trial)
        if any(omit.intersection(p) for p,_ in trial.values()):
            return
        new = rank(m,trial)
        if new[1]<=8 and new < score:
            return new,trial
    except AssertionError:
        # Modified fanout may violate a joint constraint or bank independence.
        return


def remove(m, net, direction=1, limit=80):
    """Resubstitute all fanouts together, re-evaluating ODCs after each gain."""
    outputs = set(m.outputs)
    b = m.b
    while True:
        score = rank(m,net)
        before = score[0]
        v,d,y = m.evaluate(net)
        order = sorted(net,key=lambda q:(sum(q in p for p,t in net.values()),direction*d[q],q))
        for w in order:
            omitted = drivers(m,net)
            if w not in net or w in omitted:
                continue
            loads = [k for k,(p,t) in net.items() if w in p]
            skip = {w}
            for q in sorted(net,key=d.get):
                if skip.intersection(net[q][0]):
                    skip.add(q)
            pool = [r for r in v if r not in skip and r not in omitted]
            trial = None
            if w in outputs:
                if any(q in omitted for q in loads):
                    continue
                c = m.sensitivity(net,y,w)
                for a in m.outputs:
                    if a not in pool or any(a in net[q][0] for q in loads):
                        continue
                    if b.lut(8,(c,b.lut(6,(v[w],v[a])))):
                        continue
                    sub = {**net,w:([a],2)}
                    for q in loads:
                        p,t = sub[q]
                        sub[q] = ([a if r==w else r for r in p],t)
                    trial = compatible(m,sub,score)
                    if trial:
                        break
            else:
                sub = net.copy()
                del sub[w]
                for q in loads:
                    pins = set(net[w][0])|set(net[q][0])
                    c = m.sensitivity(net,y,q)
                    choices = sorted((r for r in pool if d[r]<d[q]+(1 if direction>0 else 3)),
                                     key=lambda r:(r not in pins,d[r],r) if direction>0 else
                                     (r not in outputs,d[r],r not in pins,r))
                    alt = refit(b,v[q],c,choices,v,limit)
                    if not alt:
                        break
                    sub[q] = alt
                else:
                    trial = compatible(m,sub,score)
            if trial:
                score,net = trial
                v,d,y = m.evaluate(net)
                print('delete',w,score,flush=True)
            if b.lut.cache_info().currsize>300000:
                b.lut.cache_clear()
        if score[0]==before:
            break
    return net


def run(stage):
    m, start = setup(stage)
    print(stage,'dc',sum(count(m.b,x) for x in m.dc),'RF',[count(m.b,m.dc[i]) for i in m.rf],flush=True)
    out = remove(m,start)
    print(stage,rank(m,out),flush=True)
    save(m,out,'dc'+stage,'D2',mask=stage)


def priority():
    """Score independent output freedoms by realizable local savings before joint allocation."""
    m,net = setup('C','single')
    v,d,y = m.evaluate(net)
    omitted = drivers(m,net)
    scores = []
    for i,w in enumerate(m.outputs):
        # Keep every other external output exact while estimating this opportunity.
        old = m.care
        m.care = [1]*len(old)
        m.care[i] = old[i]
        skip = {w}
        for q in sorted(net,key=d.get):
            if skip.intersection(net[q][0]):
                skip.add(q)
        pool = [q for q in v if q not in skip|omitted and d[q]<d[w]+1]
        pool.sort(key=lambda q:(q not in m.outputs,d[q],q))
        savings = 0
        pins = 0
        for avoid in [None,*net[w][0]]:
            alt = refit(m.b,v[w],m.sensitivity(net,y,w),[r for r in pool if r!=avoid],v,120)
            if alt is None:
                continue
            trial = compatible(m,{**net,w:alt},rank(m,net))
            if trial:
                savings = max(savings,rank(m,net)[0]-trial[0][0])
                pins = max(pins,len(net[w][0])-len(alt[0]))
        peers = sum(not m.b.lut(8,(old[i],m.b.lut(6,(v[w],v[q]))))
                    for q in pool if q in m.outputs)
        scores.append((savings,peers,pins,d[w],i))
        m.care = old
    print('opportunities',sorted(scores,reverse=True),flush=True)
    return [s[-1] for s in sorted(scores,reverse=True)]


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Enable assertions')
    p = argparse.ArgumentParser()
    p.add_argument('stage')
    run(p.parse_args().stage)
