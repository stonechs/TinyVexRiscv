"""Rebuild the per-candidate ledger from mapped netlists and immutable inputs."""
from collections import Counter
import contextlib
import csv
import hashlib
import io
from pathlib import Path
import re
import sys
from mux_space import read_gold,edit
from mux_run import normalized,patch_for
from rvc_dc_route import measure,check,SDC,PNR,Net,CPU


def audit(base,truth,root):
    gold=read_gold(base)
    reference=normalized(gold)
    results=[]
    for f in sorted(root.glob('*/*/data.csv')):
        d=f.parent
        if not (d/'steps.csv').exists():
            raise ValueError(f'unfinished run {d}')
        with (d/'steps.csv').open() as file:
            name,cost,fields,sat,old=next(csv.reader(file))
        assert name==d.name and sat=='pass'
        test=(d/'MuraxJtag.v').read_text()
        assert test==edit(gold,patch_for(name,truth/'covers.csv'))
        assert normalized(test)==reference
        for path in ('build_gowin.tcl','MuraxV4.8.44.gprj','gw_jtag.v',SDC,SDC.with_suffix('.cst')):
            assert (d/path).read_bytes()==(base/path).read_bytes()
        for img in base.glob('MuraxJtag.v*.bin'):
            assert (d/img.name).read_bytes()==img.read_bytes()
        success='no model found: SUCCESS'
        assert success in (d/'integrate.log').read_text()
        assert (d/'check.log').read_text().count(success)==(2 if fields=='strict' else 1)
        with contextlib.redirect_stdout(io.StringIO()):
            data=measure(d)
            try:
                check(d,16,'rvc',True)
                status='pass'
            except ValueError as e:
                status='ValueError '+str(e)
        assert status==old,(d,status,old)
        v=Net((d/PNR/'MuraxV4.vo').read_text())
        counts=Counter(k for n,(k,p) in v.cells.items() if n.startswith(CPU))
        assert not any(k.startswith(('MULT','PADD','ALU54')) for k,p in v.cells.values())
        rpt=(d/PNR/'MuraxV4.rpt.txt').read_text()
        whole_ff=int(re.search(r'Register\s*\|\s*(\d+)',rpt)[1])
        alu=int(re.search(r'(\d+) ALU,',rpt)[1])
        ram=int(re.search(r'BSRAM\s*\|\s*(\d+)',rpt)[1])
        assert (data[8],whole_ff,counts['ALU'],alu,counts['SDPB'],ram)==(50,178,32,67,2,8)
        extra=[whole_ff,counts['ALU'],alu,counts['SDPB'],ram,0,0,
               data[4]+counts['ALU']+data[9],data[5]+alu+data[10],hashlib.sha256(test.encode()).hexdigest()]
        results.append([d.parent.name,cost,fields,sat,status]+data+extra)
    if not results:
        raise ValueError('no routed designs')
    with f.open() as src, (root/'results.csv').open('w',newline='') as dst:
        w=csv.writer(dst)
        w.writerow(['batch','control_lut4','field_equiv','cpu_sat','audit']+next(csv.reader(src))+
                   'ff cpu_alu alu cpu_bsram bsram cpu_dsp dsp cpu_sum soc_sum sha256_lf'.split())
        w.writerows(results)
    print(len(results),'builds,',len(set(r[-1] for r in results)),'unique RTLs',Counter(r[4] for r in results))


if __name__=='__main__':
    audit(*map(Path,sys.argv[1:]))
