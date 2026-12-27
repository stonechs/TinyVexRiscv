"""Check the eight mapped byte selectors and board timing on the release build."""
import re
import sys
from pathlib import Path


def check_muxes(vo):
    cells = {}
    for level, name, body in re.findall(
            r'^MUX2_LUT([56])\s+\\murax/system_cpu/(wideMux_\d+)\s+\((.*?)\);',
            vo, re.M | re.S):
        ports = {key: net.replace(' ', '').lstrip('\\')
                 for key, net in re.findall(r'\.(\w+)\(([^)]+)\)', body)}
        cells[name] = (level, ports)
    # The release generator instantiates the three muxes of each bit in
    # lane, DSP, result order. Fail if a new elaboration changes this map.
    for i in range(8, 16):
        index = 37 + 3 * (i - 8)
        (l1, lane), (l2, dsp), (l3, result) = (
            cells[f'wideMux_{index + n}'] for n in range(3))
        cpu = 'murax/system_cpu/'
        if ((l1, l2, l3) != ('5', '5', '6') or
                lane['I0'] != f'murax/gowinLut_{i-1}_F' or
                lane['I1'] != f'murax/gowinLut_{i+15}_F' or
                lane['S0'] != cells['wideMux_37'][1]['S0'] or
                dsp['I0'] != f'{cpu}execute_AreaMul_unit_writeData[{i}]' or
                dsp['I1'] != 'GND' or dsp['S0'] != 'GND' or
                result['I0'] != dsp['O'] or result['I1'] != lane['O'] or
                result['S0'] != cpu + 'memory_AreaDBus_takeUpper'):
            raise ValueError(f'Unexpected mapped byte selector at bit {i}')


def check_timing(html):
    for kind in ('Setup', 'Hold'):
        match = re.search(rf'Numbers of {kind} Violated Endpoints</td>\s*<td>(\d+)</td>', html)
        if not match or int(match[1]):
            raise ValueError(f'Missing or failing {kind} summary')
    clock = re.search(r'<td>sys_clk</td>\s*<td>[^<]*\(MHz\)</td>\s*<td[^>]*>([\d.]+)\(MHz\)', html)
    if not clock or float(clock[1]) < 27:
        raise ValueError('Missing sys_clk Fmax or Fmax below 27 MHz')
    # Check each maximum delay independently. Gowin may report a different
    # path in the global clock summary when several groups share endpoints.
    paths = re.findall(r'<h4>Timing Path Constraint\[\d+\]: set_max_delay ([^<]+) ([\d.]+)</h4>'
                       r'\s*<h3>Path1</h3>.*?Slack</td>\s*<td>([-\d.]+)</td>', html, re.S)
    for name in ('system_spRam/', 'system_apbBridge/', 'execute_AreaMul_unit/'):
        group = [37.037 - float(limit) + float(slack)
                 for path, limit, slack in paths if name in path]
        if not group or min(group) < -1e-6:
            raise ValueError(f'Missing path or negative board margin for {name}')
    return clock[1]


def check(build):
    pnr = build / 'impl/pnr'
    check_muxes((pnr / 'MuraxV4.vo').read_text())
    mhz = check_timing((pnr / 'MuraxV4_tr_content.html').read_text())
    print(f'PASS mapped load bits 8..15 and 27 MHz paths, Fmax {mhz} MHz')


if __name__ == '__main__':
    check(Path(sys.argv[1]))
