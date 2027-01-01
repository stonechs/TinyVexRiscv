"""Collect independently measured F/G runs. Only identical VOs may share scores."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import re
from zipfile import ZIP_DEFLATED, ZipFile

from phase_stats import PNR, stats
from state6_timing import Net


def digest(folder, routed):
    vo = (routed/PNR/'MuraxV4.vo').read_text()
    normal = re.sub(r'^//Created Time:.*', '', vo, flags=re.M)
    return hashlib.sha256(normal.encode()+(folder/'gw_jtag.v').read_bytes()).hexdigest()


def collect(root, simdirs):
    result = {}
    for d in simdirs:
        for name, tests in json.loads((d/'results.json').read_text()).items():
            data = result.setdefault(name, {})
            for key, value in tests.items():
                if data.setdefault(key, value) != value:
                    raise ValueError(f'Conflicting {key} for {name}')
    sources = {}
    rows = []
    for stem in ['reference', 'F', 'G']:
        group = root/stem
        with (group/'routed.csv').open() as f:
            routed = list(csv.DictReader(f))
        expected = ['d6'] if stem == 'reference' else [stem, 'control', 'd3', 'd4', 'd5', 'd6sat', 'd6wide', 'd6']
        assert [row['name'] for row in routed] == expected
        prev = None
        for r in routed:
            key = r['name']
            if stem == 'reference':
                name, d = 'D6', group
            elif key == stem:
                name, d = stem, root/'unified'/stem
            else:
                name, d = stem+'_'+key, group/'runs'/key
            view = d if name == stem else d/'audit'
            row = stats(view)
            assert list(r.values())[1:] == list(map(str, row[1:]))
            with (view/'data.csv').open() as f:
                cpu = int(next(csv.DictReader(f))['cpu_decoder'])
            r['name'] = name
            r['step_delta'] = '' if prev is None else int(r['pure'])-prev
            prev = int(r['pure'])
            r['vs_d6'] = prev-int(rows[0]['pure']) if rows else 0
            r['cpu_decode'] = cpu
            r['noncpu_decode'] = prev-cpu
            r['cpu_other'] = int(r['cpu_lut'])-cpu
            cells = Net((view/PNR/'MuraxV4.vo').read_text()).cells
            visible = sum(t.startswith('LUT') for t, _ in cells.values())
            r['noncpu_other'] = visible-prev-r['cpu_other']
            r['pnr_minus_vo_lut'] = int(r['lut'])-visible
            r['vo_jtag_sha256'] = digest(d, view)
            tests = result[name]
            assert 'fetches=100 x28 writes=48' in tests['routed_iram_tb']
            assert 'split fetches=27' in tests['routed_rvc_tb']
            if 'o3_coremark' in tests:
                assert tests['o3_coremark'] == dict(cycles=700598, elapsed=730287)
                assert tests['o3_dhrystone_100'] == dict(cycles=73826, elapsed=77449)
                sources[r['vo_jtag_sha256']] = name
            rows.append(r)
    for r in rows:
        src = sources[r['vo_jtag_sha256']]
        r['bench_source'] = src
        r['coremark_cycles'] = result[src]['o3_coremark']['cycles']
        r['dhrystone100_cycles'] = result[src]['o3_dhrystone_100']['cycles']
        r['coremark_at_fmax'] = f"{1e6*float(r['fmax'])/r['coremark_cycles']:.3f}"
        print(r['name'], r['pure'], r['cpu_lut'], r['lut'], r['coremark_at_fmax'], src)
    return rows, result


def archive(root, table, result):
    target = root/'AsicNano-V6.1.4-FG-LUT.zip'
    with ZipFile(target, 'w', ZIP_DEFLATED) as z:
        z.write(table, table.name)
        z.writestr('tests.json', json.dumps(result, indent=2))
        for k in 'FG':
            for name in ['decoder.v', 'MuraxJtag.v', 'stats.json', 'phase.log']:
                z.write(root/'unified'/k/name, k+'/source/'+name)
            for name in ['manifest.json', 'routed.csv', 'care/mapped.v', 'care/names.json',
                         'care/single.csv', 'care/joint.csv', 'care/single.json', 'care/joint.json']:
                z.write(root/k/name, k+'/'+name)
            for key in 'control d3 d4 d5 d6sat d6wide d6'.split():
                d = root/k/'runs'
                for suffix in ['.v', '.json', '_decoder.v']:
                    z.write(d/(key+suffix), k+'/runs/'+key+suffix)
                for name in ['export.log', 'sat.log']:
                    z.write(d/key/'audit'/name, k+'/runs/'+key+'/'+name)
        for name in ['D6.v', 'intermediate/d6_decoder.v', 'routed.csv']:
            z.write(root/'reference'/name, 'reference/'+name)
    with ZipFile(target) as z:
        assert z.testzip() is None
        print(target, len(z.namelist()), hashlib.sha256(target.read_bytes()).hexdigest())


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Enable assertions')
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('root', type=Path)
    p.add_argument('table', type=Path)
    p.add_argument('simdirs', type=Path, nargs='+')
    args = p.parse_args()
    rows, result = collect(args.root, args.simdirs)
    with args.table.open('w', newline='') as f:
        writer = csv.DictWriter(f, list(rows[0]), lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)
    archive(args.root, args.table, result)
