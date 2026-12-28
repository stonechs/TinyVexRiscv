"""Audit the two delivered Gowin netlists, including the PC base LUT change."""
import csv
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'script'))
from release_v4852 import lut_breakdown as netlist


if __name__ == '__main__':
    netlist.HASHES.update({
        '4854': '525ba8fffe4683381ec2f7f42c4e4bf7f72fc1afe04dfaf985292555717badc3',
        '4855': '02f10d23701792b7009e005b6e14fb4b91128a07a02a0fc9544a59725d64ee44',
    })
    old = netlist.extract('4854')
    # LUTs 0..9 select the EX base as before. Only 10..19 now combine
    # the Decode PC and the RAS with mutually exclusive enables.
    netlist.TABLES[:1] = [(10, 'CACA', 'Fetch base'), (20, 'F888', 'Fetch base')]
    new = netlist.extract('4855')
    with (ROOT / 'docs/v4_reports/lut_v4855.csv').open('w', newline='', encoding='utf8') as f:
        writer = csv.writer(f, lineterminator='\n')
        writer.writerow(['module', 'group', 'V4.8.54', 'V4.8.55', 'delta'])
        for key in sorted(old.keys() | new.keys()):
            writer.writerow([*key, old[key], new[key], new[key]-old[key]])
