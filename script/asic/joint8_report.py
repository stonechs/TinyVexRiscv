"""Recount routed Joint8 designs and package matched evidence in build/."""
import csv
import json
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

from joint8 import ROOT, U, physical
from phase_stats import HEADER, SDC, stats
from unified_report import digest, LIBRARIES

DOC = Path('docs/asic_reports')
NAME = 'asic_v6.1.4_joint8'
REF = ROOT/'asic_v614_rvc_d6_soc'
AREA = {'D6', 'D2_c14', 'D2_c20'}
FULL = AREA | {'A_fast', 'E10_guard', 'D2_guard', 'D2_fold', 'D2_fast', 'D2_pool'}


def simulation(name, row):
    if name.endswith('_d6'):
        row['simulation'] = 'archived'
        return
    result = ROOT/('check_'+name)/'results.json'
    if name == 'D2_c20' and (ROOT/'full_D2_c20/results.json').exists():
        result = ROOT/'full_D2_c20/results.json'
    data = json.loads(result.read_text())[name]
    for test in ['routed_iram_tb', 'routed_rvc_tb']:
        assert data[test].startswith('PASS ')
    row['simulation'] = 'pass'
    if name in FULL:
        assert data['o3_coremark'] == dict(cycles=700598, elapsed=730287)
        assert data['o3_dhrystone_100'] == dict(cycles=73826, elapsed=77449)
        row.update(coremark_cycles=700598, dhrystone_cycles=73826)
    return result


def collect():
    with (DOC/'asic_v6.1.4_keep.csv').open() as f:
        old = {r['name']:r for r in csv.DictReader(f)}
    with (ROOT/'choices.csv').open() as f:
        donors = list(csv.DictReader(f))
    eligible = [r for r in donors if r['audit']=='pass' and int(r['initial_depth'])<=8]
    assert len(donors)==53 and len(eligible)==33
    groups = {r[k]:int(r[k+'_luts']) for r in eligible for k in ('guard','fold','fast')}
    choices = sorted(k for k,v in groups.items() if v < 170)
    assert len(groups)==31 and len(choices)==21
    rows, evidence = {}, [ROOT/'choices.csv']
    for key in ('E09','E25'):
        evidence.extend(U/key/f for f in ('keep.json','MuraxJtag.v'))
    stages = ['D6','A_d6','A_fast','E10_d6','E10_guard','D2_guard','D2_fold','D2_fast','D2_pool']
    for name in stages + ['D2_'+k for k in choices]:
        base, _, key = name.partition('_')
        folder = REF if name=='D6' else ROOT/base/'runs'/key
        view = folder/'audit'
        for f in [SDC, SDC.with_suffix('.cst')]:
            assert (view/f).read_text() == (U/'D2'/f).read_text()
        assert digest(folder/'build_gowin.tcl') == digest(U/'D2/build_gowin.tcl')
        row = dict(zip(HEADER, stats(view), strict=True))
        ports = physical(view)
        row.update(name=name, depth=max(sum(ports, [])), ports='/'.join(''.join(map(str,p)) for p in ports),
                   sha256=digest(folder/('D6.v' if name=='D6' else 'MuraxJtag.v')))
        assert row['pure_rf']==10
        if name in old:
            for field in HEADER+['sha256']:
                assert str(row[field]) == old[name][field], (name,field,row[field],old[name][field])
        else:
            saved = json.loads((folder/'joint8.json').read_text())
            for field in HEADER[1:]+['sha256']:
                assert row[field] == saved[field], (name,field)
            score = json.loads((folder.parent/(key+'_score.json')).read_text())
            assert ports == saved['ports'] and sorted(sum(ports, []))==sorted(score['rf'])
            assert row['depth']==score['depth']<=8 and row['pure']==score['luts']
            assert row['audit']==('Negative exception slack' if name=='D2_fold' else 'pass')
            for f in ('sat.log','export.log','phase.log'):
                assert 'no model found: SUCCESS' in (view/f).read_text()
            if key in groups:
                info = score['detail']
                assert row['pure']==groups[key]
                row.update(parent=info['origin'], donor=info['sources'][0][0], edits=len(info['steps']))
        row.update(delta_d6=row['pure']-170, accepted=int(row['depth']<=8 and row['audit']=='pass'))
        result = simulation(name, row)
        if name in AREA:
            evidence.extend([result,folder/'D6.v',view/'cls.csv'])
            if name!='D6':
                evidence.extend(folder.parent/(key+s) for s in ('.v','.json','_decoder.v','_score.json'))
                evidence.extend(view/f for f in ('export.log','sat.log','phase.log'))
                evidence.append(folder/'joint8.json')
            for tech, lib in LIBRARIES.items():
                path = folder/tech/'area.json'
                a = json.loads(path.read_text())
                assert a['source']=='d6' and a['liberty_sha256']==lib['sha256']
                assert a['inputs_sha256']['D6.v']==row['sha256']
                for mode in ('logic','with_rf'):
                    for scope in ('cpu','soc'):
                        row[f'{tech}_{mode}_{scope}'] = round(a[mode][scope]['total_ge'])
                evidence.append(path)
        rows[name] = row
        print(name,row['pure'],row['ports'],row['slack'],row['fmax'],flush=True)
    return rows, evidence


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Enable assertions')
    rows, evidence = collect()
    out = ROOT/(NAME+'.csv')
    with out.open('w', newline='') as f:
        writer = csv.DictWriter(f, list(dict.fromkeys(k for r in rows.values() for k in r)), lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows.values())
    with ZipFile(ROOT/'AsicNano-V6.1.4-Joint8.zip','w',ZIP_DEFLATED) as z:
        for path in [out,*evidence]:
            z.write(path,path.relative_to(ROOT))
