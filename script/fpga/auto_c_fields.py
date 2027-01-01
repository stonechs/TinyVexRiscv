"""C4. Bind a reusable LUT4 dictionary to functions from A, before mapping."""
import json, re
from pathlib import Path
from auto_decode import DEC, TOP, dump, run, discover, split
from auto_functions import truth
from word_net import Diagram
from word_map import parse
from symbol_care import count
from rtl_c_lut import shrink
from care_ports import line
from rvc_dc import FIELD
from functools import lru_cache


def extract(ab, out):
    out.mkdir(parents=True)
    m = json.loads((ab/'graph.json').read_text())['modules'][TOP]
    inside, _, _, _ = discover(m)
    fields = ['execute_INSTRUCTION', 'execute_SHORT_INST', 'execute_FazySrc_lowImm']
    vectors = [m['netnames'][k]['bits'] for k in fields]
    if list(map(len,vectors)) != [32,1,5]:
        raise ValueError('Unsupported field interface')
    roots = sum(vectors, [])
    dec = split(m, inside, roots)[DEC]
    dump(out/'fields.json', {'modules':{DEC:dec}})
    run(out,'emit',f'read_verilog -lib +/gowin/cells_sim.v; read_json fields.json; '
        f'hierarchy -check -top {DEC}; check -assert; write_verilog -noattr cpu.v')
    truth(out)
    return m, json.loads((out/'functions.json').read_text())


def unpack(b, obj, key='roots'):
    ids=[0,1]
    for i,l,h in obj['nodes'][2:]:
        ids.append(b.node(i,ids[l],ids[h]))
    return [ids[k] for k in obj[key]]


def inputs(t, m):
    # The Scala C2 profile names both operands of the decompressor.
    # Older profiles expose the gated word through an execute-stage alias.
    nets = m['netnames']
    if 'FazyFetch_nativeWord' in nets:
        low,high='FazyFetch_firstHalf','FazyFetch_nativeWord'
        if [len(nets[k]['bits']) for k in (low,high)] != [16,32]:
            raise ValueError('Unexpected decompressor inputs')
        return low,high
    high = line(t,'execute_NATIVE')
    low, = [k for k in re.findall(r'\b\w+\b',line(t,high))
            if k in nets and len(set(nets[k]['bits']))==16 and len(nets[k]['bits'])==16]
    if nets[high]['bits'] != nets['execute_NATIVE']['bits']:
        raise ValueError('Unrecognized native word')
    return low,high


def bind(out, fields):
    # These are local keys of the checked-in BLIF template, never HDL
    # indices. Rebuild all output bindings from the current truth functions.
    net=parse(Path(__file__).with_name('rtl_c_seed.blif'))
    net['zero']=(['b0','b12','b13','o61'],43695)
    net['new_n256']=(['o69','o64','b14','b0'],17440)
    net['new_n161']=(['b15','o2','new_n198','b0'],45100)
    b=Diagram()
    x=[b.node(i,0,1) for i in range(32)]
    native=b.lut(8,tuple(x[:2]))
    src={f'b{i}':v if i<16 else b.lut(8,(v,native)) for i,v in enumerate(x)}

    @lru_cache(None)
    def fn(w):
        if w in src:
            return src[w]
        pins,table=net[w]
        return b.lut(table,tuple(map(fn,pins)))

    library={fn(w):w for w in net}
    library.update({b.lut(1,(fn(w),)):'~'+w for w in net})
    bindings=[]
    for pos,v in enumerate(unpack(b,fields)):
        if v in library:
            candidate=v
        else:
            # Hypothesis only. The independent whole-consumer proof must
            # accept every difference together before the result can be used.
            candidate=min(library,key=lambda y:count(b,b.lut(6,(v,y))))
        bindings.append(dict(index=pos,source=library[candidate],
                             different_words=count(b,b.lut(6,(v,candidate)))))
    dump(out/'bindings.json',bindings)
    names=[r['source'] for r in bindings]
    if names[0]!=names[1] or len(set(names))!=37:
        raise ValueError('Unsupported field aliases')
    roots={FIELD:names[:32],'execute_SHORT_INST':names[32:33],'execute_FazySrc_lowImm':names[33:]}
    return shrink(net,roots),roots


def declare_first(rtl):
    # Keep primitive order, but declare every LUT signal before its earliest
    # potential use. Icarus rejects an assignment to a later-declared wire.
    wires=re.findall(r'^  wire c4_\w+;\n',rtl,re.M)
    if not wires:
        return rtl
    rtl=re.sub(r'^  wire c4_\w+;\n','',rtl,flags=re.M)
    pos=min(rtl.index('  assign '+k+' = ') for k in
            (FIELD,'execute_SHORT_INST','execute_FazySrc_lowImm'))
    return rtl[:pos]+''.join(wires)+rtl[pos:]
