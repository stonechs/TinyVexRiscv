"""Check the measured GE matrix, fixed input hashes, proofs and benchmarks."""
import csv
import json
from pathlib import Path
import sys

from ge_decode import assemble, setup, RUNS
from ge_fa import CELLS
from ge_run import STAGES, ROOT, EXTRA, TECHS, SAT, DEFAULT
from nangate45 import LIBRARIES, MACROS
from unified_report import digest

DOC=Path('docs/asic_reports')
CASES=STAGES+('Afa','Bfa','Efa','Enofa','Enosat','E0opt','Efullopt','F','Aopt','Bopt')
SINGLE=EXTRA+('Afa','Enofa','Enosat','E0opt','Efullopt')
VERIFIED=('Afa','Enosat','Efullopt','F','Aopt','Bopt')


def load(path):
    return json.loads(path.read_bytes())


def check_decode():
    m,_=setup('E')
    base=load(RUNS/'dcShort.json')
    exact=m.evaluate(base)[2]
    for key in STAGES[2:]:
        out=ROOT/key
        assert 'no model found: SUCCESS' in (out/'sat.log').read_text()
        dec=(out/'decoder.v').read_text()
        assert dec.count("1'bx")==57*(key=='C')
        assert assemble(m,dec)==(out/'D6.v').read_text()
        if key.startswith('E'):
            net=load(out/'network.json')
            y=m.evaluate(net)[2]
            if key in ('E0','Efull'):
                assert y==exact
            assert y[39]==y[42]
    assert digest(ROOT/'C/concrete.v')==digest(ROOT/'C0/concrete.v')
    for key in 'CDE':
        result=load(ROOT/f'sim_{key}/results.json')['ge_'+key]
        assert all(result[t].startswith('PASS') for t in ('routed_iram_tb','routed_rvc_tb'))
    assert result['o3_coremark']==dict(cycles=700598,elapsed=730287)
    assert result['o3_dhrystone_100']==dict(cycles=73826,elapsed=77449)


def read_case(key,t):
    path=ROOT/key/t
    a=load(path/'area.json')
    assert a['liberty_sha256']==LIBRARIES[t]['sha256'] and a['excluded_board_macros']==MACROS
    src=key if key in STAGES else a['source']
    for name,h in a['inputs_sha256'].items():
        assert digest(ROOT/src/name)==h,(src,name)
    ref='MuraxJtag.v' if src=='A' else 'D6.v'
    row=dict(stage=key,library=t,input=src,sha256=a['inputs_sha256'][ref])
    fa=key not in STAGES and key!='Enofa'
    if fa:
        assert 'no model found: SUCCESS' in (path/'fa_proof.log').read_text()
    if key in VERIFIED:
        assert a['cec'] and (path/'cec.log').read_text().count('Networks are equivalent')==4
    if key not in STAGES:
        screen=load(ROOT/'screen'/t/'choices.json')
        choice=screen['choice']
        assert choice==min(screen['abc_comb_area'],key=screen['abc_comb_area'].get)
        seq=screen['recipes'][choice]
        expected=DEFAULT if key in ('Afa','Bfa','Efa') else seq.replace(SAT,'') if key=='Enosat' else seq
        assert a['script']==expected
    for mode in ('logic','with_rf'):
        data=load(path/(mode+'.json'))
        cpu=data['modules']['\\VexRiscv']
        counts=cpu['num_cells_by_type']
        assert counts.get(CELLS[t][0],0)==32*fa
        assert counts.get('$mem_v2',0)==int(mode=='logic')
        if mode=='logic':
            assert sum(n for k,n in counts.items() if k.startswith(('DFF','sky130_fd_sc_hd__df')))==50
        for scope,stat in [('cpu',cpu),('soc',data['design'])]:
            unit=a.get('min_nand2_um2',a['nand2_um2'])
            total=a[mode][scope]['total_ge']
            assert abs(total-stat['area']/unit)<0.006
            row[mode+'_'+scope]=round(total)
    if key in ('A','B'):
        old,label=('c4_boolean','A') if key=='A' else ('dc8','Short')
        with (DOC/('asic_v6.1.4_'+old+'.csv')).open() as f:
            baseline=next(r for r in csv.DictReader(f) if r['name']==label)
        assert baseline['sha256']==row['sha256']
        for k,v in row.items():
            if k.startswith(('logic_','with_rf_')):
                assert int(baseline[t+'_'+k])==v
    return row


def main():
    check_decode()
    rows=[read_case(k,t) for k in CASES for t in (TECHS[:1] if k in SINGLE else TECHS)]
    assert next(r for r in rows if r['stage']=='F' and r['library']=='saed32')['logic_cpu']<1800
    csv_path=DOC/'asic_v6.1.4_ge.csv'
    if sys.argv[1:]==['--write']:
        with csv_path.open('w',newline='') as f:
            writer=csv.DictWriter(f,fieldnames=rows[0],lineterminator='\n')
            writer.writeheader()
            writer.writerows(rows)
    with csv_path.open() as f:
        assert list(csv.DictReader(f))==[{k:str(v) for k,v in r.items()} for r in rows]
    print('PASS',len(rows),'mappings, both RF modes, decoder SAT, FA, ABC CEC and benchmarks')


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Enable assertions')
    main()
