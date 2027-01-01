"""Run D3-D6 on the measured auto_c D2, without layout tuning."""
import argparse
import csv
import hashlib
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import json

from auto_d_cut import analyze
from rtl_d_alias import rf_candidates
from rtl_d_mapped import mapped, verify, audit, run, aliases
from rtl_d_model import Cut, search, store
from rtl_d_search import reduce_cut
from rtl_d_windows import optimize
from phase_stats import HEADER, stats
from word_proof import logic, yosys


def share_output(m, net):
    values, _, _ = m.evaluate(net)
    used = {q for pins, _ in net.values() for q in pins}
    for i, w in enumerate(m.outputs):
        if w in used:
            continue
        for q in m.outputs:
            if w == q:
                continue
            diff = m.b.lut(6, (values[w], values[q]))
            if not m.b.lut(8, (m.care[i], diff)):
                trial = m.prune({**net, w: ([q], 2)})
                if len(trial) - len(aliases(m, trial)) < len(net) - len(aliases(m, net)):
                    return trial
    return net


def finish(m, net):
    net = reduce_cut(m, net, 'more')
    net = share_output(m, net)
    net = search(m, net, 2, 15, 400)
    # Prefer a shallower, widely shared RF driver at equal area. No PNR data.
    def rank(pair):
        size, delta, total, w = pair[0]
        fanout = sum(w in pins for pins, _ in net.values())
        return size, delta, -fanout, total, w
    fits = rf_candidates(m, net)
    return min(fits, key=rank)[1] if fits else net


def emit(m, net, dest):
    # Independent portable form, including halfword exchange and upper gating.
    wires = {w: f'n{i}' for i, w in enumerate(net)}
    wires.update({f'b{i}': f'word[{i}]' for i in range(32)})
    lines = [f'module decoder(input [31:0] banks,input half,output [{len(m.o)-1}:0] y);',
             'wire [31:0] raw = half ? {banks[15:0],banks[31:16]} : banks;',
             "wire [31:0] word = {(&raw[1:0]) ? raw[31:16] : 16'b0, raw[15:0]};",
             'wire ' + ','.join(wires[w] for w in net) + ';']
    for w, (pins, t) in net.items():
        arg = ','.join(wires[q] for q in reversed(pins))
        lines.append(f"assign {wires[w]} = ({1<<len(pins)}'h{t:x} >> {{{arg}}});")
    lines.extend(f'assign y[{i}] = {wires[w]};' for i, w in enumerate(m.outputs))
    dest.write_text('\n'.join(lines + ['endmodule', '']))


def prove_export(m, net, folder, decoder):
    shared = aliases(m, net)
    outputs = [shared.get(w, w) for w in m.o]
    prove_outputs(outputs, folder, decoder)


def prove_outputs(outputs, folder, decoder):
    routed, _ = logic(folder, 'routed', outputs)
    top = f"""
module compare(input [31:0] banks,input half,output fail);
    wire [{len(outputs)-1}:0] a,b;
    routed r(banks,half,a);
    decoder d(banks,half,b);
    assign fail=|(a^b);
endmodule
"""
    (folder/'export.v').write_text(decoder.read_text()+routed+top)
    yosys(folder, 'read_verilog export.v; hierarchy -check -top compare; proc; flatten; opt; '
          'check -assert; sat -verify -prove fail 0', 'export.log')
    assert 'no model found: SUCCESS' in (folder/'export.log').read_text()


def measure(ref, out, key, net):
    folder = out / 'runs' / key
    run(ref, folder, folder.with_suffix('.v'))
    return verify_route(ref, out, key, net, folder)


def verify_route(ref, out, key, net, folder):
    audit(folder, ref)
    mode = 'exact' if key in ('control', 'd3') else 'joint'
    m = Cut('mapped', mode, ref=ref, out=out/'care')
    prove_export(m, net, folder/'audit', out/'runs'/(key+'_decoder.v'))
    return verify(m, folder/'audit', net, out/'care/mapped.v', strict=False)


def validate_d2(ref):
    manifest = json.loads((ref.parent/'manifest.json').read_text())
    if hashlib.sha256((ref/'MuraxJtag.v').read_bytes()).hexdigest() != manifest['d2']['sha256']:
        raise ValueError('D2 RTL differs from the auto_c manifest')
    if 'no model found: SUCCESS' not in (ref/'phase.log').read_text():
        raise ValueError('Missing D2 consumer proof')


def pipeline(ref, out, measure_all=False, cache=None, *, seed=None):
    if not __debug__:
        raise RuntimeError('Python assertions required')
    validate_d2(ref)
    runs = out / 'runs'
    runs.mkdir(parents=True)
    care = out / 'care'
    analyze(ref, care, cache, seed=seed)
    manifest = {}
    jobs = []

    def save(key, net):
        _, _, y = m.evaluate(net)
        shared = aliases(m, net)
        manifest[key] = dict(luts=len(net)+len(m.unchanged)-len(shared),
                             changed=m.check(y), aliases=shared)
        print(key, manifest[key], flush=True)
        store(out/'manifest.json', manifest)
        store(runs/(key+'.json'), net)
        emit(m, net, runs/(key+'_decoder.v'))
        mapped(m, net, runs/(key+'.v'))
        if measure_all:
            jobs.append(pool.submit(measure, ref, out, key, net))

    with ThreadPoolExecutor(max_workers=1) as pool:
        m = Cut('mapped', 'exact', ref=ref)
        store(out/'boundary.json', dict(inputs=m.keys, swap=len(m.unchanged),
              outputs=m.o, consumers=m.u, rf=m.rf))
        save('control', m.net)
        net = reduce_cut(m, m.net, 'd3')
        save('d3', net)
        m = Cut('mapped', 'joint', ref=ref, out=care)
        net = reduce_cut(m, net, 'd4')
        save('d4', net)
        net = optimize(m, net, False)
        save('d5', net)
        net = optimize(m, net, True)
        save('d6sat', net)
        wide = optimize(m, net, True, 24)
        if wide != net:
            save('d6wide', wide)
        save('d6', finish(m, wide))
        if measure_all:
            with (out/'routed.csv').open('w', newline='') as f:
                writer = csv.writer(f, lineterminator='\n')
                writer.writerow(HEADER)
                for baseline in ('plain', 'c4', 'd1'):
                    if (ref.parent/baseline/'cls.csv').exists():
                        writer.writerow(stats(ref.parent/baseline))
                writer.writerow(stats(ref))
                failed = []
                for job in jobs:
                    row = job.result()
                    writer.writerow(row)
                    f.flush()
                    if row[-1] != 'pass':
                        failed.append(row[0])
                if failed:
                    raise ValueError(f'Timing audit failed for {failed}, see routed.csv')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('d2', type=Path, help='auto_c.py --measure output directory for D2')
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--measure', action='store_true', help='Run standard Gowin builds and verify each result')
    parser.add_argument('--care-cache', type=Path, help='Recheck and reuse masks for an identical model')
    args = parser.parse_args()
    pipeline(args.d2, args.out, args.measure, args.care_cache)
