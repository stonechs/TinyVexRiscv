"""Check isolated keep changes, routing/benchmark records and the D6 comparison."""
import csv
import json
from pathlib import Path
import re
import sys
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'script/asic'))
from c4_boolean_test import check_cells
from c4_keep import ATTR, Sweep, mark
from c4_keep_report import collect
from c4_keep_search import score


def check_selectors(s):
    for text, selected in [('  wire c4_x;\n'*2, 'c4_x'), (s.text, 'c4_missing'),
                           (mark(s.text, s.fields), 'c4_o1')]:
        try:
            mark(text, {selected})
        except ValueError:
            continue
        raise AssertionError('Unsafe selector accepted')
    assert [len(g) for g in s.groups.values()] == [116, 79, 19, 31]
    assert s.groups['C'] == {q for q in s.inner if sum(
        q in node['pins'] for node in s.nodes.values()) >= 4}
    assert s.groups['D'] <= s.inner
    history = json.loads((s.root/'keep_search.json').read_text())
    seen = {}
    for step in [dict(tried=list('ABCD')), *history]:
        for name in step['tried']:
            folder = s.u/name
            row = json.loads((folder/'keep.json').read_text())
            chosen = frozenset(row['kept'])
            assert chosen and chosen not in seen and len(chosen) == row['keep']
            assert not chosen.intersection(row['unmatched'])
            seen[chosen] = row
            for file, base in [('decoder.v', s.decoder), ('MuraxJtag.v', s.text)]:
                text = (folder/file).read_text()
                assert text.count(ATTR) == len(chosen) and text.replace(ATTR, '') == base
            assert (folder/'compare.v').read_bytes() == (s.base/'compare.v').read_bytes()
            assert 'no model found: SUCCESS' in (folder/'phase.log').read_text()
        if 'best' in step:
            assert min(seen.values(), key=score)['name'] == step['best']
    # The last low-immediate bit is still implemented by the same LUT.
    def normalized(k):
        text = (s.u/k/'impl/pnr/MuraxV4.vo').read_text()
        text = re.sub(r'^//Created Time:.*', '', text, flags=re.M)
        return re.sub(r'(/c4_o40_s)\d+ ', r'\1 ', text)
    assert normalized('E10') == normalized('E43')
    print('PASS selectors, negative controls, duplicate detection and ranking', len(seen))


def check_results(root):
    table = Path('docs/asic_reports/asic_v6.1.4_keep.csv')
    with table.open() as f:
        recorded = list(csv.DictReader(f))
    posts = [r['name'].split('_')[0] for r in recorded if r['name'].endswith('_d6')]
    rows, winner = collect(root, posts)
    assert list(rows) == [r['name'] for r in recorded]
    for r in recorded:
        for k, v in rows[r['name']].items():
            assert r[k] == str(v), (r['name'], k)
        assert int(r['pure']) - 170 == int(r['delta_d6'])
        for p in ['cpu_', '']:
            total = sum(int(r[p+k]) for k in ['lut', 'alu', 'mux'])
            assert int(r[(p or 'soc_')+'sum']) == total
    assert rows['D6']['pure'] == 170 and rows['Bool']['pure'] == 218
    assert rows[winner]['audit'] == 'pass'
    with ZipFile(root/'AsicNano-V6.1.4-Keep.zip') as z:
        assert z.testzip() is None and z.read(table.name) == table.read_bytes()
        assert z.read(winner+'/MuraxJtag.v') == (root/'unified'/winner/'MuraxJtag.v').read_bytes()
    print('PASS table, control hashes, timing gates, simulations, GE and archive', winner)


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Enable assertions')
    root = Path('build')
    check_cells(root)
    check_selectors(Sweep(root))
    if '--selectors-only' not in sys.argv:
        check_results(root)
