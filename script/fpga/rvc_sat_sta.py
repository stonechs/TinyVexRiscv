"""Prove state-to-fetch setup exceptions on the mapped PC13 RVC design.

All registers and memory outputs are free. A cut input can be either value,
independently on each fanout and independently of its settled value. Ask if
any *enabled* address input can then be indeterminate. Do not cut enables.
"""
import json
import re
import subprocess
from pathlib import Path

from rvc_care import env
from state6_timing import CPU, BASE, IR, PC, Net, bits, require


def neg(x):
    return {'true': 'false', 'false': 'true'}.get(x, f'(not {x})')


def both(*args):
    if 'false' in args:
        return 'false'
    terms = list(dict.fromkeys(a for a in args if a != 'true'))
    if len(terms) < 2:
        return terms[0] if terms else 'true'
    return '(and ' + ' '.join(terms) + ')'


def either(*args):
    if 'true' in args:
        return 'true'
    terms = list(dict.fromkeys(a for a in args if a != 'false'))
    if len(terms) < 2:
        return terms[0] if terms else 'false'
    return '(or ' + ' '.join(terms) + ')'


class Rails:
    """can0 and can1 overapproximate values in the presence of late pins."""

    def __init__(self, net, feedback=False, full=False, board=False):
        self.net = net
        self.smt = ['(set-logic QF_BV)', '(set-option :timeout 15000)']
        self.values = {'GND': ('true', 'false'), 'VCC': ('false', 'true')}
        self.sources = {q: {q} for q in net.q}
        self.start = [net.state[i] + '/Q' for i in range(6)]
        self.ram = []
        if feedback:
            for n, (kind, p) in sorted(net.cells.items()):
                if kind == 'SP' and n.startswith('murax/system_spRam/gowinSp16'):
                    require(p['CLK'] == 'sys_clk', 'Unexpected DMEM clock')
                    self.ram.append(n + '/DO*')
                    self.sources.update({q: {q} for q in bits(p['DO'])})
                if kind.startswith('DFF') and re.fullmatch(
                        r'murax/(?:_zz_)?system_(?:readPending|mmioRead)(?:_\w+)?', n):
                    require(p['CLK'] == 'sys_clk', 'Unexpected response clock')
                    self.start.append(n + '/Q')
                    self.sources[p['Q']] = {p['Q']}
            require(len(self.ram) == 2 and len(self.start) == 8, 'Unexpected PMB interface')
        self.extra = {}
        if full:
            for n, (kind, p) in sorted(net.cells.items()):
                if (kind.startswith('DFF') and p['CLK'] == 'sys_clk' and
                        n.startswith((CPU+'FazyPipeline_', 'murax/system_timer/', 'murax/system_gpio'))):
                    self.extra[p['Q']] = n + '/Q'
                    self.sources[p['Q']] = {p['Q']}
        if board:
            # Cover all CPU registers, including actual IRQ registers and PC.
            # Only the proven input pins can be exempted. Clock/enable paths
            # are traversed before cuts are made and remain timed.
            for n, (kind, p) in sorted(net.cells.items()):
                if n.startswith(CPU) and kind.startswith('DFF') and p['Q'] not in self.sources:
                    self.extra[p['Q']] = n + '/Q'
                    self.sources[p['Q']] = {p['Q']}
                if n.startswith(IR) and kind == 'SP':
                    self.ram.append(n + '/DO*')
                    self.sources.update({q: {q} for q in bits(p['DO'])})
        self.switches = {}
        self.depth = {}
        self.arcs = {}
        endpoints = []
        for name, (kind, p) in net.cells.items():
            if name.startswith(BASE) and kind.startswith('DFF'):
                endpoints.append((p['CE'], p['D']))
            if name.startswith(IR) and kind == 'SP':
                endpoints.extend((p['CE'], w) for w in bits(p['AD']) if w not in self.values)
        pc_width = sum(n.startswith(BASE) and k.startswith("DFF") for n, (k, _) in net.cells.items())
        require(pc_width in (11, 12) and len(endpoints) == pc_width + 4 * 11, 'Unexpected address width')
        # Enables are never exempted. Collect their fanin before selecting
        # candidates, so a cut cannot qualify its own capture condition.
        for en, _ in endpoints:
            self.walk(en, controls=True)
        self.enables = sorted({self.values[en][1] for en, _ in endpoints})
        self.addresses = {w for en, w in endpoints}
        bad = []
        for en, addr in endpoints:
            a, b = self.walk(addr)
            bad.append(both(self.values[en][1], a, b))
        self.bad = either(*bad)
        require(self.switches, 'No state-to-address candidates')

    def symbol(self, expr=None):
        name = 'v' + str(len(self.smt))
        self.smt.append(f'(declare-const {name} Bool)')
        if expr is not None:
            self.smt.append(f'(assert (= {name} {expr}))')
        return name

    def walk(self, w, controls=False):
        if w in self.values:
            return self.values[w]
        if w not in self.net.logic:
            v = self.symbol()
            self.values[w] = neg(v), v
            return self.values[w]
        name, fanin, lut = self.net.logic[w]
        kind, pins = self.net.cells[name]
        require(lut is not None and len(fanin) <= 4, 'Unmodeled logic at ' + name)
        ins = [self.walk(q, controls) for q in fanin]
        self.sources[w] = set().union(*(self.sources.get(q, set()) for q in fanin))
        self.depth[w] = 1 + max(self.depth.get(q, 0) for q in fanin)
        if not controls and name.startswith(CPU) and kind.startswith(('MUX2_LUT', 'LUT')):
            for i, q in enumerate(fanin):
                if not self.sources.get(q):
                    continue
                key = 'S0' if kind.startswith('MUX') and i == 2 else 'I' + str(i)
                require(pins[key] == q, 'Input pin order changed')
                pin = name + '/' + key
                switch = self.symbol()
                self.switches[pin] = switch
                self.arcs[pin] = (q, w, kind)
                ins[i] = tuple(either(switch, x) for x in ins[i])
        # Enumerate the truth table over possible input values, LSB first. Each
        # output rail permits a different assignment to indeterminate inputs.
        terms = [[], []]
        for index in range(1 << len(ins)):
            terms[lut >> index & 1].append(both(*(ab[index >> i & 1] for i, ab in enumerate(ins))))
        self.values[w] = tuple(self.symbol(either(*t)) for t in terms)
        return self.values[w]


def frontier(model, cuts):
    # Walk backwards. Once a proven pin has been reached no upstream
    # exceptions are needed on this branch of the address cone.
    pending = list(model.addresses)
    visited = set()
    by_arc = {(q, w): p for p, (q, w, k) in model.arcs.items() if p in cuts}
    result = set()
    while pending:
        w = pending.pop()
        if w in visited or w not in model.net.logic:
            continue
        visited.add(w)
        for q in model.net.logic[w][1]:
            pin = by_arc.get((q, w))
            if pin:
                result.add(pin)
            else:
                pending.append(q)
    return result


def solve(model, stage):
    switches = model.switches
    candidates = [p for p, (q, w, k) in model.arcs.items()
                  if stage != 'mux' or k.startswith('MUX')]
    # Prefer a common upstream cut over many redundant downstream arcs.
    candidates.sort(key=lambda p: (model.depth[model.arcs[p][1]], p))
    with subprocess.Popen(['z3', '-in'], env=env(), stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, text=True) as z:
        def query(cmd):
            z.stdin.write(cmd + '\n')
            z.stdin.flush()
            result = z.stdout.readline().strip()
            require(result in ('sat', 'unsat'), 'Z3 did not decide: ' + result)
            return result

        z.stdin.write('\n'.join(model.smt) + '\n')
        off = {k: neg(v) for k, v in switches.items()}

        def test(cuts):
            settings = ' '.join(v if k in cuts else off[k] for k, v in switches.items())
            return query('(check-sat-assuming (' + settings + '))')

        for en in model.enables:
            require(query(f'(check-sat-assuming ({en}))') == 'sat', 'Unreachable capture')
        z.stdin.write('(assert ' + model.bad + ')\n')
        require(test(set()) == 'unsat', 'Uncut design has undetermined data')
        require(test(set(switches)) == 'sat', 'Vacuous proof, missing live control')
        chosen = set()
        for pin in candidates:
            if test(chosen | {pin}) == 'unsat':
                chosen.add(pin)
        chosen = frontier(model, chosen)
        require(test(chosen) == 'unsat', 'Joint SAT replay failed')
        z.stdin.write('(exit)\n')
        z.stdin.close()
        require(z.wait() == 0, 'Z3 error')
    return chosen, candidates


def generate(vo, stage, dest=None):
    net = Net(vo)
    net.inspect(rvc=True)
    model = Rails(net, feedback=stage in ('feedback', 'full'), full=stage == 'full')
    cuts, candidates = solve(model, stage)
    require(cuts, 'No safe through pins')
    print(stage, 'proven/candidates', len(cuts), len(candidates), flush=True)
    if dest:
        dest = Path(dest)
        dest.mkdir(parents=True, exist_ok=True)
        (dest / 'pins.json').write_text(json.dumps(dict(stage=stage, selected=sorted(cuts),
            retained=sorted(set(candidates)-cuts)), indent=2))
        cfg = [v if p in cuts else neg(v) for p, v in model.switches.items()]
        (dest / 'joint.smt2').write_text('\n'.join(model.smt + ['(assert ' + model.bad + ')',
            '(check-sat-assuming (' + ' '.join(cfg) + '))', '(exit)']) + '\n')
    def rule(inputs, targets):
        return (f"set_false_path -setup -from [get_pins {{{' '.join(inputs)}}}] "
                f"-through [get_pins {{{' '.join(sorted(cuts))}}}] -to [get_pins {{{targets}}}]\n")
    reachable = set().union(*(model.sources[model.arcs[p][0]] for p in cuts))
    extra = sorted(model.extra[q] for q in reachable if q in model.extra)
    sdc = rule(model.start + extra, PC)
    if model.ram:
        # The original DMEM-to-IRAM max delay remains in force.
        sdc += rule(model.ram, BASE + '*/D')
    return sdc
