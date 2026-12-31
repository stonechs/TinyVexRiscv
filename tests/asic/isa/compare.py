"""Compare actual program bytes, observed results and board readback for every case."""
import argparse
import csv
import hashlib
import json
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument('--profile', choices=['strict', 'asicnano-pc13'], default='strict',
                    help='PC13: waive the recorded ma_data failure and fence_i timeout only')
profile = parser.parse_args().profile
out = Path('build/isa')
# Limit each waiver to the reviewed firmware and observed failure signature.
# Rebuilt images with different bytes require a fresh review.
pc13_waivers = {
    'rv32ui-ma_data': ('7db208bd328c8450130a104acdbb455d16cff5faa5371ea7b431c16d523a9fe6',
                       '80000001', '00000001', 91),
    'rv32ui-fence_i': ('ae53a263f6b961d947e50dd990e698a2637f71208d43096c32251a2fd7660994',
                       '00000000', '00000000', 50000),
}
rows = []
for suite, count in [('directed', 47), ('act', 48), ('dv', 16)]:
    names = (out / (suite + '.txt')).read_text().split()
    if len(names) != count or len(set(names)) != count:
        raise ValueError(suite)
    results = []
    for target in ['rtl', 'board']:
        data = (out / target / suite / 'results.jsonl').read_text().splitlines()
        results.append([json.loads(line) for line in data])
    passed = waived = 0
    for name, rtl, board in zip(names, *results, strict=True):
        digest = hashlib.sha256((out / (name + '.bin')).read_bytes()).hexdigest()
        if any(r['name'] != name or r['sha256'] != digest for r in (rtl, board)):
            raise ValueError(f'{name}: binary mismatch')
        if any(rtl[k] != board[k] for k in ('passed', 'testnum', 'status')):
            raise ValueError(f'{name}: execution mismatch')
        log = out / 'board' / suite / (name + '_murax_jtag_load.log')
        if 'READBACK: PASS' not in log.read_text():
            raise ValueError(f'{name}: no board readback')
        if suite in ('act', 'dv'):
            expected = 256 if suite == 'dv' else min(175, 8396 - int(name.split('-')[1]))
            if int(board['testnum'], 16) != expected:
                raise ValueError(f'{name}: incomplete vector batch')
        passed += int(rtl['passed'])
        result = 'PASS' if rtl['passed'] else 'FAIL'
        signature = (digest, rtl['status'], rtl['testnum'], rtl['ticks'])
        if (profile == 'asicnano-pc13' and suite == 'directed' and result == 'FAIL'
                and pc13_waivers.get(name) == signature):
            result = 'WAIVED'
            waived += 1
        rows.append([suite, name, digest, rtl['status'], board['status'], rtl['testnum'],
                     board['testnum'], rtl['ticks'], result])
    print(suite, passed, 'passed,', waived, 'waived,', count - passed - waived, 'failed')
filename = 'comparison.csv' if profile == 'strict' else 'comparison-asicnano-pc13.csv'
with (out / filename).open('w', newline='') as f:
    writer = csv.writer(f, lineterminator='\n')
    writer.writerow(['suite', 'image', 'sha256', 'rtl_status', 'board_status', 'rtl_detail',
                     'board_detail', 'rtl_ticks', 'result'])
    writer.writerows(rows)
failures = [r[1] for r in rows if r[-1] == 'FAIL']
print('Failed images:', failures)
raise SystemExit(int(bool(failures)))
