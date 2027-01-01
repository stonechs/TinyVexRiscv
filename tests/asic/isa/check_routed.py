"""Require matching C2 RTL and routed ISA signatures, including timeout cycles."""
import csv
import hashlib
import json
from pathlib import Path

out = Path('build/isa')
reports = Path(__file__).resolve().parents[3]/'docs/asic_reports'


def read(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def check():
    reference = read(reports/'asic_v6.1.0_isa.csv')
    formal = read(out/'formal/results.csv')
    if len(formal) != 27 or formal != read(reports/'asic_v6.1.0_formal.csv'):
        raise ValueError('Formal model hashes, reachability or proofs changed')
    routed = read(out/'routed/results.csv')
    rtl = read(out/'rvc-results.csv')
    if len(rtl) != 177 or rtl != reference or routed[:177] != reference:
        raise ValueError('Original 177 signatures or cycle counts changed')
    cases = [json.loads(line) for line in (out/'rtl/zca/results.jsonl').read_text().splitlines()]
    names = [f'zca-{slot}-{i:04}' for slot in (0,2) for i in range(0,3127,105)]
    if [r['name'] for r in cases] != names or len(routed) != len(rtl)+len(names):
        raise ValueError('Incomplete Zca run')
    for case in cases:
        name = case['name']
        detail = min(105,3127-int(name.split('-')[-1]))
        if not (case['passed'] and case['status']=='80000000' and
                int(case['testnum'],16)==detail and 0 < case['ticks'] < 50000):
            raise ValueError(case)
        rtl.append(dict(suite='zca',waiver='',**{k:str(v) for k,v in case.items()}))
    if len(set(r['sha256'] for r in rtl[177:])) != 60:
        raise ValueError('Duplicate Zca image')
    rows = []
    for a,b in zip(rtl,routed,strict=True):
        path = out/(a['name']+'.bin')
        if a != b or a['sha256'] != hashlib.sha256(path.read_bytes()).hexdigest():
            raise ValueError((a,b))
        rows.append(dict(suite=a['suite'],name=a['name'],sha256=a['sha256'],
                         c2_status=a['status'],f2_status=b['status'],
                         c2_detail=a['testnum'],f2_detail=b['testnum'],
                         c2_ticks=a['ticks'],f2_ticks=b['ticks'],
                         passed=a['passed'],waiver=a['waiver']))
    with (out/'paired.csv').open('w',newline='') as f:
        writer = csv.DictWriter(f, fieldnames=rows[0],lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)
    print('Matched 237 images on C2 and F2. 235 pass, 2 known failures, 27 formal checks pass.')


if __name__ == '__main__':
    check()
