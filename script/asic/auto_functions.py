"""Canonical post-swap truth functions and an independent RTL miter."""
from functools import lru_cache
from auto_decode import run, dump, DEC, json, hashlib
from word_net import Diagram


def truth(out):
    run(out,'functions',f'read_verilog -defer +/gowin/cells_sim.v; read_verilog cpu.v; '
        f'hierarchy -check -top {DEC}; proc; flatten; opt; techmap; opt; aigmap; '
        'opt_clean; check -assert; write_json aig.json')
    m=json.loads((out/'aig.json').read_text())['modules'][DEC]
    p=m['ports']
    b=Diagram()
    known={'0':0,'1':1,p['half']['bits'][0]:0}
    known.update({w:b.node(i,0,1) for i,w in enumerate(p['banks']['bits'])})
    drv={}
    for c in m['cells'].values():
        if c['type']=='$scopeinfo':continue
        if c['type'] not in ('$_NOT_','$_AND_'):raise ValueError(c['type'])
        v=c['connections']
        drv[v['Y'][0]]=(8 if 'B' in v else 1, v['A']+v.get('B',[]))

    @lru_cache(None)
    def fn(w):
        if w in known:return known[w]
        t,args=drv[w]
        return b.lut(t,tuple(map(fn,args)))

    nodes=[None,None]
    ids={0:0,1:1}
    hashes=['0','1']
    def pack(k):
        if k not in ids:
            i,l,h=b.nodes[k]
            l,h=pack(l),pack(h)
            ids[k]=len(nodes)
            nodes.append([i,l,h])
            hashes.append(hashlib.sha256(f'{i}/{hashes[l]}/{hashes[h]}'.encode()).hexdigest())
        return ids[k]
    roots=[pack(fn(w)) for w in p['decoded']['bits']]
    dump(out/'functions.json',dict(nodes=nodes,roots=roots,signatures=[hashes[k] for k in roots]))
    n=len(roots)
    # Do not assume bank symmetry, or that adjacent instruction data is
    # irrelevant for a short instruction. Prove both properties for all words.
    text=f"""module compare(input [31:0] banks,input half,output bad);
 wire [31:0] word=half ? {{banks[15:0],banks[31:16]}} : banks;
 wire [31:0] x={{(&word[1:0] ? word[31:16] : 16'b0),word[15:0]}};
 wire [{n-1}:0] actual;
 {DEC} ref0(.banks(banks),.half(half),.decoded(actual));
 wire [{len(nodes)-1}:0] f;
 assign f[1:0]=2'b10;
"""
    for k,(i,l,h) in enumerate(nodes[2:],2):
        text+=f' assign f[{k}]=x[{i}] ? f[{h}] : f[{l}];\n'
    text+=" assign bad=actual!={"+','.join(f'f[{k}]' for k in roots[::-1])+"};\nendmodule\n"
    (out/'functions.v').write_text(text)
    run(out,'verify_functions','read_verilog -defer +/gowin/cells_sim.v; read_verilog cpu.v functions.v; '
        'hierarchy -check -top compare; proc; flatten; opt; check -assert; sat -verify -prove bad 0')
    print('Truth functions',n,'distinct',len(set(roots)),'BDD nodes',len(nodes)-2,flush=True)
