"""PC13 phase invariants and setup-only SAT cuts for the routed board, all modes."""
import json
import re
import subprocess

from rvc_care import env
from rvc_sat_sta import Rails, solve, neg, both, either
from state6_timing import CPU, IR, RF, PC, BASE, Net, bits, constraints, require


def one(net, prefix, kind='DFF'):
    result, = (p for name,(k,p) in net.cells.items() if name.startswith(prefix) and k.startswith(kind))
    return result


def number(wires, value):
    return both(*(v if value >> i & 1 else neg(v) for i,v in enumerate(wires)))


def xor(a,b):
    return '(xor ' + a + ' ' + b + ')'


def check(script, expected, dest):
    dest.write_text('\n'.join(script)+'\n')
    run = subprocess.run(['z3', str(dest)], capture_output=True, text=True, env=env(), check=True)
    require(run.stdout.split() == expected, f'{dest}: {run.stdout.strip()} != {expected}')


def phase(net, rvc, dest):
    """Check an inductive superset, not a finite trace of selected instructions."""
    m = Rails(net)
    def v(w):
        return m.walk(w, controls=True)[1]
    def reg(p):
        return f'(ite {v(p.get("CE","VCC"))} {v(p["D"])} {v(p["Q"])})'
    # Rails already models address cuts. Disable every switch for the transition proof.
    regs = [net.cells[net.state[i]] for i in range(6)]
    require(all(k == 'DFFCE' and p['CLEAR']=='murax/resetCtrl_systemReset' for k,p in regs),
            'State reset changed')
    q = list(map(v,net.q))
    nxt = [reg(p) for _,p in regs]
    def valid(s):
        return either(s[5], *(number(s,x) for x in (0,2,3,4)))
    slot = both(neg(q[5]),neg(q[2]))
    reply = one(net,'murax/system_instructionRspValid')
    rsp = v(reply['Q'])
    issue = rsp
    bad = [neg(valid(nxt))]
    witnesses = [number(q,x) for x in (0,2,3,4,32,63)]
    if net.irq:
        active = v(one(net,CPU+'irqActive')['Q'])
        level = v(one(net,CPU+'areaInterrupt_buffercc/buffers_1')['Q'])
        wires = [f'system_instructionRam_io_loaderRead[{i}]' for i in range(32)]
        do = {w for n,(k,p) in net.cells.items() if n.startswith(IR) and k=='SP' for w in bits(p['DO'])}
        require(do.issuperset(wires), 'Unrecognized instruction banks')
        raw = list(map(v,wires))
        normal = number(raw,0x30200073)
        mret = normal
        if rvc:
            lane = v(one(net,BASE+'_1_')['Q'])
            swapped = number(raw[16:]+raw[:16],0x30200073)
            mret = f'(ite {lane} {swapped} {normal})'
            witnesses += [both(slot,rsp,active,mret,l) for l in (lane,neg(lane))]
        take = both(neg(active),level)
        leave = both(active,mret)
        issue = both(rsp,neg(take),neg(leave))
        pend = one(net,CPU+'FazyFetch_irqPending')
        bad.append(both(slot,rsp,xor(reg(pend),either(take,leave))))
        witnesses += [both(slot,rsp,a) for a in (take,leave,issue)]
    bad += [both(slot,xor(nxt[i],issue if i==2 else 'false')) for i in range(6)]
    rf = [p for n,(k,p) in net.cells.items() if n.startswith(RF) and k=='SDPB']
    require(len(rf)==2, 'RF copies')
    bad += [both(slot,xor(v(p['CEB']),issue)) for p in rf]
    # Physical CPU fetches and the RF read are impossible during EX, including
    # all 32 iterative states. Loader traffic remains outside the CPU contract.
    bad += [both(neg(slot),v(p['CEB'])) for p in rf]
    bad.append(both(neg(slot),v(reply['D'])))
    for name,(k,p) in net.cells.items():
        if name.startswith(BASE) and k.startswith('DFF'):
            bad.append(xor(v(p['CE']),v(reply['D'])))
    smt = m.smt + [f'(assert {neg(s)})' for s in m.switches.values()]
    smt.append('(assert '+valid(q)+')')
    for item in witnesses+[either(*bad)]:
        smt += ['(push)', '(assert '+item+')','(check-sat)','(pop)']
    check(smt, ['sat']*len(witnesses)+['unsat'],dest/'phase.smt2')


def pc_cuts(net, dest):
    m = Rails(net, feedback=True, full=True, board=True)
    q = [m.walk(w,controls=True)[1] for w in net.q]
    m.smt.append('(assert '+either(q[5],*(number(q,x) for x in (0,2,3,4)))+')')
    pins, all_pins = solve(m,'full')
    require(pins, 'No proved cuts')
    switches = [symbol if p in pins else neg(symbol) for p,symbol in m.switches.items()]
    smt = m.smt+['(assert '+m.bad+')','(check-sat-assuming ('+' '.join(switches)+'))']
    check(smt,['unsat'],dest/'pc.smt2')
    reachable = set().union(*(m.sources[m.arcs[p][0]] for p in pins))
    starts = sorted(m.start+m.ram+[p for w,p in m.extra.items() if w in reachable])
    (dest/'pc.json').write_text(json.dumps(dict(selected=sorted(pins),
        retained=sorted(set(all_pins)-pins),starts=starts),indent=2))
    return (f'set_false_path -setup -from [get_pins {{{" ".join(starts)}}}] '
            f'-through [get_pins {{{" ".join(sorted(pins))}}}] -to [get_pins {{{PC}}}]')


class Decode(Rails):
    """IRAM or halfword launch to real issue sinks. Mask only in the ID slot.

    An EX arm proved irrelevant in ID still has a setup check one cycle later.
    RF CE, state CE and interrupt control are observations, never assumptions.
    """
    def __init__(self, net):
        self.net = net
        self.values = {'GND': ('true','false'), 'VCC': ('false','true')}
        self.switches, self.depth, self.arcs, self.sources = {}, {}, {}, {}
        self.smt = ['(set-logic QF_BV)','(set-option :timeout 15000)']
        self.addresses, self.enables = set(), []
        self.sources = {q:{q} for n,(k,p) in net.cells.items()
                        if n.startswith(IR) and k=='SP' for q in bits(p['DO'])}
        self.launch = [IR+'*/DO*']
        for name,(kind,p) in net.cells.items():
            if name.startswith(BASE+'_1_') and kind.startswith('DFF'):
                self.sources[p['Q']] = {p['Q']}
                self.launch.append(name+'/Q')
        self.targets = []
        violations = []
        for i in (2,5):
            self.smt.append('(assert '+self.walk(net.q[i])[0]+')')
        for name,(kind,p) in net.cells.items():
            if name.startswith(RF) and kind=='SDPB':
                enable, data = 'CEB', 'ADB'
            elif kind.startswith('DFF') and (name == net.state[2] or
                    name.startswith((CPU+'irq', CPU+'FazyFetch_irqPending'))):
                enable, data = 'CE', 'D'
            else:
                continue
            require(p.get('CLKB',p.get('CLK'))=='sys_clk','Unexpected issue clock')
            en = p.get(enable,'VCC')
            a,b = self.walk(en)
            if enable in p:
                self.addresses.add(en)
                self.targets.append(name+'/'+enable)
                violations.append(both(a,b))
            self.targets.append(name+'/'+data+('*' if kind=='SDPB' else ''))
            for w in bits(p[data]):
                if w not in ('VCC','GND'):
                    self.addresses.add(w)
                    violations.append(both(b,*self.walk(w)))
        self.bad = either(*violations)


def decode_cuts(net, dest):
    m = Decode(net)
    pins, candidates = solve(m,'full')
    settings = [s if p in pins else neg(s) for p,s in m.switches.items()]
    check(m.smt+['(assert '+m.bad+')','(check-sat-assuming ('+' '.join(settings)+'))'],
          ['unsat'],dest/'decode.smt2')
    (dest/'decode.json').write_text(json.dumps(dict(selected=sorted(pins),
        retained=sorted(set(candidates)-pins), targets=m.targets),indent=2))
    # Without interrupts state[2] already has the ordinary EX budget.
    # Retain the independent decode proof, avoid adding an empty SDC rule.
    if not pins or not net.irq:
        return []
    rule = (' -from [get_pins {'+' '.join(m.launch)+'}] -through [get_pins {'+
            ' '.join(sorted(pins))+'}] -to [get_pins {'+' '.join(m.targets)+'}]')
    return ['set_multicycle_path '+mode+rule for mode in ('2 -setup','1 -hold')]



def generate(vo, target, dest):
    dest.mkdir(exist_ok=False)
    flat = '__H__' in vo
    vo = vo.replace('__H__','/')
    net = Net(vo)
    rvc = any(n.startswith(BASE+'_1_') and k.startswith('DFF') for n,(k,p) in net.cells.items())
    require(target == (25 if rvc else 27), 'Wrong profile')
    require('.CLKOUTD(sys_clk)' in vo, 'Expected the V6.1.9 clock output')
    sdc = constraints(vo,target,'rvc' if rvc else 'both',phase_audit=lambda n: phase(n,rvc,dest))
    sdc = sdc.replace('pll_inst/CLKOUT}', 'pll_inst/CLKOUTD}')
    # Regenerate the complete setup cut group. No legacy data-path false paths,
    # no diagnostic next-PC waiver, no fixed 34.5 ns data-RAM relaxation.
    lines = [l for l in sdc.splitlines() if not l.startswith(('set_false_path -setup','set_max_delay'))]
    lines.append(pc_cuts(net,dest))
    lines.extend(decode_cuts(net,dest))
    text = '\n'.join(lines)+'\n'
    if flat:
        text = re.sub(r'murax/[^\s}]+',lambda m: m[0].rsplit('/',1)[0].replace('/','__H__')+
                      '/'+m[0].rsplit('/',1)[1],text)
    return text
