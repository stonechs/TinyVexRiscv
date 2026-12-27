"""Count mapped CPU flip-flops by register name in a Gowin PnR netlist."""
import argparse
from collections import Counter
from pathlib import Path
import json
import re

parser = argparse.ArgumentParser()
parser.add_argument('netlist', type=Path)
args = parser.parse_args()
text = args.netlist.read_text(errors='replace')
cells = re.findall(r'(?m)^(DFF\w*)\s+(\S+)\s*\((.*?)\);', text, re.S)
groups = Counter()
for _, name, _ in cells:
    if 'system_cpu/' not in name:
        continue
    name = name.split('/')[-1].lstrip('\\')
    name = re.sub(r'_s\d+$', '', name)
    name = re.sub(r'_\d+$', '', name)
    groups[name] += 1
if not groups:
    raise SystemExit('No CPU flip-flops found')
print(json.dumps({'cpu_ff': sum(groups.values()), 'groups': dict(groups.most_common())}, indent=2))
