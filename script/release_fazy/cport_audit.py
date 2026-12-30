"""Audit the ten middle C bits in Gowin 1.9.11.03 MuraxV4.vo files.

Count only LUTs inside execute_FazyMul_unit. Stop at DSP and hierarchy
boundaries. Shared logic is counted once, even if it drives all ten bits.
"""
from collections import Counter
from pathlib import Path
import re
import sys


def upper_inputs(text):
    buses = re.findall(r'^MULTALU36X18 [^\n]*?/upper\s+\(.*?\.C\(\{(.*?)\}\)', text, re.S | re.M)
    if len(buses) != 1:
        raise ValueError("Expected one upper C bus")
    nets = []
    for token in buses[0].replace(' ', '').split(','):
        part = re.fullmatch(r'(.*)\[(\d+):(\d+)\]', token)
        if part:
            nets.extend(f'{part[1]}[{i}]' for i in range(int(part[2]), int(part[3])-1, -1))
        else:
            nets.append(token)
    if len(nets) != 54:
        raise ValueError("Expected C[53:0]")
    return nets[5:15]


def audit(path):
    text = path.read_text()
    drivers = {}
    pattern = r'^(LUT[1-4]|MUX2_LUT[56]) (\S+)\s+\((.*?)\);'
    for kind, name, body in re.findall(pattern, text, re.S | re.M):
        if '/execute_FazyMul_unit/' not in name:
            continue
        pins = dict(re.findall(r'\.(\w+)\((.*?)\)', body.replace(' ', '')))
        is_lut = kind.startswith('LUT')
        out = pins.pop('F' if is_lut else 'O')
        drivers[out] = (name, is_lut, list(pins.values()))

    def cone(net):
        if net not in drivers:
            return set()
        name, is_lut, inputs = drivers[net]
        local = {name} if is_lut else set()
        return local.union(*(cone(wire) for wire in inputs))

    counts = Counter()
    for wire in upper_inputs(text):
        if wire not in drivers:
            raise ValueError(f'Unrecognized C driver {wire}')
        counts.update(cone(wire))
    single = sum(n == 1 for n in counts.values())
    print(path, 'single', single, 'shared', len(counts)-single, 'total', len(counts))


if __name__ == '__main__':
    if not sys.argv[1:]:
        raise SystemExit('Usage: python cport_audit.py PATH_TO_MuraxV4.vo [...]')
    for arg in sys.argv[1:]:
        audit(Path(arg))
