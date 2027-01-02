"""Rebuild timing exceptions from routed logic and reject unsafe mutations."""
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'script/fpga'))
from auto_proof import generate, env, phase, Net, CPU, RF
from auto_sta import verify_placement, SDC, design, timing, require, detail


def replay(script):
    return subprocess.run(['z3','-in'], env=env(), input=script, text=True,
                          capture_output=True, check=True).stdout.split()


def verify(src, dst):
    info = json.loads((dst/'summary.json').read_text())
    rvi27 = info.get("layout") == "rvi27"
    irq_layout = info.get("layout") == "rvi_irq"
    rvc25 = info.get("layout") == "rvc25"
    rvc_irq = info.get('layout') == 'rvc_irq'
    guide = src
    if rvc_irq:
        from rvc_irq import specialize
        guide = dst/'guide'
        with tempfile.TemporaryDirectory(dir=dst.parent) as temp:
            expected = specialize(src, Path(temp)/'mret')
        for project in (guide, dst):
            require((project/'MuraxJtag.v').read_text() == expected, 'Unexpected IRQ RTL')
            for f in (src/'rtl').rglob('*.v'):
                require(f.read_bytes() == (project/f.relative_to(src)).read_bytes(), 'Board RTL changed')
    verify_placement(guide, dst, rvi27, irq_layout, rvc25, rvc_irq)
    if rvc25 or rvc_irq:
        require(info['route_option'] == 1 and 'set_option -route_option 1' in
                (dst/'build_gowin.tcl').read_text().splitlines(), 'Unexpected RVC routing mode')
    if rvi27 or irq_layout or rvc25 or rvc_irq:
        report = timing(dst)
        target = info['requested_mhz'] if irq_layout or rvc_irq else (25 if rvc25 else 27)
        require(info['detail'] == detail(dst) and abs(report['mhz'] - target) < 0.001 and
                report['violations'] == {'Setup':0, 'Hold':0} and
                min(report['setup'], report['hold'], info['detail']['sys_net_slack']) >= 0 and
                info['detail']['html_mhz'] >= target, 'Timing replay failed')
    require(info['measured'] == timing(dst) and info['original'] == timing(src), 'Stale timing')
    vo = design(dst,'vo').read_text()
    proof = dst/'proof'
    sdc = (dst/SDC).read_text()
    actual = info['requested_mhz'] if irq_layout or rvc_irq else info['measured']['mhz']
    mhz = 25 if 'FazyFetch_base_1_' in vo else 27
    if rvc_irq or irq_layout:
        require(mhz == (25 if rvc_irq else 27) and 20 <= actual <= mhz, 'IRQ clock mismatch')
    else:
        require(actual in (20, mhz), 'Clock mismatch')
    def regenerate(text, directory):
        rule = generate(text, mhz, directory)
        if actual != mhz:
            rule = rule.replace(f'{1000/mhz:.3f} [get_pins {{pll_inst/CLKOUTD}}]',
                                f'{1000/actual:.3f} [get_pins {{pll_inst/CLKOUTD}}]')
        return rule

    for name in ('phase','pc','decode'):
        script = (proof/(name+'.smt2')).read_text()
        require(replay(script)[-1] == 'unsat','Replay failed for '+name)
        if name != 'phase':
            # Enable every candidate including the live inputs.
            broad = re.sub(r'\(not (v\d+)\)', r'\1', script.split('(check-sat-assuming ')[1])
            bad = script.split('(check-sat-assuming ')[0]+'(check-sat-assuming '+broad
            require(replay(bad) == ['sat'], 'Vacuous proof: all paths exempt')
    pc = json.loads((proof/'pc.json').read_text())
    physical = sdc.replace('__H__','/')
    rules = [r for r in physical.splitlines() if r.startswith('set_false_path -setup')]
    require(len(rules)==1 and '-through' in rules[0] and '-hold' not in rules[0], 'Broad setup waiver')
    require('set_max_delay' not in sdc, 'Unexpected fixed delay')
    require(set(re.search(r'-through \[get_pins \{([^}]+)',rules[0])[1].split())==set(pc['selected']),
            'Exception group differs from certificate')
    with tempfile.TemporaryDirectory(dir=dst.parent) as tmp:
        root = Path(tmp)
        require(regenerate(vo,root/'fresh') == sdc, 'Final netlist regenerated different rules')
        # Rename one internal instance, including its defparam. No change to FF/RAM boundary.
        pin = pc['selected'][0]
        old = pin.rsplit('/',1)[0]
        new = CPU+'renamed_auto_sta'
        def spelling(x):
            return x.replace('/','__H__') if '__H__' in vo else x
        renamed, count = re.subn(re.escape(spelling(old))+r'(?=\s|\.)',spelling(new),vo)
        require(count > 0, 'Bad rename fixture')
        shifted = regenerate(renamed,root/'renamed').replace('__H__','/')
        require(new+'/' in shifted and old+'/' not in shifted,'Stale rule after rename')
        net = Net(vo.replace('__H__','/'))
        port = next(p for n,(k,p) in net.cells.items() if n.startswith(RF) and k=='SDPB')
        port['CEB'] = 'GND'
        try:
            phase(net,mhz==25,root)
        except ValueError as failure:
            require('phase.smt2:' in str(failure), 'Unexpected phase failure')
        else:
            raise AssertionError('Broken RF issue accepted')
    print(dst.name, 'PASS: fixed placement, regenerated SDC, joint UNSAT, rename, over-cut SAT, RF mutation',
          flush=True)


if __name__ == '__main__':
    if len(sys.argv)<3:
        raise SystemExit('auto_sta_test.py REFERENCE_BUILD_ROOT RESULT_DIR ...')
    for target in map(Path, sys.argv[2:]):
        verify(Path(sys.argv[1])/target.name, target)
