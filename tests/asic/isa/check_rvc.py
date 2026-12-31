"""Validate only RTL results. Do not copy old board results into a new run."""
import csv
import hashlib
import json
from pathlib import Path

out = Path('build/isa')
baseline = Path('docs/asic_reports/asic_v6.0.41_isa.csv')
with baseline.open() as f:
    previous = {row['image']: row for row in csv.DictReader(f)}
known = {'rv32ui-ma_data', 'rv32ui-fence_i'}
results = {}
for group, count in [('directed', 47), ('act', 48), ('dv', 16), ('rvc', 2), ('c-act', 48), ('c-dv', 16)]:
    names = (out/(group+'.txt')).read_text().split()
    rows = [json.loads(line) for line in (out/'rtl'/group/'results.jsonl').read_text().splitlines()]
    if len(names) != count or names != [row['name'] for row in rows]:
        raise ValueError(group)
    for row in rows:
        name = row['name']
        sha = hashlib.sha256((out/(name+'.bin')).read_bytes()).hexdigest()
        ok = row['status'] == '80000000' and 0 < row['ticks'] < 50000
        if name in results or row['sha256'] != sha or ok != row['passed'] or ok != (name not in known):
            raise ValueError(row)
        if group in ('directed', 'act', 'dv'):
            old = previous[name]
            if (sha, row['status'], row['testnum'], row['ticks']) != (
                    old['sha256'], old['rtl_status'], old['rtl_detail'], int(old['rtl_ticks'])):
                raise ValueError(('baseline mismatch', row))
        elif group == 'rvc':
            if int(row['testnum'], 16) != {'rv32uc-rvc': 42, 'rvc-mixed': 4}[name]:
                raise ValueError(row)
        else:
            old = results[name.removeprefix('c-')]
            if (sha == old['sha256'] or row['ticks'] != old['ticks'] or
                    row['testnum'] != old['testnum']):
                raise ValueError(('compressed replay mismatch', row))
        results[name] = dict(suite=group, **row, waiver='PC13' if name in known else '')
with (out/'rvc-results.csv').open('w', newline='') as f:
    writer = csv.DictWriter(f, fieldnames=next(iter(results.values())).keys(), lineterminator='\n')
    writer.writeheader()
    writer.writerows(results.values())
print('PASS 175 RTL images, 2 unchanged PC13 failures, 64 paired tick counts')
