"""Compare the two release netlists, including dedicated muxes separately."""
import csv
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'script'))
from release_v4852 import lut_breakdown as netlist


if __name__ == '__main__':
    netlist.HASHES.update({
        '4857': 'c09bd0734d013a88c9280a70e2548d8161cb01a31f0dc9e822de8567dbf9bd6e',
        '4858': 'd488ec8ac05c8dfe7d2d51c6c4145fc16f6a2853eb4dacc8e895b6c9914b1030',
    })
    # These LUT4 instances did not change from the V4.8.57 generator.
    netlist.TABLES[:1] = [(10, 'CACA', 'Fetch base'), (20, 'F888', 'Fetch base')]
    netlist.TABLES[3:6] = [(22, '9666', 'Fetch low'), (23, 'E888', 'Fetch low')]
    netlist.TABLES[5:] = [(end-2, table, group) for end, table, group in netlist.TABLES[5:]]
    original_group = netlist.group

    def group(path, init, sinks):
        if path.startswith('murax/system_cpu/'):
            name = path.split('/')[-1]
            if name.startswith(('gowinLut_23_I3', 'gowinLut_24_I3', 'wideMux_19_S0', 'wideMux_37_S0')):
                return 'Load'
            if name.startswith(('wideMux_61_S0', 'wideMux_77_S0', 'wideMux_85_S0', 'wideMux_101_S0')):
                return 'Source operands'
        return original_group(path, init, sinks)

    netlist.group = group
    old, new = map(netlist.extract, ('4857', '4858'))
    for version in ('4857', '4858'):
        vo = (ROOT / f'build/v{version}_soc/impl/pnr/MuraxV4.vo').read_text()
        for level in (5, 6):
            muxes = [line for line in vo.splitlines() if line.startswith(f'MUX2_LUT{level} ')]
            print(version, f'MUX2_LUT{level} CPU / SoC',
                  sum('murax/system_cpu/' in line for line in muxes), len(muxes))
    with (ROOT / 'docs/v4_reports/lut_v4858.csv').open('w', newline='', encoding='utf8') as f:
        writer = csv.writer(f, lineterminator='\n')
        writer.writerow(['module', 'group', 'V4.8.57', 'V4.8.58', 'delta'])
        for key in sorted(old.keys() | new.keys()):
            writer.writerow([*key, old[key], new[key], new[key]-old[key]])
