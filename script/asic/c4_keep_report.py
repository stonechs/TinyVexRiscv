"""Recount the routed keep sweep, check its references and export the measured table."""
import argparse
import csv
import hashlib
import re
import json
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

from c4_keep import Sweep, mark, ATTR
from c4_keep_search import score
from c4_boolean_report import matches
from phase_stats import HEADER, SDC, stats
from unified_report import digest, LIBRARIES
from word_net import Diagram


def checked(root, key, mapped):
    results = json.loads((root/f'check_{key}/results.json').read_text())[key]
    tests = ['routed_iram_tb', 'routed_rvc_tb']
    if not mapped:
        tests += ['rvc_iram_tb', 'rvc_wrap_tb']
    for test in tests:
        assert results[test].startswith('PASS ')
    for fw, cycles, elapsed in [('o3_coremark', 700598, 730287), ('o3_dhrystone_100', 73826, 77449)]:
        assert results[fw] == dict(cycles=cycles, elapsed=elapsed)
    return results


def inspect(s, key, base, mapped=False):
    view = base/'audit' if mapped else base
    rtl = base/('D6.v' if key == 'D6' else 'MuraxJtag.v')
    for name in [SDC, SDC.with_suffix('.cst')]:
        assert (view/name).read_text() == (s.base/name).read_text()
    assert digest(base/'build_gowin.tcl') == digest(s.base/'build_gowin.tcl')
    row = dict(zip(HEADER, stats(view), strict=True))
    row.update(matches(view, s.ref, s.nodes))
    Diagram.lut.cache_clear()
    row.update(name=key, sha256=digest(rtl))
    assert row['pure_rf'] == 10
    if not mapped and key not in ('Bool', 'D2'):
        saved = json.loads((base/'keep.json').read_text())
        for k, v in row.items():
            assert saved[k] == v, (key, k, saved[k], v)
        chosen = set(saved['kept'])
        if key in s.groups:
            assert chosen == s.groups[key]
        assert rtl.read_text() == mark(s.text, chosen)
        assert rtl.read_text().replace(ATTR, '') == s.text
        assert (base/'decoder.v').read_text() == mark(s.decoder, chosen)
        row.update(keep=len(chosen), keep_fields=len(chosen & s.fields))
    elif mapped and key != 'D6':
        ref = s.u/key.split('_')[0]
        parent = json.loads((ref/'keep.json').read_text())
        manifest = json.loads((base.parent.parent/'manifest.json').read_text())
        assert manifest['vo'] == digest(ref/'impl/pnr/MuraxV4.vo')
        assert manifest['d6']['luts'] == row['pure']
        assert 'no model found: SUCCESS' in (view/'export.log').read_text()
        row.update(keep=parent['keep'], keep_fields=len(s.fields.intersection(parent['kept'])))
    else:
        row.update(keep=0 if key == 'Bool' else '', keep_fields=0 if key == 'Bool' else '')
    return row


def collect(root, post):
    s = Sweep(root)
    with Path('docs/asic_reports/asic_v6.1.4_c4_boolean.csv').open() as f:
        controls = {r['name']: r for r in csv.DictReader(f) if r['name'] in ('D6', 'D2', 'Bool')}
    history = json.loads((root/'keep_search.json').read_text())
    winner = history[-1]['best']
    stages = list('ABCD') + [k for step in history for k in step['tried']]
    short = {}
    for n in (0, 1):
        group = json.loads((root/f'short{n}/results.json').read_text())
        assert not short.keys() & group.keys()
        short.update(group)
    rows = {}
    for k in ['D6', 'D2', 'Bool'] + stages + [name+'_d6' for name in post]:
        mapped = k == 'D6' or k.endswith('_d6')
        folder = root/'asic_v614_rvc_d6_soc' if k == 'D6' else (
            root/k.split('_')[0]/'runs/d6' if mapped else s.u/k)
        r = inspect(s, k, folder, mapped)
        if k in controls:
            for field in HEADER + ['cpu_decode', 'field_hits', 'internal_hits', 'sha256']:
                if k == 'D6' and field == 'sha256':
                    # Rebuilding D6 embeds a creation time in the Verilog header.
                    rtl = re.sub(r'^//Created Time:.*', '', (folder/'D6.v').read_text(), flags=re.M)
                    assert hashlib.sha256(rtl.encode()).hexdigest() == (
                        'e545c8672f1385fd45c443541318df3dccb38a7ee5540ca8cb08f13daf6c3556')
                else:
                    assert str(r[field]) == controls[k][field], (k, field)
        r.update(delta_bool=r['pure']-int(controls['Bool']['pure']),
                 delta_d6=r['pure']-int(controls['D6']['pure']))
        r['functional'] = 'reference' if k in ('D2', 'Bool') else 'pass'
        if k in ('D2', 'Bool'):
            # Reuse the earlier simulations only for identical inputs and resource records.
            r.update(bench='reference', coremark_cycles=controls[k]['o3_coremark_cycles'],
                     dhrystone_cycles=controls[k]['o3_dhrystone_100_cycles'])
        elif mapped or k in s.groups or k == winner or k not in short:
            tests = checked(root, k, mapped)
            r.update(bench='rerun', coremark_cycles=tests['o3_coremark']['cycles'],
                     dhrystone_cycles=tests['o3_dhrystone_100']['cycles'])
        else:
            cases = short.pop(k)
            assert set(cases) == {'routed_iram_tb', 'routed_rvc_tb', 'rvc_iram_tb', 'rvc_wrap_tb'}
            assert all(line.startswith('PASS ') for line in cases.values())
            r.update(bench='', coremark_cycles='', dhrystone_cycles='')
        r['coremark_at_fmax'] = round(1e6*float(r['fmax'])/int(r['coremark_cycles']), 3) if (
            r['bench'] and r['audit'] == 'pass') else ''
        for tech, lib in LIBRARIES.items():
            area = None
            if not mapped and r['bench'] == 'rerun':
                area = json.loads((folder/tech/'area.json').read_text())
                assert area['source'] == 'rtl' and area['liberty_sha256'] == lib['sha256']
                for file, sha in area['inputs_sha256'].items():
                    assert digest(folder/file) == sha
            for mode in ('logic', 'with_rf'):
                for scope in ('cpu', 'soc'):
                    field = f'{tech}_{mode}_{scope}'
                    r[field] = round(area[mode][scope]['total_ge']) if area else controls.get(k, {}).get(field, '')
        rows[k] = r
    assert not short
    assert winner == min(stages, key=lambda k: score(rows[k]))
    return rows, winner


def report(root, post, dest):
    rows, winner = collect(root, post)
    with dest.open('w', newline='') as f:
        writer = csv.DictWriter(f, list(rows['D6']), lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows.values())
    package = root/'AsicNano-V6.1.4-Keep.zip'
    with ZipFile(package, 'w', ZIP_DEFLATED) as z:
        z.write(dest, dest.name)
        z.write(root/'keep_search.json', 'keep_search.json')
        for n in (0, 1):
            z.write(root/f'short{n}/results.json', f'short{n}/results.json')
        for k, r in rows.items():
            base = root/'unified'/k
            if (base/'keep.json').is_file():
                z.write(base/'keep.json', k+'/keep.json')
            if r['bench'] == 'rerun':
                z.write(root/f'check_{k}/results.json', k+'/results.json')
                if k.endswith('_d6'):
                    base = root/k.split('_')[0]/'runs'
                    z.write(base.parent/'manifest.json', k+'/manifest.json')
                    for report_name in ['single.csv', 'joint.csv']:
                        z.write(base.parent/'care'/report_name, k+'/'+report_name)
                    for name in ['d6.v', 'd6_decoder.v', 'd6/audit/sat.log', 'd6/audit/export.log']:
                        z.write(base/name, k+'/'+name)
                elif k != 'D6':
                    for name in ['MuraxJtag.v', 'decoder.v', 'phase.log', 'data.csv']:
                        z.write(base/name, k+'/'+name)
                    for tech in LIBRARIES:
                        z.write(base/tech/'area.json', k+'/'+tech+'/area.json')
                    for image in base.glob('MuraxJtag.v*.bin'):
                        z.write(image, k+'/'+image.name)
    with ZipFile(package) as z:
        assert z.testzip() is None
        print(winner, len(rows), package, len(z.namelist()), digest(package))


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Enable assertions')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('dest', type=Path)
    parser.add_argument('--post', nargs='*', default=[])
    args = parser.parse_args()
    report(args.root, args.post, args.dest)
