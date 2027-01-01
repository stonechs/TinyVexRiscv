"""Replay F2 exception proofs and reject an overly broad JALR exception."""
from pathlib import Path
import json
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'script/asic'))
from rvc_care import env
from rvc_sat_sta import Rails, generate, neg
from state6_timing import BASE, CPU, IR, PNR, SDC, Net, bits, require


def z3(text):
    result = subprocess.run(['z3', '-in'], input=text, capture_output=True,
                            env=env(), text=True, check=True)
    return result.stdout.strip()


def check(folder):
    view = folder / 'audit'
    vo = (view / PNR / 'MuraxV4.vo').read_text()
    record = json.loads((folder / 'proof/pins.json').read_text())
    stage = record['stage']
    require(z3((folder / 'proof/joint.smt2').read_text()) == 'unsat', 'Replay failed')
    rule = generate(vo, stage)
    require((view / SDC).read_text().endswith(rule), 'Saved rule differs from proof')
    require(all(p in rule for p in record['selected']), 'Missing through pin')
    require('-hold' not in rule and '-through' in rule, 'Bad exception scope')

    # Alter an actual instance name in memory only. It must be rediscovered.
    old = record['selected'][0].rsplit('/', 1)[0]
    new = CPU + 'renamed_for_regression'
    renamed = vo.replace(old + ' ', new + ' ')
    require(renamed != vo and new not in vo, 'Bad rename fixture')
    require(new + '/' in generate(renamed, stage), 'Stale instance name')

    # Fixture for PC13 F2, independent of the actual STA path ordering.
    # EX state 4 advances to redirect state 3 for JALR x0,0(x1).
    net = Net(vo)
    def example(state):
        values = {'GND': 0, 'VCC': 1, 'loader_status[4]': 0,
                  'murax/resetCtrl_systemReset': 0, 'murax/system_instructionRspValid': 0}
        values.update({w: state >> i & 1 for i, w in enumerate(net.q)})
        for bus, value in [('system_instructionRam_io_loaderRead', 0x8067),
                           (CPU+'RegFilePlugin_regFile_spinal_port0', 0x3fe),
                           (BASE, 0), ('murax/system_cpu_storeSource', 0)]:
            values.update({f'{bus}[{i}]': value >> i & 1 for i in range(32)})
        return values

    ex = net.trace(example(4))
    mem = net.trace(example(3))
    bank = net.cells[IR+'1'][1]
    ad11 = list(bits(bank['AD']))[::-1][11]
    use = CPU+'execute_FazySrc_useA'
    late = net.trace({**example(3), use: ex(use)[0]})
    require([ex(use)[0], mem(use)[0], mem(bank['CE'])[0], mem(ad11)[0], late(ad11)[0]]
            == [0, 1, 1, 1, 0], 'Expected a real JALR address dependency')
    model = Rails(net, feedback=stage in ('feedback', 'full'), full=stage == 'full')
    live, = [pin for pin, (q, w, _) in model.arcs.items() if w == use
             and q in net.logic and net.q[0] in net.logic[q][1]]
    require(live not in record['selected'], 'JALR path cut')
    settings = [v if pin == live else neg(v) for pin, v in model.switches.items()]
    test = model.smt + ['(assert ' + model.bad + ')',
                        '(check-sat-assuming (' + ' '.join(settings) + '))', '(exit)']
    require(z3('\n'.join(test)+'\n') == 'sat', 'Expected SAT for the live JALR input')
    print(folder, 'PASS: joint UNSAT, remapping, JALR hazard SAT, live pin', live)


if __name__ == '__main__':
    if not sys.argv[1:]:
        raise SystemExit('Expected a routed SAT experiment directory')
    for arg in sys.argv[1:]:
        check(Path(arg))
