"""Exhaust each D2 cell independently and check the six measured designs."""
import csv
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'script/asic'))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'script/fpga'))
from c4_boolean import convert, module
from c4_boolean_report import collect
from rvc_care import env
from d6_area import adapt


def check_cells(root):
    raw = (root/'unified/D2/MuraxJtag.v').read_text()
    out = root/'unified/Bool'
    rtl, nodes = convert(raw)
    assert rtl == (out/'MuraxJtag.v').read_text()
    assert module(raw, nodes, 'C4Fields', 'assignment', False) == (out/'decoder.v').read_text()
    assert 'LUT' not in (out/'decoder.v').read_text()
    for log in ['phase.log', 'consumer/compare.log']:
        assert 'no model found: SUCCESS' in (out/log).read_text()
    # Independently drive all combinations, including locally unreachable rows.
    tb = ['module tb;', 'reg [3:0] p;', 'integer n;']
    cases = []
    dropped = []
    for w, data in nodes.items():
        stmt = data['assignment']
        assert rtl.count(stmt) == 1
        rtl = rtl.replace(stmt, data['original'])
        expr = stmt.split(' = ')[1]
        pins = data['pins']
        for i, q in enumerate(pins):
            pattern = re.escape(q)+r'(?!\w)'
            expr, found = re.subn(pattern, f'p[{i}]', expr)
            if not found:
                dropped.append((w, q))
        tb.append(f'wire {w} = {expr}')
        width = 1 << len(pins)
        cases.append(f"""for (n=0;n<{width};n=n+1) begin
          p=n; #1;
          if ({w} !== (({width}'h{data['init']:x} >> n) & 1)) $fatal(1,"{w} %d",n);
        end""")
    assert rtl == raw and len(nodes) == 116
    assert len(dropped) == 3 and all('FazyFetch_firstHalf' in q for _, q in dropped)
    print('Inactive LUT pins', dropped)
    tb += ['initial begin', *cases, '$display("PASS all local rows"); end', 'endmodule']
    with tempfile.TemporaryDirectory(dir=root) as temp:
        p = Path(temp)
        (p/'local.v').write_text('\n'.join(tb))
        subprocess.run(['iverilog','-g2012','-s','tb','-o','local.vvp','local.v'], cwd=p, env=env(), check=True)
        res = subprocess.check_output(['vvp','local.vvp'], cwd=p, env=env(), text=True)
        assert 'PASS all local rows' in res
    print('PASS', sum(1 << len(d['pins']) for d in nodes.values()), 'local combinations')
    for wrong in [raw.replace('.I0(', '.I9('), (root/'unified/A/MuraxJtag.v').read_text()]:
        try:
            convert(wrong)
        except ValueError:
            continue
        raise AssertionError('Unsupported input accepted')


def check_rf(root):
    for path in (root/'asic_v614_rvc_d6_soc', root/'G/runs/d6'):
        text = (path/'D6.v').read_text()
        assert adapt(text) == (path/'nangate45/d6_asic.v').read_text()
    for bad in ['[19:16]', '[15:19]', '[20:15]']:
        altered = text.replace('memory_INSTRUCTION [19:15]', 'memory_INSTRUCTION '+bad)
        assert altered != text
        try:
            adapt(altered)
        except ValueError as e:
            assert 'RF index width' in str(e)
        else:
            raise AssertionError('Accepted wrong width or direction')
    print('PASS scalar and vector RF adapters and negative controls')


def check_report(root):
    with Path('docs/asic_reports/asic_v6.1.4_bdd.csv').open() as f:
        previous = {r['name']:r for r in csv.DictReader(f)}
    rows = {r['name']:r for r in collect(root)}
    for key in ['A', 'G', 'D6']:
        for field, v in previous[key].items():
            if field == 'sha256' and key == 'D6':
                # The post-route D6 carries a new creation timestamp.
                src = (root/'asic_v614_rvc_d6_soc/D6.v').read_text()
                normalized = re.sub(r'^//Created Time:.*', '', src, flags=re.M).encode()
                assert hashlib.sha256(normalized).hexdigest() == (
                    'e545c8672f1385fd45c443541318df3dccb38a7ee5540ca8cb08f13daf6c3556')
                continue
            assert str(rows[key][field]) == v, (key, field, rows[key][field], v)
    for row in rows.values():
        assert row['audit'] == 'pass'
        assert [row[k] for k in 'cpu_ff ff cpu_alu alu cpu_ram ram cpu_dsp dsp'.split()] == [50,178,32,67,2,8,0,0]
    print('PASS six builds, reference statistics and firmware results')


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Enable assertions')
    check_cells(Path('build'))
    if '--cells-only' not in sys.argv:
        check_rf(Path('build'))
        check_report(Path('build'))
