"""Apply the F2 bank-cut solution to a fresh D2 build, then prove it again."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import shutil

from auto_d import HEADER, prove_export, prove_outputs, validate_d2
from phase_stats import stats
from rvc_dc_route import cone
from word_proof import logic
from bdd_lut import BankCut, emit
from dc8_domain import domain, PROFILE
from joint8 import physical
from phase_mapped import observe
from rtl_d_mapped import aliases, audit, mapped, verify
from rvc_d6 import build_d2
from word_route import PNR, run
import rvc_phase_sta as phase
from state6_timing import check_board_clock


# E uses the Atto normal RV32C domain. Preserve the native predicate, C.NOP
# and the independent startup PC check. No external Atto tree is needed.
E_PROFILE = PROFILE.replace(
    '    wire supported = native_ok || compressed_ok;',
    """
    wire rd_zero = h[11:7]==0;
    wire imm_zero = {h[12],h[6:2]}==0;
    wire e_skip = h==0 || (k==8 && (rd_zero ^ imm_zero)) ||
      ((k==10 || k==11 || k==20) && rd_zero) ||
      (k==12 && !h[11] && imm_zero) ||
      (k==16 && (rd_zero || imm_zero));
    wire atto_normal = compressed_ok && !e_skip;
    wire supported = native_ok || atto_normal;""")


def build(work, dest, gowin):
    if not __debug__:
        raise RuntimeError('Python assertions required')
    if dest.exists():
        raise FileExistsError(dest)
    ref = build_d2(work, gowin)
    validate_d2(ref)
    seed = json.loads(Path(__file__).with_name('rvc_f2_e_seed.json').read_text())
    if hashlib.sha256((ref/'MuraxJtag.v').read_text().encode()).hexdigest() != seed['d2']:
        raise ValueError('D2 changed. Regenerate the F2 cut or build with -RvcLegacyD6.')
    m = BankCut('mapped', 'exact', ref=ref)
    net = seed['net']
    assert len(m.o) == 57
    # Rebuild the observable relation from this D2, including RF side effects.
    # The saved network is a candidate only. No saved care mask grants equivalence.
    proof = work/'f2_proof'
    observe(ref, proof, True, len(m.o), rf_effects=True)
    raw = (proof/'mapped.v').read_text()
    assert raw.count('wire ex=!rsp &&') == 1
    assert E_PROFILE.count('wire supported = native_ok || atto_normal;') == 1
    src = domain(raw.replace('wire ex=!rsp &&', 'wire ex='), 'C', proof, profile=E_PROFILE)
    assert 'supported && (id || reachable)' in src
    model = proof/'proof.v'
    model.write_text(src)
    # Use the candidate's full functions as the expected routed truth tables.
    # verify() separately proves routed vs original D2 through the above model.
    m.y = []
    _, depth, m.y = m.evaluate(net)
    shared = aliases(m, net)
    assert len(net)-len(shared) == 143 and len(shared) == 2
    rf = [depth[f'o{i}'] for i in m.rf]
    assert max(rf) <= 8
    stages = work/'opt/runs'
    stages.mkdir(parents=True)
    # Prove the original E boundary before crossing it. S36 also edits
    # downstream LUTs, so its second proof compares observable CPU sinks.
    emit(m, net, stages/'e_decoder.v')
    mapped(m, net, stages/'e.v')
    base = work/'e_guide'
    run(ref, base, stages/'e.v', gowin=gowin, design='F2.v')
    audit(base, ref)
    prove_export(m, net, base/'audit', stages/'e_decoder.v')
    verify(m, base/'audit', net, model, strict=False)
    from rvc_s36 import apply_s36, verify_s36
    apply_s36(base/'audit', stages/'f2.v', work/'s36_proof')
    guide = work/'f2_guide'
    run(ref, guide, stages/'f2.v', gowin=gowin, design='F2.v')
    audit(guide, ref)
    decoder, outputs = logic(guide/'audit', 'decoder')
    (stages/'f2_decoder.v').write_text(decoder)
    phase.run(guide, dest, 20.0, True, gowin, True, 'feedback', route=2)

    def timing():
        check_board_clock(dest)
        phase.verify(guide, dest, 20.0, True, True, False, 'feedback')

    view = dest/'audit'
    ports = physical(view)
    assert sorted(sum(ports, [])) == sorted(rf)
    verify_s36(base/'audit', view)
    prove_outputs(outputs, view, stages/'f2_decoder.v')
    row = stats(view, timing=timing)
    row[0] = 'f2'
    assert row[1:5] == [141, 55, 159, 67] and row[-1] == 'pass' and (dest/PNR/'MuraxV4.fs').stat().st_size
    with (dest/'routed.csv').open('w', newline='') as f:
        csv.writer(f).writerows([HEADER, row])
    inter = dest/'intermediate'
    (inter/'d2').mkdir(parents=True)
    for folder, target in [(work/'raw', dest), (ref, inter/'d2')]:
        for path in folder.glob('MuraxJtag.v*'):
            shutil.copy2(path, target/path.name)
    shutil.copy2(stages/'f2_decoder.v', inter)
    shutil.copy2(view/'cls.csv', dest)
    _, _, _, consumers = cone(view)
    rf_outputs = [i for i, w in enumerate(outputs) if any('/ADB' in p for p in consumers[w])]
    assert len(rf_outputs) == 10
    boundary = dict(inputs=m.keys, outputs=outputs, consumers=consumers, rf=rf_outputs)
    manifest = dict(f2=dict(luts=row[1], expanded=row[3], ports=ports, d2=seed['d2'],
                            profile='PC13 RVC Zmmul, IRQ off, E normal encodings only',
                            variant='S36', compressed_encodings=28460,
                            excluded_from_f2=['362 HINTs', '0x0000', 'C.EBREAK'],
                            asic='c2-bdd-sta', timing_mhz=20.0, sat='feedback', skip_pc_setup=True))
    (inter/'boundary.json').write_text(json.dumps(boundary, indent=2))
    (inter/'manifest.json').write_text(json.dumps(manifest, indent=2))
    print('F2 verified', dict(zip(HEADER, row)), flush=True)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('work', type=Path)
    p.add_argument('dest', type=Path)
    p.add_argument('--gowin', required=True)
    args = p.parse_args()
    build(args.work.resolve(), args.dest.resolve(), args.gowin)
