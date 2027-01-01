"""Reproject the complete downstream relation around c20 for the PC13 RVC build."""
import argparse
import json
import shutil

from auto_c_fields import unpack
from auto_d_cut import operands
from dc8_domain import domain
from joint8 import ROOT, U, context
from rtl_d_mapped import aliases
from phase_mapped import observe
from rtl_d_care import project, yosys
from rtl_d_check import prove_mask, Diagram
from word_proof import logic

REF = U/'D2'
RUNS = ROOT/'D2/runs'
WORK = ROOT/'dc8fast'


def build(key, *, center=None, profile=None):
    if center is None:
        m, _, _ = context('D2')
        seed = json.loads((RUNS/'c20.json').read_text())
        view = RUNS/'c20/audit'
    else:
        m, seed, view = center
    out = WORK/key
    observe(REF, out, True, len(m.o), rf_effects=True)
    (out/'names.json').write_text(json.dumps(m.o))
    raw = (out/'mapped.v').read_text()
    src = raw.replace('wire ex=!rsp &&', 'wire ex=')
    if profile is not None:
        src = profile(src,out)
    elif key != 'A':
        src = domain(src, key, out)
    (out/'proof.v').write_text(src)
    # Recenter on the actual candidate outputs. 'proof.v' still compares to D2.
    orig, _ = logic(REF, 'orig', m.o)
    shared = aliases(m,seed)
    alt, _ = logic(view, 'alt', [shared.get(w,w) for w in m.o])
    header, body = src.split('    wire [15:0] h=', 1)
    src = header + """
    wire [56:0] ref_y, trial_y;
    orig a(banks,half,ref_y);
    alt b(banks,half,trial_y);
    wire [56:0] delta = ref_y ^ trial_y ^ flips;
    wire [15:0] h=""" + body.replace('flips[','delta[') + orig + alt
    (out/'mapped.v').write_text(src)
    yosys(out,'read_verilog mapped.v; hierarchy -top check; proc; flatten; opt; clean; check -assert; '
          'write_smt2 -stbv mapped.smt2; techmap; opt; aigmap; write_json graph.json','prep.log')
    return out


def compute(key, order=None):
    out = WORK/key
    if key in ('D','E'):
        out.mkdir(parents=True,exist_ok=True)
        for f in ('names.json','leaves.json','graph.json','proof.v','mapped.smt2','mapped.v','single.json'):
            shutil.copyfile(WORK/'C'/f,out/f)
    elif not (out/'graph.json').is_file():
        build(key)
    fields = json.loads((U/'fields/functions.json').read_text())

    def imm(b):
        f = unpack(b,fields)
        return f[33:38]+f[25:32]+[f[31]]*20

    from dc8_engine import Engine
    project(out,'joint' if (out/'single.json').is_file() else 'single,joint',imm,operands(REF,out),order=order,engine=Engine)
    graph = json.loads((out/'graph.json').read_text())['modules']['check']
    for kind in ('single','joint'):
        b = Diagram()
        roots = unpack(b,json.loads((out/(kind+'.json')).read_text()),'care')
        prove_mask(out,b,57,len(graph['ports']['other']['bits']),kind,roots)
    print('proved',key,flush=True)


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Enable assertions')
    parser = argparse.ArgumentParser()
    parser.add_argument('stage',choices=list('ABCDE'))
    args = parser.parse_args()
    stage = args.stage
    order = None
    if stage == 'D':
        order = list(reversed(range(57)))
    if stage == 'E':
        from dc8_search import priority
        order = priority()
    compute(stage, order)
