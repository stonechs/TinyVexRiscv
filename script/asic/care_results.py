"""Recheck every routed candidate against its immutable reference before reporting."""
import contextlib
import csv
import io
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import sys
from care_run import masks,validate,SDC
from rvc_dc_route import measure,check


def audit(base,table,root):
    rtl=(base/'MuraxJtag.v').read_text()
    cert=masks(table)
    destinations=[f.parent for f in sorted(root.glob('*/*/data.csv')) if (f.parent/'steps.csv').is_file()]
    def verify(d):
        test=(d/'MuraxJtag.v').read_text()
        assert (d/SDC).read_bytes()==(base/SDC).read_bytes()
        for path in ('build_gowin.tcl',SDC.with_suffix('.cst')):
            assert (d/path).read_bytes()==(base/path).read_bytes()
        stage='B' if d.parent.name=='before' else 'C'
        validate(rtl,test,d,[0]*len(cert) if stage=='B' else cert)
        return stage,d
    with ThreadPoolExecutor(2) as pool:
        seen=list(pool.map(verify,destinations))
    with (root/'results.csv').open('w',newline='') as f:
        writer=csv.writer(f)
        writer.writerow(['masks','semantic_lut4','SAT','audit']+next(csv.reader((seen[0][1]/'data.csv').open())))
        for stage,d in seen:
            _,d_cost,_,_=next(csv.reader((d/'steps.csv').open()))
            with contextlib.redirect_stdout(io.StringIO()):
                data=measure(d)
                try:
                    check(d,16,'rvc',True)
                    status='pass'
                except ValueError as e:
                    status=str(e)
            writer.writerow([stage,d_cost,'pass',status]+data)
    print('Rechecked',len(seen),'routed builds')


if __name__=='__main__':
    audit(*map(Path,sys.argv[1:]))
