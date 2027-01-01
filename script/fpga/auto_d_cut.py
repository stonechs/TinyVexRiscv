"""Bind a mapped D2 decoder to its post-swap inputs by Boolean function."""
from functools import lru_cache
import json
import hashlib
import shutil

from rtl_d_care import prepare, project, cone
from state6_timing import BASE, STATE, CPU, bits
from rtl_d_check import check, prove_mask, Diagram


def operands(ref, out):
    # These words guide witness selection only. Their order cannot relax a
    # mask: projection and the independent recheck both use the full model.
    v, _, _, _ = cone(ref)
    leaves = json.loads((out/'leaves.json').read_text())
    buses = [list(reversed(list(bits(p['DO'])))) for k,p in v.cells.values() if k=='SDPB']
    acc = [p['Q'] for n,(k,p) in v.cells.items() if k.startswith('DFF')
           and n.startswith(CPU) and not n.startswith((BASE, STATE))]
    buses.append(acc[::-1])
    if [len(w) for w in buses] != [32, 32, 32]:
        raise ValueError('Expected two RF ports and the 32-bit accumulator')
    return [[int(leaves[w][6:-1]) for w in bus] for bus in buses]


def analyze(ref, out, cache=None, *, seed=None, witness_limit=None):
    # The immediate only accelerates witness generalization. Derive it from
    # this run's post-swap BDD, never from physical LUT or net identifiers.
    from auto_c_fields import unpack
    fields=json.loads((ref.parent/'fields/functions.json').read_text())
    def immediate(b):
        f=unpack(b,fields)
        return f[33:38]+f[25:32]+[f[31]]*20
    prepare('mapped',out,ref)
    ports=json.loads((out/'graph.json').read_text())['modules']['check']['ports']
    width,other=len(ports['flips']['bits']),len(ports['other']['bits'])
    if seed and hashlib.sha256((out/'mapped.v').read_text().encode()).hexdigest()==seed['sha256']:
        # Output order is encoded by the flip indices in the fresh observer.
        # Never trust a stored don't-care without rechecking its whole vector.
        b=Diagram()
        prove_mask(out,b,width,other,'joint',unpack(b,seed,'care'))
        names=json.loads((out/'names.json').read_text())
        (out/'joint.json').write_text(json.dumps(dict(seed,names=names)))
        print('D6 joint mask proved against current consumer model',flush=True)
        return
    if cache is None:
        project(out,'single,joint',immediate,operands(ref,out),witness_limit=witness_limit)
    else:
        for name in ('mapped.v','names.json','leaves.json','mapped.smt2'):
            if (out/name).read_bytes()!=(cache/name).read_bytes():
                raise ValueError('Incompatible care cache: '+name)
        for name in ('single.json','single.csv','joint.json','joint.csv'):
            shutil.copyfile(cache/name,out/name)
    check('mapped',width,other,out=out)


def bind(m):
    # Every candidate must agree for both physical halfword positions.
    # A normalized upper bit is zero for all three compressed quadrants.
    banks={f'system_instructionRam_io_loaderRead[{i}]':i for i in range(32)}

    @lru_cache(None)
    def fn(w,h):
        if w==m.pc:return h
        if w in ('GND','VCC'):return int(w=='VCC')
        if w in banks:return m.x[banks[w]^(16*h)]
        _,pins,t=m.v.logic[w]
        return m.b.lut(t,tuple(fn(q,h) for q in pins))

    wanted={value:key for key,value in m.inputs.items()}
    m.keys={w:wanted[fn(w,0)] for w in m.g if fn(w,0) in wanted and fn(w,1)==fn(w,0)}
    if len(m.keys)!=32 or set(m.keys.values())!=set(m.inputs):
        raise ValueError('Ambiguous or incomplete normalized word')
    m.unchanged=set()
    def mark(w):
        if w not in m.g or w in m.unchanged:return
        m.unchanged.add(w)
        for q in m.v.logic[w][1]:mark(q)
    for w in m.keys:mark(w)
    if m.unchanged.intersection(m.o):
        raise ValueError('Swap signal also drives an external consumer')
    m.net={}
    for w in sorted(set(m.g)-m.unchanged):
        _,pins,t=m.v.logic[w]
        if any(q not in m.keys and (q in m.unchanged or q not in m.g) for q in pins):
            raise ValueError('Decoder bypasses normalized inputs')
        m.net[w]=([m.keys.get(q,q) for q in pins],t)
    for w in m.o:
        if fn(w,0)!=fn(w,1):raise ValueError('Output depends on physical bank order')
