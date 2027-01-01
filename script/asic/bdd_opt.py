"""BDD/SAT resubstitution on the complete C2 multilevel decoder, before mapping."""
import argparse
from collections import Counter
import hashlib
from pathlib import Path

from auto_decode import dump
from bdd_network import Network
from unified_emit import decoder, emit


def replacement(g, w, mask, pool, output=None, dc_only=False, zero=False):
    ok = g.compatible(g.v[w], mask)
    best = None
    for v in sorted(pool, key=str):
        if v == w or g.depth[v] > g.depth[w]:
            continue
        for neg in (False, True):
            f = g.inv(g.v[v]) if neg else g.v[v]
            if (dc_only and f == g.v[w]) or not ok(f):
                continue
            gain = g.removable(w, (v,), output)-int(neg)
            if gain < int(not zero) or g.depth[v]+int(neg) > g.depth[w]:
                continue
            key = (-gain, g.depth[v]+int(neg), neg, str(v))
            if best is None or key < best[0]:
                best = key, "!" if neg else "", (v,)
    return best


def isolate(g):
    # Maximize the saving of a single substitution within its original cone.
    # Do not stack multiple otherwise legal single-bit changes.
    choices = []
    for i, w in enumerate(g.outputs):
        c = g.masks["single"][i]
        if c != 1:
            opt = replacement(g, w, c, g.ancestors(w) | {"0","1"}, i, True)
            if opt:
                choices.append((opt[0], i, opt))
    if choices:
        _, i, (_, op, args) = min(choices)
        single = [1]*len(g.outputs)
        single[i] = g.masks["single"][i]
        g.replace(g.outputs[i], op, args, single, i)


def joint(g):
    # Start from the exact cut. A single-output optimum need not be jointly safe.
    masks = g.masks["joint"]
    for i, w in enumerate(g.outputs):
        if masks[i] == 1:
            continue
        opt = replacement(g, w, masks[i], g.ancestors(w) | {"0","1"}, i, True)
        if opt:
            g.replace(w, *opt[1:], masks, i)


def share(g):
    # Outputs retain their pin numbers. An inverse is a real gate charged to
    # the cost, while two aliases of the same source have no extra cost.
    masks = g.masks["joint"]
    for i in sorted(range(len(masks)), key=lambda i: (-g.depth[g.outputs[i]], i)):
        w = g.outputs[i]
        if g.outputs.count(w) > 1:
            continue
        opt = replacement(g, w, masks[i], g.live, i, zero=True)
        if opt:
            g.replace(w, *opt[1:], masks, i)


def resubstitute(g):
    # Include all currently live internal signals. Depth monotonicity prevents
    # cycles. Recompute observability whenever a substitution changes the DAG.
    counts = Counter()
    while True:
        before = g.weight
        for w in reversed(g.order.copy()):
            if w not in g.net:
                continue
            mask = g.internal_care(w)
            counts["checked"] += 1
            counts["dc"] += int(mask != 1)
            opt = replacement(g, w, mask, g.v)
            if opt:
                g.replace(w, *opt[1:], g.masks["joint"])
        if g.weight == before:
            break
    return dict(counts)


def snapshot(g, root, name, start, extra=None):
    masks = g.masks["joint"]
    if name == "exact":
        masks = [1]*len(g.gold)
    if name == "C":
        masks = g.masks["single"]
    changed = g.verify(masks)
    if name == "C" and len(changed) > 1:
        raise ValueError("Single care used on multiple outputs")
    out = root/name
    out.mkdir()
    body = g.body()
    module = decoder(root, len(g.outputs), body)
    (out/"decoder.v").write_text(module)
    emit(root, out, module, len(g.outputs))
    stat = dict(nodes=len(g.net), cost=g.weight, depth=max(g.depth.values()),
                sources=len(g.live), changed=changed, edits=g.changes[start:], search=extra,
                sha256=hashlib.sha256((out/"MuraxJtag.v").read_bytes()).hexdigest())
    dump(out/"stats.json", stat)
    print(name, "nodes", len(g.net), "cost", g.weight, "depth", stat["depth"],
          "sources", len(g.live), "changed", changed, "edits", len(stat["edits"]),
          extra, "SAT PASS", flush=True)


def optimize(root):
    from bdd_windows import restructure
    if not __debug__:
        raise RuntimeError("Python assertions required")
    g = Network(root)
    snapshot(g, root, "exact", 0)
    isolate(g)
    snapshot(g, root, "C", 0)
    g = Network(root)
    for name, fn in [("D", joint), ("E", share), ("F", resubstitute), ("G", restructure)]:
        start = len(g.changes)
        extra = fn(g)
        snapshot(g, root, name, start, extra)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    optimize(parser.parse_args().root)
