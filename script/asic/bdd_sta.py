"""Build a shared, timing-guided RVC decision network before standard-cell mapping."""
from collections import Counter
from functools import lru_cache
import itertools
import json
import re


# V6.1.8 c2-dc, plain opt, Nangate45 OpenSTA. CPU setup paths in the
# two RF views and the macro read address path. No SoC pin-name guesses.
BASE = "1476c9ecb6a48a64bde8ba5cbd8a5e4897cf7d2db5cfb67eee31163583dd0577"


def launches(source, report=None):
    if report is None:
        return [24, 24, 16] if source == BASE else []
    area = json.loads(report.read_bytes())
    if area["inputs_sha256"]["MuraxJtag.v"] != source:
        raise ValueError("STA report belongs to different C2 RTL")
    pins = []
    for view in ("logic", "with_rf"):
        timing = area["drive"]["views"][view]["cpu"]["timing"]
        for path in [timing["models"]["default"], timing["rf_checks"].get("addr")]:
            if path:
                m = re.fullmatch(r"IR_iBus_rsp_payload_inst_(\d+)", path["start"])
                if m and int(m[1]) < 32:
                    pins.append(int(m[1]))
    if not pins:
        raise ValueError("No CPU instruction launch pin in STA report")
    return pins


def optimize(b, functions, pins):
    """Reorder the completed BDDs together. Count a shared decision once."""
    outputs = [i for i, fn in enumerate(functions) if fn is not None]
    functions = [functions[i] for i in outputs]
    weights = Counter(i % 16 for i in pins)  # either bank may be the first half
    controls = (0, 1, 13, 14, 15)
    data = tuple(range(2, 13))

    @lru_cache(None)
    def cofactor(n, bit, high):
        i, lo, hi = b.nodes[n]
        if i > bit:
            return n
        if i == bit:
            return hi if high else lo
        return b.node(i, cofactor(lo, bit, high), cofactor(hi, bit, high))

    def network(order):
        nodes = {}
        index = {}
        ids = {0: 0, 1: 1}
        arrivals = {0: {}, 1: {}}

        def visit(n):
            if n in ids:
                return ids[n]
            i = next(j for j in order if j in b.deps(n))
            lo = visit(cofactor(n, i, False))
            hi = visit(cofactor(n, i, True))
            key = (i, lo, hi)
            if key not in index:
                k = index[key] = len(index) + 2
                nodes[k] = key
                # Unit-delay static timing for the decision DAG. A direct
                # positive literal is a wire, all other decisions cost one.
                delay = int((lo, hi) != (0, 1))
                paths = arrivals[k] = {i: delay}
                for child in (lo, hi):
                    for bit, depth in arrivals[child].items():
                        paths[bit] = max(paths.get(bit, 0), depth + delay)
            ids[n] = index[key]
            return ids[n]

        roots = [visit(n) for n in functions]
        paths = [max((arrivals[n].get(i, 0) for n in roots), default=0) for i in range(16)]
        count = sum((lo, hi) != (0, 1) for _, lo, hi in nodes.values())
        stats = dict(order=order, nodes=count, depth=max(paths), input_depth=paths,
                     weighted_depth=sum(paths[i] * w for i, w in weights.items()))
        return stats, nodes, roots

    orders = {tuple(range(16))}
    for perm in itertools.permutations(controls):
        orders.add(perm + data)
        orders.add(perm + data[::-1])
    results = [network(o)[0] for o in sorted(orders)]
    def rank(s):
        return s["depth"], s["weighted_depth"], s["nodes"], s["order"]
    smallest = min(results, key=lambda s: (s["nodes"], rank(s)))
    # Allow at most 3% extra decisions for a shallower network.
    best = min((s for s in results if s["nodes"] * 100 <= smallest["nodes"] * 103), key=rank)
    stats, nodes, roots = network(best["order"])
    lines = []
    names = {0: "1'b0", 1: "1'b1"}
    check = {0: 0, 1: 1}
    for k, (i, lo, hi) in nodes.items():
        sel = f"dc_h[{i}]"
        check[k] = b.lut(0xca, (check[lo], check[hi], b.node(i, 0, 1)))
        if (lo, hi) == (0, 1):
            names[k] = sel
        else:
            names[k] = f"dc_bdd_{k}"
            lines.append(f"  wire {names[k]} = {sel} ? {names[hi]} : {names[lo]};")
    if [check[n] for n in roots] != functions:
        raise ValueError("BDD reordering changed a completed function")
    selected = dict(zip(outputs, roots))
    for i in range(32):
        expr = (f"FazyFetch_nativeWord[{i}] | {names[selected[i]]}" if i in selected
                else f"dc_original[{i}]")
        lines.append(f"  assign dc_data[{i}] = {expr};")
    return lines, dict(outputs=outputs, candidates=len(results), launch_pins=pins, minimum=smallest, selected=stats)
