"""Read the AsicNano 33-input/72-output symbolic table. Python 3.10+, standard library."""
import argparse
import csv
import json
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = json.loads((HERE / "window.json").read_bytes())
NODES = DATA["nodes"]


def records(name):
    with (HERE / name).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def evaluate(node, w):
    while node >= 2:
        bit, low, high = NODES[node]
        node = high if w >> bit & 1 else low
    return node


def lookup(half, banks, event=None):
    w = (banks >> 16 | ((banks & 65535) << 16)) if half else banks
    group, = [r for r in DATA["classes"] if evaluate(r[1], w)]
    dc = int(group[2], 16)
    if event:
        dc |= int(DATA["events"][event], 16)
    val = sum(evaluate(n, w) << i for i, n in enumerate(DATA["outputs"]))
    return group[0], w, val, dc


@lru_cache(None)
def size(n, shift=0):
    if n < 2:
        return n << (32 - shift)
    i, lo, hi = NODES[n]
    assert shift <= i < 32
    return (size(lo, i + 1) + size(hi, i + 1)) << (i - shift)


@lru_cache(None)
def intersects(x, y):
    if x < 2 or y < 2:
        return x != 0 and y != 0
    i, l, h = NODES[x]
    j, u, v = NODES[y]
    if i < j:
        u = v = y
    if j < i:
        l = h = x
    return intersects(l, u) or intersects(h, v)


def check():
    if not __debug__:
        raise RuntimeError("Assertions required")
    data = records("window.csv")
    ctrl = records("controls.csv")
    assert len(ctrl) == len(DATA["outputs"]) == 72 and len(data) == 902
    assert len(DATA["classes"]) == 451
    assert sum(int(r["sinks"]) for r in ctrl) == 252
    for i, row in enumerate(ctrl):
        assert int(row["D"]) == i and int(row["root"]) == DATA["outputs"][i]
        for event, val in DATA["events"].items():
            assert (row[event] == "X") == bool((int(val, 16) >> i) & 1)
    seen = []
    for i, (group, root, dc) in enumerate(DATA["classes"]):
        assert size(root) and not any(intersects(root, prev) for prev in seen)
        seen.append(root)
        for h in (0, 1):
            r = data[2*i+h]
            assert (r["group"], int(r["S"])) == (group, h)
            assert int(r["predicate_root"]) == root and int(r["words_per_S"]) == size(root)
            assert r["joint_D72"] == "".join("X" if v == "X" else "K" for v in r["values_D72"])
            assert int(r["joint_D72"].replace("K", "0").replace("X", "1"), 2) == int(dc, 16)
        intersects.cache_clear()
    assert sum(map(size, seen)) == 2**32
    assert sum(int(r["words_per_S"]) for r in data) == 2**33
    cases = records("conflicts54.csv")
    assert len(cases) == 195
    for r in cases:
        x, y = [int(r[k], 16) for k in ("W_a", "W_b")]
        group, _, a, free = lookup(0, x)
        other, _, b, _ = lookup(0, y)
        assert group == other == r["group"]
        k = data[2*(int(group[1:])-1)]["atto54_K33"]
        assert not ((x ^ y) & int(k.replace("K", "1").replace("X", "0"), 2))
        assert (a ^ b) & ~free == sum(1 << int(i) for i in r["different_D"].split())
        assert lookup(1, ((x & 65535) << 16) | (x >> 16)) == lookup(0, x)
    print("PASS: 451 disjoint predicates, 2^33 inputs, 72 outputs, 195 witnesses")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--half", type=int, choices=(0, 1))
    ap.add_argument("--banks", type=lambda v: int(v, 0))
    ap.add_argument("--event", choices=DATA["events"])
    args = ap.parse_args()
    if args.check:
        check()
    else:
        if args.half is None or args.banks is None or not 0 <= args.banks < 2**32:
            ap.error("Specify --half and 32-bit --banks, or use --check")
        group, w, val, free = lookup(args.half, args.banks, args.event)
        bits = "".join("X" if free >> i & 1 else str(val >> i & 1) for i in reversed(range(72)))
        print(f"{group} W={w:08x} raw={val:018x} DC={free:018x} D[71:0]={bits}")
