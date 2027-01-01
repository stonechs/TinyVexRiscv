"""Gowin selective syn_keep sweep on the SAT-checked C4 Boolean network."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re

from auto_c_route import route
from auto_decode import dump
from c4_boolean import FIELDS, convert, line, module, prove
from c4_boolean_report import matches
from phase_stats import HEADER, SDC, stats
from unified_report import digest

ATTR = ' /* synthesis syn_keep=1 */'


def mark(text, chosen):
    if ATTR in text:
        raise ValueError('Already annotated')
    for name in sorted(chosen):
        wire = f'  wire {name};\n'
        if text.count(wire) != 1 or not re.fullmatch(r'c4_\w+', name):
            raise ValueError('Missing or ambiguous wire: '+name)
        text = text.replace(wire, f'  wire {name}{ATTR};\n')
    return text


class Sweep:
    def __init__(self, root):
        self.root = root
        self.u = root/'unified'
        self.base = self.u/'Bool'
        self.ref = (self.u/'D2/MuraxJtag.v').read_text()
        self.text, self.nodes = convert(self.ref)
        assert self.text == (self.base/'MuraxJtag.v').read_text()
        assert 'no model found: SUCCESS' in (self.base/'consumer/compare.log').read_text()
        self.decoder = module(self.ref, self.nodes, 'C4Fields', 'assignment', False)
        self.fields = set(re.findall(r'c4_\w+', ' '.join(line(self.ref, k) for k in FIELDS)))
        self.inner = self.nodes.keys() - self.fields
        self.fan = Counter(p for n in self.nodes.values() for p in n['pins'] if p in self.nodes)
        self.missing = set()
        base = matches(self.base, self.ref, self.nodes, missing=self.missing)
        assert len(self.fields) == 37 and len(self.inner) == 79 and base['internal_hits'] == 48
        assert len(self.missing) == 31
        self.groups = dict(A=set(self.nodes), B=self.inner,
                           C={q for q in self.inner if self.fan[q] >= 4}, D=self.missing)

    def run(self, key, chosen):
        dest = self.u/key
        rtl = mark(self.text, chosen)
        assert rtl.replace(ATTR, '') == self.text
        if not dest.exists():
            dest.mkdir()
            (dest/'MuraxJtag.v').write_text(rtl)
            (dest/'decoder.v').write_text(mark(self.decoder, chosen))
            prove(self.ref, self.nodes, dest)
            try:
                route(self.root/'raw', dest)
            except ValueError as exc:
                # Only audit failures after successful PNR/measurement are
                # eligible for recording. stats() repeats and gates that audit.
                if not (dest/'data.csv').is_file():
                    raise
                print(key, exc, flush=True)
        assert (dest/'MuraxJtag.v').read_text() == rtl
        assert (dest/'decoder.v').read_text() == mark(self.decoder, chosen)
        for f in (SDC, SDC.with_suffix('.cst'), 'build_gowin.tcl', 'MuraxV4.8.44.gprj'):
            assert (dest/f).read_bytes() == (self.base/f).read_bytes()
        row = dict(zip(HEADER, stats(dest), strict=True))
        missing = set()
        row.update(matches(dest, self.ref, self.nodes, missing=missing))
        assert row['pure_rf'] == 10
        row.update(keep=len(chosen), sha256=digest(dest/'MuraxJtag.v'),
                   kept=sorted(chosen), unmatched=sorted(missing))
        dump(dest/'keep.json', row)
        print(key, len(chosen), row['pure'], row['cpu_lut'], row['lut'],
              row['internal_hits'], row['audit'], flush=True)
        return row


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Enable assertions')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('--stages', nargs='+', default=list('ABCD'))
    args = parser.parse_args()
    sweep = Sweep(args.root)
    for stage in args.stages:
        sweep.run(stage, sweep.groups[stage])
