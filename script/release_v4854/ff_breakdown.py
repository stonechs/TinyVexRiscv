"""Verify the surviving V4.8.54 FF names and compare them with V4.8.53."""
from collections import Counter
from pathlib import Path
import csv
import re
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]


def read(version):
    folder = ROOT / f'build/v{version}_soc'
    delivered = ROOT / f'dist/V4.8.{version[-2:]}/MuraxJtag.v'
    if delivered.exists() and (folder / 'MuraxJtag.v').read_bytes() != delivered.read_bytes():
        raise ValueError('Build RTL differs from delivery')
    xml = ET.parse(folder / 'impl/gwsynthesis/MuraxV4_syn_rsc.xml').getroot()
    net = (folder / 'impl/pnr/MuraxV4.vo').read_text()
    report = (folder / 'impl/pnr/MuraxV4.rpt.txt').read_text(errors='replace')
    names = re.findall(r'^DFF\w*\s+\\?(\S+)\s+\(', net, re.M)
    groups = Counter()
    for path in names:
        name = path.split('/')[-1]
        if path.startswith('murax/system_cpu/'):
            module = 'CPU'
            if name.startswith(('_zz_execute_MEMORY_ENABLE', '_zz_execute_IS_CSR', '_zz_execute_ENV_CTRL')):
                label = 'EX predecode'
            elif name.startswith('execute_to_memory_INSTRUCTION_'):
                bit = int(name.split('_')[-2])
                assert 7 <= bit <= 14
                label = 'MEM rd' if bit < 12 else 'MEM dedicated funct3'
            elif name.startswith('execute_to_memory_LOAD_FORMAT_OR_CONTROL'):
                label = 'MEM shared load format or control'
            elif name.startswith(('AreaPipeline_memIsLoad', '_zz_memory_MEMORY_ENABLE')):
                label = 'MEM load tag'
            elif name.startswith(('AreaPipeline_ret_regNextWhen', 'execute_to_memory_SUBTYPE',
                                  'execute_to_memory_REGFILE_WRITE_VALID')):
                label = 'MEM separate return, subtype and write enable'
            else:
                label = 'CPU other'
        elif path.startswith('loader/'):
            module, label = 'Loader', 'RAM control' if 'ram_controller/' in path else 'Scan and bridge'
        elif path.startswith('murax/'):
            module, label = 'SoC', 'Timer' if 'system_timer/' in path else 'Reset, GPIO and bus'
        else:
            module, label = 'Board', 'Registered ACK' if name.startswith('loader_ack') else 'Reset'
        groups[module, label] += 1
    assert len(names) == int(xml.get('T_Register').split('(')[0])
    cpu = xml.find(".//SubModule[@name='system_cpu']")
    assert sum(n for (m, _), n in groups.items() if m == 'CPU') == int(cpu.get('T_Register').split('(')[0])
    total = int(re.search(r'(?m)^ *Register +\| +(\d+)', report)[1])
    groups['PnR', 'Additional FF beyond netlist'] = total - len(names)
    if version == '4854':
        assert groups['CPU', 'MEM shared load format or control'] == 3
        assert groups['CPU', 'MEM rd'] == 5 and groups['CPU', 'MEM load tag'] == 1
        assert total == 231
    return groups


if __name__ == '__main__':
    old, new = read('4853'), read('4854')
    with (ROOT / 'docs/v4_reports/ff_v4854.csv').open('w', newline='', encoding='utf8') as out:
        w = csv.writer(out, lineterminator='\n')
        w.writerow(['module', 'group', 'V4.8.53', 'V4.8.54', 'delta'])
        for key in sorted(old.keys() | new.keys()):
            w.writerow([*key, old[key], new[key], new[key] - old[key]])
