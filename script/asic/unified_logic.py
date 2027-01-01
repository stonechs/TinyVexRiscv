"""Technology-independent covers over the 32 post-swap instruction bits."""
from collections import Counter
from functools import lru_cache
from itertools import combinations
from word_net import Diagram
from espresso_pla import espresso


class Logic(Diagram):
    def inv(self, x):
        return self.lut(1, (x,))

    def both(self, x, y):
        return self.lut(8, (x, y))

    def either(self, x, y):
        return self.lut(14, (x, y))

    def diff(self, x, y):
        return self.lut(2, (x, y))

    @lru_cache(None)
    def isop(self, on, allow):
        """Irredundant SOP between the required ON and ON+DC functions."""
        if not on:
            return 0, ()
        if allow == 1:
            return 1, ((),)
        i = min(self.nodes[x][0] for x in (on, allow))

        def split(x):
            return self.nodes[x][1:] if self.nodes[x][0] == i else (x, x)
        a, b = split(on)
        c, d = split(allow)
        v, lo = self.isop(self.diff(a, d), c)
        w, hi = self.isop(self.diff(b, c), d)
        common, neutral = self.isop(self.either(self.diff(a, v), self.diff(b, w)), self.both(c, d))
        cubes = tuple((-(i+1),)+p for p in lo) + tuple((i+1,)+p for p in hi) + neutral
        return self.either(self.node(i, v, w), common), cubes

    def best(self, on, off):
        def choice(f, r, neg):
            val, cubes = self.isop(f, self.inv(r))
            return (sum(map(len, cubes))+len(cubes), neg, cubes, self.inv(val) if neg else val)
        return min(choice(on, off, False), choice(off, on, True))

    def covers(self, values, masks, merge=False):
        # Combining two groups is legal only if their complete required ON
        # and OFF sets are disjoint across the groups. Retain polarity.
        groups = []
        for i, (v, m) in enumerate(zip(values, masks, strict=True)):
            x, y = self.both(v, m), self.diff(m, v)
            opts = []
            if merge:
                for j, (a, b, members) in enumerate(groups):
                    for neg, u, t in [(False, x, y), (True, y, x)]:
                        if self.both(a, t) or self.both(b, u):
                            continue
                        p, q = self.either(a, u), self.either(b, t)
                        delta = self.best(p, q)[0] - self.best(a, b)[0] - self.best(x, y)[0]
                        if delta <= 0:
                            opts.append((delta, neg, j, p, q))
            if opts:
                _, neg, j, p, q = min(opts)
                groups[j] = (p, q, groups[j][2]+[(i, neg)])
            else:
                groups.append((x, y, [(i, False)]))
        return groups

    def phase(self, groups):
        cols = []
        for a, b, members in groups:
            _, neg, cubes, _ = self.best(a, b)
            cols.append((b if neg else a, a if neg else b,
                         [(i, n ^ neg) for i, n in members], cubes))
        return cols

    def check(self, cols):
        for on, off, _, terms in cols:
            fun = 0
            for cube in terms:
                val = 1
                for lit in cube:
                    x = self.node(abs(lit)-1, 0, 1)
                    val = self.both(val, self.inv(x) if lit < 0 else x)
                fun = self.either(fun, val)
            if self.diff(on, fun) or self.both(off, fun):
                raise ValueError("Cover differs on required output words")

    def minimize(self, cols, out, exe):
        rows = {}
        for j, (on, off, _, _) in enumerate(cols):
            dc = self.inv(self.either(on, off))
            for x, tag in [(on, "1"), (off, "0"), (dc, "-")]:
                for cube in self.isop(x, x)[1]:
                    pat = ["-"]*32
                    for lit in cube:
                        pat[abs(lit)-1] = "1" if lit > 0 else "0"
                    row = rows.setdefault("".join(pat), ["~"]*len(cols))
                    assert row[j] == "~"
                    row[j] = tag
        src, dest = out/"input.pla", out/"optimized.pla"
        with src.open("w", newline="\n") as f:
            f.write(f".i 32\n.o {len(cols)}\n.type fdr\n.p {len(rows)}\n")
            for pat, row in rows.items():
                print(pat, "".join(row), file=f)
            print(".e", file=f)
        espresso(exe, src, dest, [])
        res = [(a, b, m, []) for a, b, m, _ in cols]
        for line in dest.read_text().splitlines():
            if not line.strip() or line.lstrip().startswith((".", "#")):
                continue
            pat, row = line.split()
            assert len(pat) == 32 and len(row) == len(cols) and set(pat) <= set("01-")
            cube = tuple(i if s == "1" else -i for i, s in enumerate(pat, 1) if s != "-")
            for j, s in enumerate(row):
                if s == "1":
                    res[j][-1].append(cube)
        self.check(res)
        return res


def factor(sets, op, lines, prefix):
    """Extract repeated products or sums; no fan-in limit on remaining terms."""
    while True:
        hist = Counter(p for s in sets for p in combinations(sorted(s), 2))
        if not hist:
            break
        pair, n = hist.most_common(1)[0]
        if n < 2:
            break
        tag = prefix + str(len(lines))
        common = set(pair)
        uses = [s for s in sets if common <= s]
        common = set.intersection(*uses)
        lines.append(f"  wire {tag} = " + op.join(sorted(common)) + ";")
        for s in uses:
            s.difference_update(common)
            s.add(tag)


def equations(cols, share):
    """Common algebraic kernels followed by factoring each residual sum."""
    lines = []
    terms = sorted(set(p for _, _, _, row in cols for p in row))
    def literal(i):
        return ("~" if i < 0 else "")+f"word[{abs(i)-1}]"
    products = [set(map(literal, p)) for p in terms]
    if share:
        factor(products, " & ", lines, "and_")
    expr = {p: (" & ".join(sorted(s)) or "1'b1") for p, s in zip(terms, products)}
    words = [{"("+expr[p]+")" for p in row} for _, _, _, row in cols]
    if share:
        factor(words, " | ", lines, "or_")

    def reduce_sum(parts):
        if not parts:
            return "1'b0"
        if any(not s for s in parts):
            return "1'b1"
        if share:
            k, n = Counter(x for s in parts for x in sorted(s)).most_common(1)[0]
            if n >= 2:
                sub = reduce_sum([s-{k} for s in parts if k in s])
                rest = [s for s in parts if k not in s]
                lhs = k if sub == "1'b1" else f"({k} & ({sub}))"
                return lhs + (" | "+reduce_sum(rest) if rest else "")
        return " | ".join("("+" & ".join(sorted(s))+")" for s in parts)

    for i, ((_, _, users, _), row) in enumerate(zip(cols, words)):
        rhs = reduce_sum([set(p.strip("()").split(" & ")) for p in sorted(row)])
        lines.append(f"  wire fn_{i} = {rhs};")
        for j, neg in users:
            lines.append(f"  assign decoded[{j}] = {'~' if neg else ''}fn_{i};")
    return "\n".join(lines)
