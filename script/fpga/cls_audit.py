"""Estimate AsicNano CPU CLS from a routed Gowin 1.9.11.03 GW1NSR-4C design.

Usage: python script/fpga/cls_audit.py BUILD/impl/pnr NEW.csv
The DB layout is empirical. Check every instance type and the locations in
the timing report before reporting an estimate. The PNR total is authoritative.
"""
from collections import Counter, defaultdict
import csv
from pathlib import Path
import re
import struct
import sys

if len(sys.argv) != 3 or not __debug__:
    raise SystemExit(__doc__)
p = Path(sys.argv[1])
out = Path(sys.argv[2])
stem = 'MuraxV4'
b = (p / (stem+'.db')).read_bytes()
s = (p / (stem+'.vo')).read_text()
t = (p / (stem+'_tr_content.html')).read_text()
report = (p / (stem+'.rpt.txt')).read_text()
assert 'V1.9.11.03' in report and 'GW1NSR-4C' in report
total = int(re.search(r'CLS\s*\|\s*(\d+)',report)[1])
types = {21:'LUT1',22:'LUT2',23:'LUT3',24:'LUT4',33:'MUX2_LUT5',34:'MUX2_LUT6',
         35:'MUX2_LUT7',36:'MUX2_LUT8',50:'DFF',52:'DFFC',54:'DFFCE',56:'DFFE',
         60:'DFFPE',62:'DFFR',64:'DFFRE',66:'DFFS',68:'DFFSE',88:'SP',106:'ALU',
         115:'IBUF',116:'OBUF',174:'GW_JTAG',198:'PLLVR',199:'SDPB'}
a = re.findall(r'(?m)^(\w+) (\\?\S+)\s+\(\s*$',s)
v = [(k,n.lstrip('\\')) for k,n in a if k not in ('VCC','GND','GSR','INV')]
assert len(v) == struct.unpack_from('<I',b)[0]
bucket = defaultdict(lambda:[[],[]])
coords = {}
for i,(typ,n) in enumerate(v):
    # Empirical layout for this device and software release only.
    seq,idx,k,y,x,j,u = struct.unpack_from('<IIHHHHI',b,16+20*i)
    assert seq==i and types[k]==typ, (i,typ,k)
    if k in (88,115,116,174,198,199):
        continue
    assert 0<=j<8 and n not in coords
    loc = f'R{y}C{x}[{j//2}]'
    pin = 'AB'[j%2]
    coords[n] = f'{loc}[{pin}]'
    cpu = n.startswith('murax/system_cpu/')
    bucket[y,x,j//2][int(cpu)].append((pin,typ,n))
checks = {}
for loc,n in re.findall(r'<td>(R\d+C\d+\[\d+\]\[[AB]\])</td>\s*<td[^>]*>([^<]+)</td>',t):
    if n not in coords: n=n.rsplit('/',1)[0]
    assert coords.get(n)==loc, (n,coords.get(n),loc)
    checks[n] = loc
assert any(n.startswith('murax/system_cpu/') for n in checks) and total >= len(bucket)
print('records',len(v),'timing matches',len(checks),
      'CPU matches',sum(n.startswith('murax/system_cpu/') for n in checks))
print('report',total,'located',len(bucket),'unattributed',total-len(bucket))
def tags(cells):
    return '+'.join(sorted(set('MUX' if k.startswith('MUX') else 'FF' if k.startswith('DFF')
                                else 'ALU' if k=='ALU' else 'LUT' for _,k,n in cells)))
def items(cells):
    return ' | '.join(f'{pin} {typ} {n}' for pin,typ,n in sorted(cells))
counts=Counter()
with out.open('x',newline='',encoding='utf-8-sig') as f:
    w=csv.writer(f)
    w.writerow(['CLS','归属（按已定位实例）','CPU类型','外围类型','CPU 实例','外围实例','时序报告交叉验证的实例'])
    for (y,x,g),(per,cpu) in sorted(bucket.items()):
        owner = '共用' if per and cpu else '仅CPU' if cpu else '仅外围'
        counts[owner]+=1
        w.writerow([f'R{y}C{x}[{g}]',owner,tags(cpu),tags(per),items(cpu),items(per),
                    ' | '.join(n for _,_,n in per+cpu if n in checks)])
exclusive = counts['仅CPU']
shared = counts['共用']
print('CPU exclusive', exclusive, 'shared', shared, 'CPU incl shared', exclusive + shared)
print('shared by CPU resource', Counter(tags(cpu) for per,cpu in bucket.values() if cpu and per))
print('excluded', Counter(k for k,n in a if k in ('VCC','GND','GSR','INV')))
