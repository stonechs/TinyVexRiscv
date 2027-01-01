"""Original pre-mapping decoder DAG. Use BDDs for matching, never for synthesis."""
from collections import defaultdict
from functools import reduce, lru_cache
import json

from auto_c_fields import unpack
from word_net import Diagram


def load(root, file):
    return json.loads((root/file).read_text())


def operator(cell):
    """Preserve word reductions, comparisons and muxes from the scalarized Scala cut."""
    p, kind = cell["connections"], cell["type"]
    a, b, s = (p.get(k, []) for k in "ABS")
    if kind == "$pmux":
        # The four bits share two one-hot control signals. Both data ports
        # happen to be constants in this design.
        n = len(a)
        assert len(s) == 2 and len(b) == 2*n
        for i, w in enumerate(p["Y"]):
            yield w, ("onehot", (a[i], b[i], b[n+i], *s))
        return
    w, = p["Y"]
    if kind in ("$eq", "$ne"):
        if len(a) == len(b) == 1:
            yield w, ("~^" if kind == "$eq" else "^", tuple(a+b))
            return
        if len(a) != len(b) or not set(b) <= {"0", "1"}:
            raise ValueError("Changed comparison")
        # Keep the comparison as a single expression with its constant operand.
        op = ("==" if kind == "$eq" else "!=")+"".join(reversed(b))
        yield w, (op, tuple(a))
        return
    op = {"$_AND_":"&", "$_OR_":"|", "$_XOR_":"^", "$_MUX_":"mux",
          "$logic_and":"&", "$logic_or":"|", "$logic_not":"!",
          "$reduce_bool":"|", "$reduce_or":"|", "$reduce_and":"&", "$reduce_xor":"^"}[kind]
    if kind in ("$logic_and", "$logic_or"):
        assert len(a) == len(b) == 1
    yield w, (op, tuple(a+b+s))


def cost(gate):
    op, p = gate
    if op in ("mux", "onehot"):
        return 3 if op == "mux" else 6
    return max(1, len(p)-1)


def render(op, x):
    if op == "mux":
        return f"{x[2]} ? {x[1]} : {x[0]}"
    if op == "onehot":
        return f"{x[4]} ? {x[2]} : ({x[3]} ? {x[1]} : {x[0]})"
    if op[:2] in ("==", "!="):
        return "{"+", ".join(reversed(x))+"} "+op[:2]+f" {len(x)}'b"+op[2:]
    if op == "!":
        return "~("+" | ".join(x)+")"
    if op.startswith("~"):
        return "~("+render(op[1:], x)+")"
    if op in ("&!", "|!"):
        return f"{x[0]} {op[0]} ~{x[1]}"
    return (" "+op+" ").join(x)


class Network:
    def __init__(self, root):
        m = load(root, "B/split.json")["modules"]["AsicNanoDecode"]
        self.net = dict(pair for c in m["cells"].values() for pair in operator(c))
        ports = m["ports"]
        self.outputs = ports["decoded"]["bits"].copy()
        b = self.b = Diagram()
        self.src = {"0":0, "1":1}
        self.wires = {"0":"1'b0", "1":"1'b1"}
        # BDD variable -1 distinguishes the bank order. A pre-swap wire
        # cannot be substituted on evidence from just one PC position.
        half, = ports["half"]["bits"]
        self.src[half] = b.node(-1, 0, 1)
        self.wires[half] = "half"
        for i, w in enumerate(ports["banks"]["bits"]):
            self.src[w] = b.node(-1, b.node(i, 0, 1), b.node(i ^ 16, 0, 1))
            self.wires[w] = f"banks[{i}]"
        self.gold = unpack(b, load(root, "B/functions.json"))
        self.masks = {}
        for mode in ["single", "joint"]:
            obj = load(root, f"care/{mode}.json")
            if obj["names"] != load(root, "care/names.json"):
                raise ValueError("Care output order changed")
            self.masks[mode] = unpack(b, obj, "care")
        self.changes = []
        self.fresh = max(self.net)+1
        self.refresh()
        self.verify([1]*len(self.outputs))

    def calc(self, op, ins):
        b = self.b
        if op == "mux":
            return b.lut(0xca, ins)
        if op == "onehot":
            a, v, w, s, t = ins
            # Priority is only relevant for counterfactual internal toggles.
            return b.lut(0xca, (b.lut(0xca, (a, v, s)), w, t))
        if op[:2] in ("==", "!="):
            terms = [x if k == "1" else self.inv(x) for x, k in zip(ins, op[2:][::-1], strict=True)]
            v = self.calc("&", terms)
            return v if op.startswith("=") else self.inv(v)
        if op == "!":
            return self.inv(self.calc("|", ins))
        if op.startswith("~"):
            return self.inv(self.calc(op[1:], ins))
        if op in ("&!", "|!"):
            return self.calc(op[0], (ins[0], self.inv(ins[1])))
        table = {"&":8, "|":14, "^":6}[op]
        return reduce(lambda a, z: b.lut(table, (a, z)), ins)

    def inv(self, x):
        return self.b.lut(1, (x,))

    def refresh(self):
        self.v = dict(self.src)
        self.depth = {k:0 for k in self.src}
        self.users = defaultdict(set)
        self.order = []
        active = set()

        def visit(w):
            if w in self.v:
                return
            if w in active:
                raise ValueError("Combinational loop")
            active.add(w)
            op, pins = self.net[w]
            for x in pins:
                visit(x)
                self.users[x].add(w)
            if op == "onehot":
                assert not self.b.lut(8, tuple(self.v[x] for x in pins[-2:]))
            self.v[w] = self.calc(op, tuple(self.v[x] for x in pins))
            self.depth[w] = 1+max(self.depth[x] for x in pins)
            self.order.append(w)
            active.remove(w)
        for w in self.outputs:
            visit(w)
        self.net = {w:self.net[w] for w in self.order}
        self.live = set(self.outputs)
        self.weight = sum(map(cost, self.net.values()))

    def verify(self, masks):
        changed = []
        for i, (w, gold, c) in enumerate(zip(self.outputs, self.gold, masks, strict=True)):
            if self.v[w] != gold:
                changed.append(i)
                if self.b.lut(8, (self.b.lut(6, (self.v[w], gold)), c)):
                    raise ValueError(f"Care violation on output {i}")
        return changed

    def body(self):
        def name(w):
            return self.wires.get(w, f"n{w}")
        lines = []
        for w in self.order:
            op, pins = self.net[w]
            lines.append(f"  wire {name(w)} = {render(op, list(map(name, pins)))};")
        for i, w in enumerate(self.outputs):
            lines.append(f"  assign decoded[{i}] = {name(w)};")
        return "\n".join(lines)

    def ancestors(self, w):
        seen = set()
        todo = [w]
        while todo:
            x = todo.pop()
            if x in self.net:
                for y in self.net[x][1]:
                    if y not in seen:
                        seen.add(y)
                        todo.append(y)
        return seen

    def removable(self, w, keep, output=None):
        # Count only the fan-in that will really disappear. A shared driver
        # must remain for every unaffected consumer.
        skip = set(keep)
        removed = set()
        todo = [w]
        while todo:
            x = todo.pop()
            if x not in self.net or x in removed or x in skip:
                continue
            if x != w or output is not None:
                if self.users[x] - removed:
                    continue
                if x in self.live and (x != w or self.outputs.count(x) > 1):
                    continue
            removed.add(x)
            todo.extend(self.net[x][1])
        return sum(cost(self.net[x]) for x in removed)

    def replace(self, w, op, args, masks, output=None):
        old = self.weight
        if op:
            new = self.fresh
            self.fresh += 1
            self.net[new] = op, tuple(args)
        else:
            new, = args
        if output is None:
            for x in self.users[w]:
                k, pins = self.net[x]
                self.net[x] = k, tuple(new if q == w else q for q in pins)
            self.outputs = [new if q == w else q for q in self.outputs]
        else:
            self.outputs[output] = new
        self.refresh()
        self.verify(masks)
        assert old >= self.weight
        self.changes.append(dict(output=output, target=w, op=op, inputs=args, gain=old-self.weight))

    def internal_care(self, w):
        # Exact local observability: toggle all uses simultaneously, including
        # reconvergence, with every other node computed on the CURRENT DAG.
        unsafe = 0
        altered = {w:self.inv(self.v[w])}
        for x in self.order:
            if x == w:
                continue
            op, pins = self.net[x]
            if any(p in altered for p in pins):
                args = tuple(altered.get(p, self.v[p]) for p in pins)
                if op == 'onehot':
                    unsafe = self.b.lut(14, (unsafe, self.b.lut(8, args[-2:])))
                val = self.calc(op, args)
                if val != self.v[x]:
                    altered[x] = val
        c = unsafe
        for out, mask in zip(self.outputs, self.masks["joint"]):
            if out in altered:
                change = self.b.lut(6, (self.v[out], altered[out]))
                c = self.b.lut(14, (c, self.b.lut(8, (mask, change))))
        return c

    def compatible(self, target, mask):
        # Recursive compatibility test with early exits. Don't materialize
        # a difference BDD for every one of the quadratic number of pairs.
        nodes = self.b.nodes

        @lru_cache(maxsize=8192)
        def match(a, b, m):
            if a == b or not m:
                return True
            if m == 1 or (a < 2 and b < 2):
                return False
            i = min(nodes[x][0] for x in (a, b, m))
            for branch in (1, 2):
                if not match(*(nodes[x][branch] if nodes[x][0] == i else x for x in (a, b, m))):
                    return False
            return True
        return lambda v: match(target, v, mask)
