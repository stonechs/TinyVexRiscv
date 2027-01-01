"""Replace only the 116 C4/D2 field LUTs with one Boolean assignment per node."""
import argparse
from collections import Counter
from functools import lru_cache
import hashlib
from pathlib import Path
import re

from auto_decode import dump, run
from auto_d import validate_d2
from auto_c_care import instrument
from care_ports import line
from rvc_dc import FIELD

CELL = re.compile(r"^  LUT([1-4]) #\(\.INIT\((\d+)'h([0-9a-fA-F]+)\)\) "
                  r"c4m_(\w+) \(\.F\((c4_\w+)\),([^)\n]+\).*?)\);$", re.M)
FIELDS = (FIELD, 'execute_SHORT_INST', 'execute_FazySrc_lowImm')


@lru_cache(None)
def expression(names, table):
    """Try every Shannon split locally. Collapse constants and complementary cofactors."""
    n = len(names)
    full = (1 << (1 << n)) - 1
    if table in (0, full):
        return 0, "1'b1" if table else "1'b0"
    if n == 1:
        return 0, names[0] if table == 2 else '~'+names[0]
    options = []
    mask = (1 << (1 << (n-1))) - 1
    for j, pin in enumerate(names):
        rest = names[:j]+names[j+1:]
        def cofactor(bit):
            return sum(((table >> k) & 1) << i for i, k in enumerate(
                k for k in range(1 << n) if (k >> j) & 1 == bit))
        lo, hi = cofactor(0), cofactor(1)
        a, x = expression(rest, lo)
        b, y = expression(rest, hi)
        if lo == hi:
            options.append((a, x))
        elif lo == 0:
            options.append((b+1, f'({pin} & {y})'))
        elif hi == 0:
            options.append((a+1, f'(~{pin} & {x})'))
        elif lo == mask:
            options.append((b+1, f'(~{pin} | {y})'))
        elif hi == mask:
            options.append((a+1, f'({pin} | {x})'))
        elif lo ^ hi == mask:
            options.append((a+1, f'({pin} ^ {x})'))
        else:
            options.append((a+b+3, f'({pin} ? {y} : {x})'))
    return min(options, key=lambda x: (x[0], len(x[1])))


def convert(src):
    nodes = {}
    def replace(match):
        count, width, init, name, wire, ports = match.groups()
        n = int(count)
        table = int(init, 16)
        args = tuple(re.findall(r'\.I\d\(([\w\[\]]+)\)', ports))
        if (int(width) != (1 << n) or table >= 1 << (1 << n) or wire in nodes
                or wire != 'c4_'+name or len(args) != n
                or ports != ','.join(f'.I{i}({p})' for i, p in enumerate(args))):
            raise ValueError('Unexpected C4 cell '+name)
        _, expr = expression(args, table)
        stmt = f'  assign {wire} = {expr};'
        nodes[wire] = dict(pins=args, init=table, original=match[0], assignment=stmt)
        return stmt
    converted = CELL.sub(replace, src)
    histogram = Counter(len(d['pins']) for d in nodes.values())
    if histogram != {2: 10, 3: 11, 4: 95} or ' c4m_' in converted:
        raise ValueError(f'Expected C4 after D2 (116 LUTs), got {histogram}')
    if any(line(src, k) != line(converted, k) for k in FIELDS):
        raise ValueError('Field boundary changed')
    return converted, nodes


def module(src, nodes, name, form, probe):
    head = (f'module {name}(input [15:0] FazyFetch_firstHalf, input [31:16] FazyFetch_nativeWord, '
            'output [31:0] inst, output is_short, output [4:0] low_imm')
    if probe:
        head += f', output [{len(nodes)-1}:0] trace'
    body = [head+');', *[f'  wire {w};' for w in nodes]]
    body += [node[form] for node in nodes.values()]
    body += [f'  assign {out} = {line(src,k)};' for out,k in zip(('inst','is_short','low_imm'),FIELDS)]
    if probe:
        body.append('  assign trace = {'+','.join(nodes)+'};')
    return '\n'.join(body+['endmodule',''])


def prove(src, nodes, out):
    # No assumptions even on the gated high word. Check all internal wires too.
    width = len(nodes)+38
    miter = module(src, nodes, 'gold', 'original', True)
    miter += module(src, nodes, 'candidate', 'assignment', True)
    miter += f"""
module compare(input [31:0] word,output fail);
wire [{width-1}:0] a,b;
gold g(word[15:0],word[31:16],a[31:0],a[32],a[37:33],a[{width-1}:38]);
candidate c(word[15:0],word[31:16],b[31:0],b[32],b[37:33],b[{width-1}:38]);
assign fail = |(a^b);
endmodule
"""
    (out/'compare.v').write_text(miter)
    run(out, 'phase', 'read_verilog -defer +/gowin/cells_sim.v; read_verilog compare.v; '
        'hierarchy -check -top compare; proc; flatten; opt; check -assert; '
        'sat -verify -prove fail 0 -show word')
    assert 'no model found: SUCCESS' in (out/'phase.log').read_text()


def generate(raw, ref, out):
    validate_d2(ref)
    out.mkdir(parents=True)
    src = (ref/'MuraxJtag.v').read_text()
    instrument(out/'consumer', src, raw, (raw/'MuraxJtag.v').read_text())
    converted, nodes = convert(src)
    prove(src, nodes, out)
    (out/'decoder.v').write_text(module(src, nodes, 'C4Fields', 'assignment', False))
    dest = out/'MuraxJtag.v'
    dest.write_text(converted)
    dump(out/'boolean.json', dict(source=hashlib.sha256((ref/'MuraxJtag.v').read_bytes()).hexdigest(),
                                  sha256=hashlib.sha256(dest.read_bytes()).hexdigest(), nodes=nodes))
    print('PASS: C2 consumer proof, 116 internal nodes and 38 field bits', flush=True)


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Enable assertions')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('raw', type=Path)
    parser.add_argument('d2', type=Path)
    parser.add_argument('out', type=Path)
    parser.add_argument('--route', action='store_true')
    args = parser.parse_args()
    generate(args.raw, args.d2, args.out)
    if args.route:
        from auto_c_route import route
        route(args.raw, args.out)
