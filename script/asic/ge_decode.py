"""ASIC decoder variants on the proven E masks, without a four-input cut."""
from functools import lru_cache
import json
import re
import shutil

from pathlib import Path
import sys

# Shared decoder proofs live with the FPGA implementation.
sys.path.append(str(Path(__file__).resolve().parents[1] / 'fpga'))
from dc8_search import setup
from dc8_care import WORK, ROOT, RUNS, REF
from rtl_d_mapped import aliases
from word_proof import logic, yosys

HEAD = """module AsicDecode(input [31:0] banks, input half, output [56:0] y);
wire [31:0] w = half ? {banks[15:0],banks[31:16]} : banks;
"""
BASE = ROOT/'B'


def boolean(m):
    b = m.b
    neg = lambda a:b.lut(1,(a,))
    both = lambda a,c:b.lut(8,(a,c))
    either = lambda a,c:b.lut(14,(a,c))
    return neg,both,either


def masks(m):
    # The mapped design already shares output 39 with output 42.
    assert m.y[39] == m.y[42]
    c = m.care.copy()
    c[39] = c[42] = m.b.lut(14,(c[39],c[42]))
    return c


def bdd_text(m, roots, prefix):
    lines = []
    @lru_cache(None)
    def render(q):
        if q<2:
            return "1'b"+str(q)
        i,lo,hi = m.b.nodes[q]
        assert i<32
        a,b = render(lo),render(hi)
        name = prefix+str(q)
        lines.append(f'wire {name} = w[{i}] ? {b} : {a};')
        return name
    names = [render(q) for q in roots]
    return '\n'.join(lines)+'\n',names


def explicit(m):
    ctrl,care = bdd_text(m,masks(m),'care')
    data,ys = bdd_text(m,m.y,'val')
    return HEAD+ctrl+data+'\n'.join(
        f"assign y[{i}] = {c} ? {a} : 1'bx;" for i,(c,a) in enumerate(zip(care,ys)))+'\nendmodule\n'


def cover_solver(m):
    # Interval ISOP. Mandatory low/high-only cubes come first, then cubes
    # shared by both cofactors. Return both the cover and its completion.
    b=m.b
    neg,both,either=boolean(m)

    @lru_cache(None)
    def solve(lo,hi):
        if lo==0:
            return (),0
        if hi==1:
            return ((),),1
        i=min(b.nodes[q][0] for q in (lo,hi))
        assert i<32
        def split(q):
            k,a,z=b.nodes[q]
            return (a,z) if i==k else (q,q)
        a,z=split(lo)
        c,d=split(hi)
        left,x=solve(both(a,neg(d)),c)
        right,y=solve(both(z,neg(c)),d)
        rest,r=solve(either(both(a,neg(x)),both(z,neg(y))),both(c,d))
        cubes=tuple((-(i+1),)+t for t in left)+tuple((i+1,)+t for t in right)+rest
        return cubes,b.node(i,either(x,r),either(y,r))
    return solve


def covers(m):
    solve=cover_solver(m)
    neg,both,either=boolean(m)
    options=[]
    for i,(v,c) in enumerate(zip(m.y,masks(m))):
        pairs=[]
        for inv in (False,True):
            y=neg(v) if inv else v
            cubes,r=solve(both(c,y),either(neg(c),y))
            result=neg(r) if inv else r
            assert both(c,m.b.lut(6,(result,v)))==0
            pairs.append((cubes,inv,result))
        options.append(pairs)
    return options


def lit(j):
    return ('~' if j<0 else '')+f'w[{abs(j)-1}]'


def sop(options):
    lines=[]
    for i,pairs in enumerate(options):
        cubes,inv,_=min(pairs,key=lambda t:sum(map(len,t[0]))+len(t[0]))
        terms=['('+' & '.join(map(lit,c))+')' if c else "1'b1" for c in cubes]
        expr=' | '.join(terms) or "1'b0"
        lines.append(f"assign y[{i}] = {'~' if inv else ''}({expr});")
    return HEAD+'\n'.join(lines)+'\nendmodule\n'


def assemble(m,decoder):
    # Only delete the 158 LUT instances of the pure cut. The whole new
    # decoder, including the former external takeByte LUT, is billed to CPU.
    source=(BASE/'D6.v').read_text()
    net=json.loads((RUNS/'dcShort.json').read_text())
    shared=aliases(m,net)
    assert shared=={m.o[39]:m.o[42]}
    names={m.g[m.o[int(q[1:])] if q in m.outputs else q].replace('/','__H__')
           for q in net if q!='o39'}
    assert len(names)==158
    def strip(hit):
        if hit[1] not in names:
            return hit[0]
        names.remove(hit[1])
        return ''
    source=re.sub(r'^LUT[1-4] \\?(\S+)\s+\([^;]+;\ndefparam \\?\1\s*\.INIT=[^;]+;\n',strip,source,flags=re.M)
    assert not names
    def name(w):
        return '\\'+re.sub(r'(\[\d+\])$',r' \1',w.replace('/','__H__'))+' '
    wires=['wire [56:0] asic_result;',
           'AsicDecode murax__H__system_cpu__H__decoder (.banks(system_instructionRam_io_loaderRead),'
           f'.half({name(m.pc)}),.y(asic_result));']
    wires.extend(f'assign {name(w)} = asic_result[{i}];' for i,w in enumerate(m.o) if w not in shared)
    assert source.count('endmodule')==1
    return source.replace('endmodule','\n'.join(wires)+'\nendmodule')+'\n'+decoder


def emit(m,key,decoder):
    out=ROOT/key
    out.mkdir(exist_ok=True,parents=True)
    (out/'decoder.v').write_text(decoder)
    (out/'D6.v').write_text(assemble(m,decoder))
    shutil.copyfile(BASE/'gw_jtag.v',out/'gw_jtag.v')
    return out


def prove(m,out):
    # Validate the actual, defined post-optimization implementation. Also
    # check the full consumer relation, independently of the E bit masks.
    yosys(out,'read_verilog decoder.v; hierarchy -top AsicDecode; proc; flatten; opt -full; '
          'techmap; opt -fast; check -assert; write_verilog -noattr concrete.v','concrete.log')
    rtl=(out/'concrete.v').read_text()
    assert not re.search(r"\d+'[bh][01x]*x",rtl)
    gold,_=logic(REF,'gold',m.o)
    body=(WORK/'E/proof.v').read_text()+gold+rtl+"""
module verify(input [31:0] banks,input half,input [411:0] other,
              input [5:0] phase,input rsp,output fail);
wire [56:0] a,b;
gold g(banks,half,a);
AsicDecode impl(banks,half,b);
wire bad;
check obs(.other(other),.flips(a^b),.banks(banks),.phase(phase),.rsp(rsp),.half(half),.bad(bad));
assign fail=bad || (b[39]^b[42]);
endmodule
"""
    (out/'proof.v').write_text(body)
    yosys(out,'read_verilog proof.v; hierarchy -top verify; proc; flatten; opt; check -assert; '
          'sat -verify -prove fail 0','sat.log')
    assert 'no model found: SUCCESS' in (out/'sat.log').read_text()


if __name__=='__main__':
    import sys
    if not __debug__:
        raise RuntimeError('Enable assertions')
    m,_=setup('E')
    for key in sys.argv[1:]:
        assert key in ('C0','C','D0','D')
        care=m.care
        if key=='D0':
            m.care=[1]*len(m.y)
        text=explicit(m) if key.startswith('C') else sop(covers(m))
        m.care=care
        if key=='C0':
            text=re.sub(r"care\d+ \? (val\d+) : 1'bx;",r"\1;",text)
            assert "1'bx" not in text
        print(key,len(text),flush=True)
        prove(m,emit(m,key,text))
