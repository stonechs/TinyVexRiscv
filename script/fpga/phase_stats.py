"""Measure conventional and phase-aware decode cones, keeping all RF endpoints."""
from collections import Counter,defaultdict
from contextlib import redirect_stdout
import csv
from functools import lru_cache
import io
from pathlib import Path
import re
import sys
from state6_timing import Net,PNR,CPU,RF,SDC,RF25,check,bits

def stats(d, *, timing=None):
    v=Net((d/PNR/'MuraxV4.vo').read_text())
    pc,=[p['Q'] for n,(k,p) in v.cells.items() if n.startswith(CPU+'FazyFetch_base_1_') and k.startswith('DFF')]
    banks={f'system_instructionRam_io_loaderRead[{i}]' for i in range(32)}|{pc}
    state=set(v.q)|{'murax/system_instructionRspValid'}
    rf=[w for n,(k,p) in v.cells.items() if k=='SDPB' and n.startswith(RF)
        for w in bits(p['ADB']) if w not in ('GND','VCC')]
    assert len(rf)==10
    @lru_cache(None)
    def support(w):
        if w in banks: return 1
        if w in state: return 2
        if w in ('GND','VCC'): return 0
        if w not in v.logic: return 4
        n,pins,t=v.logic[w]
        if t is None: return 4
        mask=0
        for p in pins: mask|=support(p)
        return mask
    def count(kinds):
        nodes={w:n for w,(n,p,t) in v.logic.items() if support(w) in kinds}
        uses=set()
        inside=set(nodes.values())
        for n,(k,p) in v.cells.items():
            if n in inside: continue
            for port,s in p.items():
                if port not in ('Q','F','O','SUM','COUT','DO'):
                    uses.update(w for w in bits(s) if w in nodes)
        return [sum(v.cells[n][0].startswith('LUT') for n in inside),len(uses)]
    pure=count({1})
    extended=count({1,3})
    rpt=(d/PNR/'MuraxV4.rpt.txt').read_text()
    t=(d/PNR/'MuraxV4.tr').read_text()
    h=(d/PNR/'MuraxV4_tr_content.html').read_text()
    slack=float(re.search(r'Slack\s+: ([-0-9.]+)',t.split(': '+RF25)[1])[1])
    c=Counter(k[:3] for n,(k,p) in v.cells.items() if n.startswith(CPU))
    w=Counter(k[:3] for n,(k,p) in v.cells.items())
    with (d/'cls.csv').open(encoding='utf-8-sig') as f:
        cls=sum(bool(row[4]) for row in list(csv.reader(f))[1:])
    def num(p): return int(re.search(p,rpt)[1])
    assert not any(k.startswith(('MULT','PADD','ALU54')) for k,p in v.cells.values())
    assert 'no model found: SUCCESS' in (d/'phase.log').read_text()
    with redirect_stdout(io.StringIO()):
        try:
            if timing is None:
                check(d,16,'rvc',True)
            else:
                timing()
            status='pass'
        except ValueError as exc:
            if timing is not None:
                raise
            status=str(exc).split(':')[0]
    all_lut=num(r'(\d+) LUT,')
    alu=num(r'(\d+) ALU,')
    return [d.name,*pure,*extended,sum(support(x)==1 for x in rf),c['LUT'],all_lut,cls,
            num(r'CLS\s*\|\s*(\d+)'),c['DFF'],num(r'Register\s*\|\s*(\d+)'),c['ALU'],alu,
            c['MUX'],w['MUX'],c['SDP'],num(r'BSRAM\s*\|\s*(\d+)'),0,0,
            c['LUT']+c['ALU']+c['MUX'],all_lut+alu+w['MUX'],slack,round(500/(20-slack),3),
            re.findall(r'([\d.]+)\(MHz\)',h)[1],status]

HEADER='name pure outputs phase_luts phase_outputs pure_rf cpu_lut lut cpu_cls cls cpu_ff ff cpu_alu alu cpu_mux mux cpu_ram ram cpu_dsp dsp cpu_sum soc_sum slack rf_mhz fmax audit'.split()

def report(base,dirs):
    for root in dirs:
        with (root/'routed.csv').open('w',newline='') as f:
            writer=csv.writer(f)
            writer.writerow(HEADER)
            for p in sorted(root.glob('*/cls.csv')):
                d=p.parent
                for x in [SDC,SDC.with_suffix('.cst'),'build_gowin.tcl','MuraxV4.8.44.gprj']:
                    assert (base/x).read_bytes()==(d/x).read_bytes()
                row=stats(d)
                writer.writerow(row)
                print(*row[:10],*row[-3:])

if __name__=='__main__':
    report(Path(sys.argv[1]),list(map(Path,sys.argv[2:])))
