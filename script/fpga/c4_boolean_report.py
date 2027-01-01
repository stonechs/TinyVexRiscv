"""Compare top-level builds and locate D2 field functions in each routed decoder."""
import argparse
import csv
from functools import lru_cache
import json
from pathlib import Path
import re
from zipfile import ZipFile, ZIP_DEFLATED

from phase_stats import HEADER, SDC, stats
from state6_timing import CPU
from rvc_dc_route import cone
from unified_report import LIBRARIES, digest
from word_net import Diagram
from c4_boolean import FIELDS, line


def matches(design, ref, nodes, *, missing=None):
    # Logical word coordinates. Allow either polarity but require the same
    # routed driver and polarity under both physical bank orders.
    b = Diagram()
    bits = [b.node(i, 0, 1) for i in range(32)]
    valid = b.lut(8, tuple(bits[:2]))
    inputs = {f'FazyFetch_firstHalf[{i}]': bits[i] for i in range(16)}
    inputs.update({f'FazyFetch_nativeWord[{i}]': b.lut(8, (bits[i], valid)) for i in range(16, 32)})

    @lru_cache(None)
    def field(q):
        if q in inputs:
            return inputs[q]
        node = nodes[q]
        return b.lut(node['init'], tuple(field(p) for p in node['pins']))

    v, pc, g, _ = cone(design)
    banks = {f'system_instructionRam_io_loaderRead[{i}]': i for i in range(32)}

    @lru_cache(None)
    def value(q, half):
        if q == pc:
            return half
        if q in ('GND', 'VCC'):
            return int(q == 'VCC')
        if q in banks:
            return bits[banks[q] ^ (16*half)]
        _, pins, t = v.logic[q]
        return b.lut(t, tuple(value(p, half) for p in pins))

    mapped = {value(q, 0) for q in g if value(q, 0) == value(q, 1)}
    boundary = set(re.findall(r'c4_\w+', ' '.join(line(ref, k) for k in FIELDS)))
    assert len(boundary) == 37 and boundary <= nodes.keys()
    unmatched = {q for q in nodes if field(q) not in mapped and b.lut(1, (field(q),)) not in mapped}
    if missing is not None:
        missing.update(unmatched - boundary)

    def hits(group):
        return len(group - unmatched)
    return dict(cpu_decode=sum(n.startswith(CPU) for n in g.values()),
                field_hits=hits(boundary), internal_hits=hits(nodes.keys()-boundary))


def folder(root, key):
    if key == 'D6':
        return root/'asic_v614_rvc_d6_soc'
    if key == 'G_d6':
        return root/'G/runs/d6'
    return root/'unified'/key


def collect(root, checks=True):
    u = root/'unified'
    ref = (u/'D2/MuraxJtag.v').read_text()
    m = json.loads((u/'Bool/boolean.json').read_text())
    assert m['source'] == digest(u/'D2/MuraxJtag.v') and m['sha256'] == digest(u/'Bool/MuraxJtag.v')
    for key in ['A', 'D2', 'Bool', 'G', 'G_d6', 'D6']:
        is_d6 = key in ('D6', 'G_d6')
        base = folder(root, key)
        view = base/'audit' if is_d6 else base
        source = 'D6.v' if is_d6 else 'MuraxJtag.v'
        for f in (SDC, SDC.with_suffix('.cst')):
            assert (u/'A'/f).read_text() == (view/f).read_text()
        assert digest(base/'build_gowin.tcl') == digest(u/'A/build_gowin.tcl')
        row = dict(zip(HEADER, stats(view), strict=True))
        row['name'] = key
        row['sha256'] = digest(base/source)
        row.update(matches(view, ref, m['nodes']))
        assert row['pure_rf'] == 10
        if checks:
            for tech, lib in LIBRARIES.items():
                a = json.loads((base/tech/'area.json').read_text())
                assert a['source'] == ('d6' if is_d6 else 'rtl')
                assert a['liberty_sha256'] == lib['sha256']
                assert a['inputs_sha256'][source] == row['sha256']
                for f, sha in a['inputs_sha256'].items():
                    assert sha == digest(base/f)
                for mode in ('logic', 'with_rf'):
                    for scope in ('cpu', 'soc'):
                        row[f'{tech}_{mode}_{scope}'] = round(a[mode][scope]['total_ge'])
            tests = json.loads((root/f'check_{key}/results.json').read_text())[key]
            for test in ['routed_iram_tb', 'routed_rvc_tb'] + ([] if is_d6 else ['rvc_iram_tb', 'rvc_wrap_tb']):
                assert tests[test].startswith('PASS ')
            for fw, cycles, elapsed in [('o3_coremark',700598,730287), ('o3_dhrystone_100',73826,77449)]:
                assert tests[fw] == dict(cycles=cycles, elapsed=elapsed)
                row[fw+'_cycles'] = cycles
                row[fw+'_elapsed'] = elapsed
            row['coremark_at_fmax'] = round(1e6*float(row['fmax'])/700598, 3)
        print(key, row['pure'], row['cpu_lut'], row['lut'], row['field_hits'], row['internal_hits'], row['audit'])
        yield row


def report(root, table):
    rows = list(collect(root))
    with table.open('w', newline='') as f:
        writer = csv.DictWriter(f, list(rows[0]), lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)
    target = root/'AsicNano-V6.1.4-C4-Boolean.zip'
    with ZipFile(target, 'w', ZIP_DEFLATED) as z:
        z.write(table, table.name)
        out = root/'unified/Bool'
        for name in ['MuraxJtag.v', 'decoder.v', 'boolean.json', 'compare.v', 'phase.log',
                     'consumer/compare.log', 'cls.csv', 'data.csv', 'decode.csv']:
            z.write(out/name, 'Bool/'+name)
        for image in out.glob('MuraxJtag.v*.bin'):
            z.write(image, 'Bool/'+image.name)
        for row in rows:
            key = row['name']
            base = folder(root, key)
            z.write(root/f'check_{key}/results.json', key+'/results.json')
            for tech in LIBRARIES:
                z.write(base/tech/'area.json', key+'/'+tech+'/area.json')
    with ZipFile(target) as z:
        assert z.testzip() is None
        print(target, len(z.namelist()), digest(target))


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Enable assertions')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('table', type=Path)
    args = parser.parse_args()
    report(args.root, args.table)
