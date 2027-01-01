"""Build the PC13 no-IRQ RVC D6 board from the current Scala C2 RTL."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import shutil

from auto_decode import dump, prepare, prove
from auto_c_fields import bind, declare_first, extract, inputs
from auto_c_care import instrument, masks
from rtl_c import change
from rtl_c_lut import emit
from rtl_d_model import Cut, isolated, render
from auto_c_route import route
from auto_d import HEADER, pipeline, verify_route
from word_route import run
from rvc_dc_route import PNR


def seed(stage):
    return json.loads(Path(__file__).with_name(f'rvc_d6_{stage}.json').read_text())


def build_d2(work, gowin):
    raw, ab, ref = work/'raw', work/'ab', work/'d2'
    src = raw/'MuraxJtag.v'
    gold = src.read_text()
    prepare(src, ab)
    prove(ab)
    graph, fields = extract(ab, work/'fields')
    pins = inputs(gold, graph)
    net, roots = bind(work/'fields', fields)
    c4 = emit(gold, net, roots, change, *pins)
    (work/'c4.v').write_text(declare_first(c4))
    care = work/'rtl_care'
    saved = seed('rtl')
    if hashlib.sha256(gold.encode()).hexdigest() == saved['sha256']:
        care.mkdir()
        dump(care/'joint.json', saved)
    else:
        print('New Scala RTL, recomputing field masks', flush=True)
        instrument(care, c4, raw)
        for key in ('single', 'joint'):
            masks(care, fields, key)
    model = Cut('rtl', 'joint', out=care, rtl=c4)
    rtl = declare_first(render(model, isolated(model, False), c4, *pins))
    # A saved mask is only a search hint. Prove the actual replacement on
    # today's Scala consumers, including the instruction progress invariant.
    instrument(ref/'proof', rtl, raw, gold)
    shutil.copy2(ref/'proof/compare.log', ref/'phase.log')
    file = ref/'MuraxJtag.v'
    file.write_text(rtl)
    dump(work/'manifest.json', {'d2': {'sha256': hashlib.sha256(file.read_bytes()).hexdigest()}})
    route(raw, ref, gowin)
    return ref


def build(work, dest, gowin):
    if not __debug__:
        raise RuntimeError('Python assertions required')
    if dest.exists():
        raise FileExistsError(dest)
    ref = build_d2(work, gowin)
    out = work/'opt'
    pipeline(ref, out, seed=seed('mapped'))
    net = json.loads((out/'runs/d6.json').read_text())
    run(ref, dest, out/'runs/d6.v', gowin=gowin, design='D6.v')
    row = verify_route(ref, out, 'd6', net, dest)
    row[0] = 'd6'
    if row[-1] != 'pass' or not (dest/PNR/'MuraxV4.fs').stat().st_size:
        raise RuntimeError(f'D6 timing or bitstream check failed: {row}')
    with (dest/'routed.csv').open('w', newline='') as f:
        csv.writer(f).writerows([HEADER, row])
    # Keep C2 RTL for simulation and optional area comparisons (--source rtl).
    # The FPGA project references only D6.v and the JTAG wrapper.
    for src in (work/'raw').glob('MuraxJtag.v*'):
        shutil.copy2(src, dest/src.name)
    d2 = dest/'intermediate/d2'
    d2.mkdir(parents=True)
    for src in ref.glob('MuraxJtag.v*'):
        shutil.copy2(src, d2/src.name)
    for name in ('runs/d6_decoder.v', 'boundary.json', 'manifest.json'):
        shutil.copy2(out/name, dest/'intermediate'/Path(name).name)
    shutil.copy2(dest/'audit/cls.csv', dest/'cls.csv')
    print('D6 verified', dict(zip(HEADER, row)), flush=True)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('work', type=Path)
    p.add_argument('dest', type=Path)
    p.add_argument('--gowin', required=True)
    args = p.parse_args()
    build(args.work.resolve(), args.dest.resolve(), args.gowin)
