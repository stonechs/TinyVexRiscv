"""Local two-divisor SAT resynthesis. No FPGA primitive or LUT template."""
from collections import Counter
from itertools import combinations
import re
import subprocess

from rvc_care import env

# Two essential inputs. Each candidate is emitted as a normal Boolean
# operator, including either pin orientation and the three inverted gates.
OPS = {8:"&", 14:"|", 6:"^", 9:"~^", 1:"~|", 7:"~&", 2:"&!", 4:"&!", 11:"|!", 13:"|!"}


def pattern(g, f, divisors):
    """Choose one satisfying word and bank ordering, then project to divisors."""
    assignment = {}
    while f > 1:
        i, l, h = g.b.nodes[f]
        assignment[i] = not l
        f = l or h
    assert f == 1
    row = 0
    for j, q in enumerate(divisors):
        x = g.v[q]
        while x > 1:
            i, l, h = g.b.nodes[x]
            x = h if assignment.get(i) else l
        row |= x << j
    return row


class WindowSAT:
    def __init__(self):
        self.stats = Counter()
        self.p = subprocess.Popen(["z3", "-in"], env=env(), text=True,
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        self.send("(set-logic QF_BV)(set-option :smt.random_seed 0)")
        self.send("(declare-const a (_ BitVec 4))(declare-const b (_ BitVec 4))"
                  "(declare-const t (_ BitVec 4))")
        self.send("(assert (or "+" ".join(f"(= t #x{k:x})" for k in OPS)+"))")

    def send(self, command):
        self.p.stdin.write(command+"\n")

    def read(self):
        self.p.stdin.flush()
        line = self.p.stdout.readline().strip()
        if not line or line.startswith("(error"):
            raise RuntimeError(line or "Z3 closed its output")
        return line

    def close(self):
        self.send("(exit)")
        self.p.stdin.close()
        if self.p.wait():
            raise RuntimeError("Z3 failed")

    def solve(self, g, w, divisors, pairs):
        # A SAT model picks the two inputs and the binary function. Start
        # with one positive and one negative example. Each failed BDD check
        # forbids the entire incompatible assignment of the local variables.
        self.stats["windows"] += 1
        self.send("(push 1)")
        self.send("(assert (or "+" ".join(f"(and (= a #x{i:x}) (= b #x{j:x}))"
                                          for i, j in pairs)+"))")
        value, mask = g.v[w], g.internal_care(w)
        rows = set()

        def add(f, result):
            row = pattern(g, f, divisors)
            if (row, result) in rows:
                raise RuntimeError("Repeated SAT counterexample")
            rows.add((row, result))
            def bit(x):
                return f"((_ extract 0 0) (bvlshr #x{row:04x} ((_ zero_extend 12) {x})))"
            index = f"(concat #b00 {bit('b')} {bit('a')})"
            self.send(f"(assert (= ((_ extract 0 0) (bvlshr t {index})) #b{result}))")

        on, off = g.b.lut(8, (mask, value)), g.b.lut(2, (mask, value))
        if on:
            add(on, 1)
        if off:
            add(off, 0)
        answer = None
        while True:
            self.send("(check-sat)")
            status = self.read()
            self.stats[status] += 1
            if status == "unsat":
                break
            if status != "sat":
                raise RuntimeError(status)
            self.send("(get-value (a b t))")
            line = self.read()
            while line.count("(") > line.count(")"):
                line += " "+self.read()
            i, j, table = (int(v, 16) for v in re.findall(r"#x([0-9a-f])", line))
            assert (i, j) in pairs
            args = (divisors[i], divisors[j])
            candidate = g.b.lut(table, tuple(g.v[x] for x in args))
            false_neg = g.b.lut(2, (on, candidate))
            false_pos = g.b.lut(8, (off, candidate))
            if not (false_neg or false_pos):
                if table in (4, 13):
                    args = args[::-1]
                assert g.calc(OPS[table], tuple(g.v[x] for x in args)) == candidate
                answer = OPS[table], args
                break
            if false_neg:
                add(false_neg, 1)
            if false_pos:
                add(false_pos, 0)
        self.send("(pop 1)")
        self.stats["examples"] += len(rows)
        return answer


def restructure(g):
    sat = WindowSAT()
    try:
        for _ in range(3):
            old = g.weight
            for w in reversed(g.order.copy()):
                if w not in g.net or g.removable(w, ()) < 2:
                    continue
                # Include up to three levels of fan-in and keep the nearest
                # divisors first. This is a bounded local search.
                pool = []
                level = [w]
                for _depth in range(3):
                    level = list(dict.fromkeys(x for k in level if k in g.net for x in g.net[k][1]))
                    for x in level:
                        if x not in pool and x not in ("0","1"):
                            pool.append(x)
                pool = pool[:16]
                pairs = [(i, j) for i, j in combinations(range(len(pool)), 2)
                         if g.removable(w, (pool[i], pool[j])) > 1]
                if not pairs:
                    continue
                answer = sat.solve(g, w, pool, pairs)
                if answer:
                    g.replace(w, *answer, g.masks["joint"])
                    sat.stats["accepted"] += 1
            if g.weight == old:
                break
    finally:
        sat.close()
    return dict(sat.stats)
