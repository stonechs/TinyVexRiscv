"""Map verified BDD F or G through the original D3-D6 algorithms on the full bank cut."""
import argparse
import csv
import hashlib
import json
from pathlib import Path

from auto_d import finish, prove_export
from auto_d_cut import analyze
from phase_stats import HEADER, stats
from rtl_d_mapped import aliases, audit, mapped, run, verify
from rtl_d_model import Cut, cone, store
from rtl_d_search import reduce_cut
from rtl_d_windows import optimize
from rvc_dc_route import PNR


class BankCut(Cut):
    """Include all swap and gating cells. x is the logical word, variable 32 is PC[1]."""
    bank_cut = True

    def pins(self, ref):
        self.ref = ref
        self.v, self.pc, self.g, self.u = cone(ref)
        self.o = sorted(self.u)
        self.rf = [i for i, w in enumerate(self.o) if any('/ADB' in p for p in self.u[w])]
        half = self.b.node(32, 0, 1)
        self.inputs = {f'b{i}': self.b.lut(0xca, (x, self.x[i ^ 16], half))
                       for i, x in enumerate(self.x)}
        self.inputs['half'] = half
        self.keys = {f'system_instructionRam_io_loaderRead[{i}]': f'b{i}' for i in range(32)}
        self.keys[self.pc] = 'half'
        self.unchanged = set()
        self.net = {}
        for w in sorted(self.g):
            _, pins, t = self.v.logic[w]
            self.net[w] = ([self.keys.get(q, q) for q in pins], t)
        assert len(self.rf) == 10

    def check(self, y, mode=1):
        # Both halves must give identical outputs for the same logical word.
        # Some original external controls can depend on the following halfword.
        assert all(32 not in self.b.deps(f) for f in y)
        if not self.y:
            return []
        changed = []
        for i, (a, b) in enumerate(zip(self.y, y, strict=True)):
            if a != b:
                assert mode and not self.b.lut(8, (self.care[i], self.b.lut(6, (a, b)))), i
                changed.append(i)
        return changed


def emit(m, net, dest):
    wires = {w: f'n{i}' for i, w in enumerate(net)}
    wires.update({f'b{i}': f'banks[{i}]' for i in range(32)})
    wires['half'] = 'half'
    lines = [f'module decoder(input [31:0] banks,input half,output [{len(m.o)-1}:0] y);',
             'wire ' + ','.join(wires[w] for w in net) + ';']
    for w, (pins, t) in net.items():
        arg = ','.join(wires[q] for q in reversed(pins))
        lines.append(f"assign {wires[w]} = ({1<<len(pins)}'h{t:x} >> {{{arg}}});")
    lines.extend(f'assign y[{i}] = {wires[w]};' for i, w in enumerate(m.outputs))
    dest.write_text('\n'.join(lines + ['endmodule', '']))


def validate(ref):
    digest = hashlib.sha256((ref/'MuraxJtag.v').read_bytes()).hexdigest()
    if digest != json.loads((ref/'stats.json').read_text())['sha256']:
        raise ValueError('Changed source RTL')
    if 'no model found: SUCCESS' not in (ref/'phase.log').read_text():
        raise ValueError('Missing RTL proof')
    return hashlib.sha256((ref/PNR/'MuraxV4.vo').read_bytes()).hexdigest()


def model(ref, out, key):
    return BankCut('mapped', 'exact' if key in ('control', 'd3') else 'joint',
                   ref=ref, out=out/'care')


def synthesize(ref, out, first):
    runs = out/'runs'
    runs.mkdir(parents=True, exist_ok=True)
    digest = validate(ref)
    m = model(ref, out, 'control')
    manifest = dict(vo=digest, outputs=m.o, sinks=m.u, rf=m.rf)

    def save(key, net):
        _, d, y = m.evaluate(net)
        shared = aliases(m, net)
        manifest[key] = dict(luts=len(net)-len(shared), changed=m.check(y),
                             rf_depth=max(d[f'o{i}'] for i in m.rf), aliases=shared)
        print(key, manifest[key], flush=True)
        store(runs/(key+'.json'), net)
        emit(m, net, runs/(key+'_decoder.v'))
        mapped(m, net, runs/(key+'.v'))
        store(out/'manifest.json', manifest)

    if first:
        save('control', m.net)
        save('d3', reduce_cut(m, m.net, 'd3'))
        return
    manifest = json.loads((out/'manifest.json').read_text())
    assert manifest['vo'] == digest
    net = json.loads((runs/'d3.json').read_text())
    m.evaluate(net)
    m = model(ref, out, 'd4')
    net = reduce_cut(m, net, 'd4')
    save('d4', net)
    net = optimize(m, net, False)
    save('d5', net)
    net = optimize(m, net, True)
    save('d6sat', net)
    wide = optimize(m, net, True, 24)
    save('d6wide', wide)
    save('d6', finish(m, wide))


def measure(ref, out, key):
    runs = out/'runs'
    manifest = json.loads((out/'manifest.json').read_text())
    assert manifest['vo'] == validate(ref)
    net = json.loads((runs/(key+'.json')).read_text())
    m = model(ref, out, key)
    folder = runs/key
    if not (folder/PNR/'MuraxV4.vo').exists():
        run(ref, folder, runs/(key+'.v'))
    if not (folder/'audit/cls.csv').exists():
        audit(folder, ref)
    prove_export(m, net, folder/'audit', runs/(key+'_decoder.v'))
    row = verify(m, folder/'audit', net, out/'care/mapped.v', strict=False)
    assert row[1] == manifest[key]['luts']
    return row


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Python assertions required')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('ref', type=Path)
    parser.add_argument('out', type=Path)
    parser.add_argument('action', choices=['care', 'start', 'finish', 'route'])
    parser.add_argument('keys', nargs='*')
    args = parser.parse_args()
    ref, out = args.ref, args.out
    if args.action == 'care':
        validate(ref)
        analyze(ref, out/'care', witness_limit=48)
    elif args.action == 'route':
        with (out/'routed.csv').open('w', newline='') as f:
            writer = csv.writer(f, lineterminator='\n')
            writer.writerow(HEADER)
            writer.writerow(stats(ref))
            for key in args.keys or 'control d3 d4 d5 d6sat d6wide d6'.split():
                writer.writerow(measure(ref, out, key))
                f.flush()
    else:
        synthesize(ref, out, args.action == 'start')
