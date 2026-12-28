"""Check DSP EX/MEM storage and report area and timing without waiving violations."""
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET

def check(build):
    pnr = build / 'impl/pnr'
    net = (pnr / 'MuraxV4.vo').read_text()
    prefix = re.escape(r'\murax/system_cpu/execute_AreaMul_unit/')
    cells = re.findall(r'^(DFFE|MULTALU36X18)\s+' + prefix + r'(\w+)\s*\((.*?)\);',
                       net, re.MULTILINE | re.DOTALL)
    if sorted(n for _, n, _ in cells) != ['halfProduct', 'halfProduct_1', 'lowReg_s0']:
        raise ValueError('Unexpected multiplier or select registers')
    enables = set()
    for kind, name, ports in cells:
        enables.add(re.search(r'\.CE\(([^)]+)\)', ports)[1].strip())
        if kind == 'DFFE':
            continue
        for reg in ('AREG', 'BREG', 'CREG', 'PIPE_REG', 'OUT_REG'):
            enabled = name == 'halfProduct_1' and reg in ('CREG', 'PIPE_REG')
            pattern = 'defparam ' + prefix + name + rf"\s+\.{reg}=1'b{int(enabled)};"
            if not re.search(pattern, net):
                raise ValueError(f'Incorrect {name} {reg}')
    if len(enables) != 1 or enables & {'VCC', 'GND'}:
        raise ValueError(f'Unexpected clock enables: {enables}')
    print('PASS shared clock enable and DSP registers', *enables)
    xml = ET.parse(build / 'impl/gwsynthesis/MuraxV4_syn_rsc.xml')
    cpu = xml.find(".//SubModule[@name='system_cpu']")
    print('CPU LUT/FF/ALU', *(cpu.attrib['T_'+k].split('(')[0] for k in ('Lut','Register','Alu')))
    report = (pnr / 'MuraxV4.rpt.txt').read_text()
    for line in report.splitlines():
        if re.match(r'^\s*(--LUT,ALU,ROM16|CLS|Register|BSRAM|DSP)\s+\|', line):
            print(line.strip())
    html = (pnr / 'MuraxV4_tr_content.html').read_text()
    fmax = re.search(r'>sys_clk</td>\s*<td>[^<]*\(MHz\)</td>\s*<td[^>]*>([\d.]+)\(MHz\)', html)
    violations = re.findall(r'Numbers of (?:Setup|Hold) Violated Endpoints</td>\s*<td[^>]*>(\d+)', html)
    if not fmax or len(violations) != 2:
        raise ValueError('Missing timing summary')
    print('sys_clk MHz', fmax[1], 'Setup/Hold violations', *violations)
    if any(map(int,violations)) or float(fmax[1]) < 27:
        print('WARNING: not timing-clean at 27 MHz. Hardware operation at 27 MHz is not guaranteed.')

if __name__ == '__main__':
    check(Path(sys.argv[1]))
