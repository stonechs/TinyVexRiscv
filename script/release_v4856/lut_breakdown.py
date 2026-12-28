"""Audit V4.8.55 and V4.8.56 post-route LUTs and dedicated selectors."""
import csv
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'script'))
from release_v4852 import lut_breakdown as netlist


def report_muxes(version):
    vo = (ROOT / f'build/v{version}_soc/impl/pnr/MuraxV4.vo').read_text()
    paths = re.findall(r'^MUX2_LUT5\s+\\?(\S+)', vo, re.M)
    cpu = sum(p.startswith('murax/system_cpu/') for p in paths)
    assert not re.search(r'^MUX2_LUT6\s', vo, re.M)
    print(version, 'MUX2_LUT5 CPU / SoC', cpu, len(paths))


if __name__ == '__main__':
    netlist.HASHES.update({
        '4855': '02f10d23701792b7009e005b6e14fb4b91128a07a02a0fc9544a59725d64ee44',
        '4856': '22502bb0a6ff0fd16276789453e081a9f2e136a478543b50eb03fd94c858487f',
    })
    netlist.TABLES[:1] = [(10, 'CACA', 'Fetch base'), (20, 'F888', 'Fetch base')]
    old = netlist.extract('4855')
    # Carry qualification changes the two INITs. Two LUT4s disappear,
    # shifting all later explicit LUT indices by two, and three MUX2_LUT5s
    # shift the selector names. Map the control aliases back for grouping.
    netlist.TABLES[3:6] = [(22, '9666', 'Fetch low'), (23, 'E888', 'Fetch low')]
    netlist.TABLES[5:] = [(end-2, table, group) for end, table, group in netlist.TABLES[5:]]
    original_group = netlist.group

    def group(path, init, sinks):
        if path.startswith('murax/system_cpu/'):
            name = path.split('/')[-1]
            if name.startswith(('gowinLut_23_I3', 'gowinLut_24_I3', 'wideMux_41_S0')):
                return 'Load'
            if name.startswith(('wideMux_57_S0', 'wideMux_81_S0')):
                return 'Source operands'
        return original_group(path, init, sinks)

    netlist.group = group
    new = netlist.extract('4856')
    for version in ('4855', '4856'):
        report_muxes(version)
    with (ROOT / 'docs/v4_reports/lut_v4856.csv').open('w', newline='', encoding='utf8') as f:
        writer = csv.writer(f, lineterminator='\n')
        writer.writerow(['module', 'group', 'V4.8.55', 'V4.8.56', 'delta'])
        for key in sorted(old.keys() | new.keys()):
            writer.writerow([*key, old[key], new[key], new[key]-old[key]])
