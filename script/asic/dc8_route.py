"""Independently route and prove a candidate against the D2 consumer model."""
import argparse
import json
from auto_d import prove_export
from dc8_care import REF, RUNS, WORK
from dc8_search import setup
from joint8 import physical, metrics
from phase_stats import HEADER, SDC
from rtl_d_mapped import run, audit, verify
from rtl_d_model import store
from unified_report import digest


def measure(key):
    name = 'dc'+key
    row = json.loads((RUNS/(name+'_score.json')).read_text())
    m,_ = setup(row['mask'])
    net = json.loads((RUNS/(name+'.json')).read_text())
    summary = metrics(m,net)
    assert all(row[k]==v for k,v in summary.items()) and row['depth']<=8
    dest = RUNS/name
    src = RUNS/(name+'.v')
    if not dest.exists():
        run(REF,dest,src)
    assert (dest/'MuraxJtag.v').read_text().replace('__H__','/')==src.read_text()
    view = dest/'audit'
    if not view.exists():
        audit(dest,REF)
    for f in [SDC, SDC.with_suffix('.cst')]:
        assert (view/f).read_text()==(REF/f).read_text()
    assert digest(REF/'build_gowin.tcl')==digest(dest/'build_gowin.tcl')
    ports = physical(view)
    assert sorted(sum(ports,[]))==sorted(row['rf'])
    prove_export(m,net,view,RUNS/(name+'_decoder.v'))
    result = dict(zip(HEADER,verify(m,view,net,WORK/row['mask']/'proof.v',strict=False),strict=True))
    assert result['pure']==row['luts'] and result['pure_rf']==10
    store(dest/'dc8.json',dict(**result,ports=ports,sha256=digest(dest/'MuraxJtag.v')))
    print(name,result,flush=True)


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Enable assertions')
    p = argparse.ArgumentParser()
    p.add_argument('stage')
    measure(p.parse_args().stage)
