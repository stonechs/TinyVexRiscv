"""Verify default policy, the SRAM model and actual Nangate45 build artifacts."""
import argparse
from contextlib import redirect_stdout, redirect_stderr
import hashlib
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from unittest.mock import patch

root = Path(__file__).resolve().parents[2]
script = root/'script/asic'
sys.path.insert(0, str(script))
import nangate45 as ng


def load(path):
    return json.loads(path.read_bytes())


def policy():
    with tempfile.TemporaryDirectory() as tmp:
        def options(*args):
            cmd = ['nangate45',tmp,'--lib',__file__,*args]
            with patch.object(sys,'argv',cmd), patch.object(ng,'evaluate') as run:
                with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                    ng.main()
                return run.call_args.args[0]
        default = options()
        assert not (default.no_repair or default.no_sta or default.sram_sweep)
        assert options('--no-repair').no_repair
        assert options('--no-sta').no_sta and options('--sram-sweep').sram_sweep
        for flags in [('--no-sta','--sram-sweep'),('--tech','saed32','--no-repair')]:
            try:
                options(*flags)
            except SystemExit as exc:
                assert exc.code == 2
            else:
                raise AssertionError(flags)
    models = load(script/'sram45_array.json')
    for key, words in [('RF',32),('DR',1024),('IR',2048)]:
        entries = [models[k][key] for k in ('0.05','0.1','0.2')]
        assert all(v['rows']*v['mux']==words and v['min_diff_v']>=0.12 for v in entries)
        a,b,c = [v['read_ns'] for v in entries]
        assert 0.2 < a < b < c
    print('PASS: default flags, option conflicts, 9 SRAM points')


def check(build, repaired, expect_sweep):
    import drive45 as drive
    out = build/'nangate45'
    report = load(out/'area.json')
    raw = load(out/'raw_area.json')
    cfg = report['drive']
    assert raw['inputs_sha256']==report['inputs_sha256']
    assert cfg['repair']==repaired and cfg['sweep']==expect_sweep
    assert cfg['views']==load(out/'drive/summary.json')
    assert cfg['driver_sha256']==hashlib.sha256((script/'sram45_dout.lib').read_bytes()).hexdigest()
    for mode in ('logic','with_rf'):
        d = out/'drive'/mode
        mapped = out/(mode+'_netlist.json')
        if cfg['sta']:
            proof = load(d/'proof.json')
            assert proof['netlist_sha256']==hashlib.sha256(mapped.read_bytes()).hexdigest()
            assert (d/'drive.tcl').read_text()==(script/'drive45.tcl').read_text()
            assert (d/'dout.lib').read_bytes()==(script/'sram45_dout.lib').read_bytes()
            assert subprocess.check_output(['z3','phase.smt2'],cwd=d,text=True).splitlines()==list(proof['results'].values())
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            (tmp/'mapped.json').write_bytes(mapped.read_bytes())
            subprocess.run([sys.executable,'-B',script/'sta_view.py',tmp],check=True,stdout=subprocess.PIPE)
            for scope in ('cpu','soc'):
                view = drive.View(tmp,scope)
                a = cfg['views'][mode][scope]
                assert abs(view.total()-raw[mode][scope]['area_um2'])<1e-5
                if repaired:
                    view.automatic()
                    assert a['cap_over']==0 and a['added_ge']>0
                else:
                    assert a['added_ge']==0 and not a['counts']
                view.write(tmp/'rebuilt.v')
                net = (d/(scope+'.v')).read_bytes()
                assert net==(tmp/'rebuilt.v').read_bytes()
                assert hashlib.sha256(net).hexdigest()==a['sha256']
                assert abs(view.total()-report[mode][scope]['area_um2'])<1e-5
                assert abs(view.total()/drive.area['NAND2_X1']-report[mode][scope]['total_ge'])<=.00501
                assert len(view.inputs)==a['data_pins']
                assert not any(line.split(' = ')[1][:-1] in view.inputs for line in view.tail)
                if mode=='logic':
                    assert sum(w.startswith('RF_Q_') for w in view.inputs)==64
                    assert re.search(rb'assign DR_storeSource_\d+ = ramout_RF_Q_\d+;',net) or scope=='soc' or not b'DR_storeSource_' in net
                if cfg['sta']:
                    result = drive.read_sta(d/'drive.log',scope,drive.models_for(expect_sweep))
                    assert result==a['timing']
                    assert result['models']['default']['hold25_ns'] >= 0
                    if repaired:
                        assert result['slew_pins']==0
                    if mode=='logic':
                        rf = result['rf_checks']
                        assert rf['read']['start'].startswith('RF_Q_')
                        assert rf['addr']['end'].startswith('RF_RD_ADDR_')
                        assert rf['write']['end'].startswith('RF_WR_')
                    if expect_sweep:
                        rates = [result['models'][k]['mhz'] for k in ('wire50','wire100','wire200','default','slow')]
                        assert rates==sorted(rates,reverse=True)
                if mode=='with_rf' and repaired and scope=='cpu':
                    # A buffer that no longer forwards its original signal must fail verification.
                    view.parts['tree1'][1]['A'] = "1'b0"
                    try:
                        view.verify()
                    except AssertionError:
                        pass
                    else:
                        raise AssertionError('broken buffer tree accepted')
    print('PASS:',build, 'repair',repaired, 'OpenSTA',cfg['sta'],'sweep',expect_sweep)
    return report


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    parser = argparse.ArgumentParser()
    parser.add_argument('--default',type=Path)
    parser.add_argument('--sweep',type=Path)
    parser.add_argument('--before',type=Path)
    parser.add_argument('--area',type=Path,nargs='+',default=[])
    parser.add_argument('--spice',action='store_true')
    args = parser.parse_args()
    policy()
    if args.spice:
        for suffix in ['array.json','dout.lib']:
            assert (root/'build/ram45'/suffix).read_text()==(script/('sram45_'+suffix)).read_text()
        print('PASS: SPICE outputs match stored model')
    os.environ.setdefault('NANGATE45_LIB',str(ng.LOCAL/'Vex/nangate45'/ng.LIBRARIES['nangate45']['file']))
    complete = []
    for build,repair,sweep in [(args.default,True,False),(args.sweep,True,True),(args.before,False,False)]:
        if build:
            r=check(build,repair,sweep)
            assert r['drive']['sta']
            complete.append(r)
    for r in complete[1:]:
        assert r['inputs_sha256']==complete[0]['inputs_sha256']
    if args.default and args.sweep:
        for mode in ('logic','with_rf'):
            for scope in ('cpu','soc'):
                a,b = [v['drive']['views'][mode][scope] for v in complete[:2]]
                assert a['sha256']==b['sha256']
                assert a['timing']['models']['default']==b['timing']['models']['default']
    for build in args.area:
        assert not check(build,True,False)['drive']['sta']
