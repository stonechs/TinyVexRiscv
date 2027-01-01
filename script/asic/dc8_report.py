"""Check matched route, simulation and area inputs and collect reproducible measurements."""
import csv
import json
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

from dc8_care import WORK, ROOT, RUNS, REF
from dc8_search import setup
from joint8 import physical, context
from phase_stats import stats, HEADER, SDC
from symbol_care import count
from unified_report import digest, LIBRARIES

DOC = Path('docs/asic_reports')
NAME = 'asic_v6.1.4_dc8'
BASE = ROOT/'asic_v614_rvc_d6_soc'


def write(path,rows):
    with path.open('w',newline='') as f:
        w = csv.DictWriter(f, list(dict.fromkeys(k for r in rows for k in r)),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


def masks():
    m,_,_ = context('D2')
    rows = [dict(index=i,wire=w,rf=int(i in m.rf),D6=count(m.b,m.dc[i])) for i,w in enumerate(m.o)]
    for key in 'ABCDE':
        for kind in ('single','joint'):
            model,_ = setup(key,kind)
            for i,r in enumerate(rows):
                r[key+'_'+kind] = count(model.b,model.dc[i])
                if kind=='joint':
                    assert r[key+'_joint']<=r[key+'_single']
        with (WORK/key/'joint.csv').open() as f:
            for j,entry in enumerate(csv.DictReader(f)):
                r=rows[int(entry['index'])]
                assert r[key+'_joint']==int(entry['dc_words'])
                r[key+'_order']=j
    for key in ['D6',*[s+'_joint' for s in 'ABCDE']]:
        print(key, 'DC%', round(100*sum(r[key] for r in rows)/(57*2**32),4),
              'full-care',sum(not r[key] for r in rows),
              'RF%',round(100*sum(r[key] for r in rows if r['rf'])/(10*2**32),4),flush=True)
    out=ROOT/(NAME+'_masks.csv')
    write(out,rows)
    return out


def collect():
    with (DOC/'asic_v6.1.4_joint8.csv').open() as f:
        old = {r['name']:r for r in csv.DictReader(f)}
    evidence = [masks(),WORK/'C/induct.log']
    rows = []
    for key in ['D6','c20',*'ABCDEF','Short']:
        control = key in ('D6','c20')
        name = key if control else 'dc'+key
        folder = BASE if key=='D6' else RUNS/name
        view = folder/'audit'
        for f in (SDC,SDC.with_suffix('.cst')):
            assert (view/f).read_text()==(REF/f).read_text()
        assert digest(folder/'build_gowin.tcl')==digest(REF/'build_gowin.tcl')
        r = dict(zip(HEADER,stats(view),strict=True))
        ports = physical(view)
        r.update(name=key,depth=max(sum(ports,[])),ports='/'.join(''.join(map(str,p)) for p in ports),
                 sha256=digest(folder/('D6.v' if key=='D6' else 'MuraxJtag.v')))
        if control:
            ref = old['D6' if key=='D6' else 'D2_c20']
            for k in HEADER[1:]+['sha256','ports','depth']:
                assert str(r[k])==ref[k],(key,k)
            r.update(bench='archived',coremark_cycles=int(ref['coremark_cycles']),
                     dhrystone_cycles=int(ref['dhrystone_cycles']))
        else:
            meta = folder/'dc8.json'
            saved = json.loads(meta.read_text())
            for k in HEADER[1:]+['sha256']:
                assert r[k]==saved[k],(key,k)
            assert r['depth']<=8 and ports==saved['ports'] and r['audit']=='pass'
            result = ROOT/('full_'+key)/'results.json'
            tests = json.loads(result.read_text())['D2_'+name]
            assert all(tests[t].startswith('PASS ') for t in ('routed_iram_tb','routed_rvc_tb'))
            assert tests['o3_coremark']==dict(cycles=700598,elapsed=730287)
            assert tests['o3_dhrystone_100']==dict(cycles=73826,elapsed=77449)
            r.update(bench='rerun',coremark_cycles=700598,dhrystone_cycles=73826)
            evidence.extend([meta,result,folder/'MuraxJtag.v',view/'cls.csv'])
            for log in ('sat.log','export.log'):
                assert 'no model found: SUCCESS' in (view/log).read_text()
                evidence.append(view/log)
            evidence.extend(RUNS/(name+s) for s in ('.json','_score.json','_decoder.v','.v'))
            if key in 'ABCDE':
                evidence.extend(WORK/key/f for f in ('joint.json','single.json','joint.csv','proof.v'))
        r.update(delta_D6=r['pure']-170,delta_c20=r['pure']-169,
                 coremark_at_fmax=round(1e6*float(r['fmax'])/r['coremark_cycles'],3))
        if control or key in ('B','F','Short'):
            for tech,lib in LIBRARIES.items():
                path=folder/tech/'area.json'
                a=json.loads(path.read_text())
                assert a['source']=='d6' and a['inputs_sha256']['D6.v']==r['sha256']
                assert a['liberty_sha256']==lib['sha256']
                for mode in ('logic','with_rf'):
                    for scope in ('cpu','soc'):
                        r[f'{tech}_{mode}_{scope}']=round(a[mode][scope]['total_ge'])
                evidence.append(path)
        rows.append(r)
        print(key,r['pure'],r['cpu_cls'],r['cls'],r['slack'],r['fmax'],flush=True)
    out=ROOT/(NAME+'.csv')
    write(out,rows)
    zipfile=ROOT/'AsicNano-V6.1.4-DC8.zip'
    with ZipFile(zipfile,'w',ZIP_DEFLATED) as z:
        for f in [out,*evidence]:
            z.write(f,f.relative_to(ROOT))
    with ZipFile(zipfile) as z:
        assert z.testzip() is None
        print(len(z.namelist()),'files checked')


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Enable assertions')
    collect()
