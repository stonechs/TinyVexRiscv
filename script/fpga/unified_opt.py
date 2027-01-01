"""A-H generic decoder experiments, independent of device mapping."""
import argparse
import hashlib
import json
from pathlib import Path
from auto_c_fields import unpack
from auto_decode import dump
from unified_logic import Logic, equations
from unified_emit import decoder, emit


def optimize(root, exe):
    if not __debug__:
        raise RuntimeError("Python assertions required")
    b = Logic()

    def read(file):
        return json.loads((root/file).read_text())

    values = unpack(b, read("B/functions.json"))
    names = read("care/names.json")
    single, joint = [unpack(b, read("care/"+key+".json"), "care") for key in ("single", "joint")]
    n = len(values)
    if not (len(names) == len(single) == len(joint) == n):
        raise ValueError("Inconsistent cuts")
    assert all(not b.diff(x, y) for x, y in zip(single, joint))
    # Normalize to two-level covers once, before measuring DC gains.
    base = [1]*n

    def cost(i, c):
        return b.best(b.both(values[i], c), b.diff(c, values[i]))[0]

    i = max(range(n), key=lambda i: cost(i, 1)-cost(i, single[i]))
    isolated = base.copy()
    isolated[i] = single[i]
    print("Best single substitution", i, names[i], flush=True)
    for key, masks in [("exact", base), ("C", isolated), ("D", joint), ("E", joint),
                       ("F", joint), ("G", joint)]:
        out = root/key
        out.mkdir()
        if key == "F":
            cols = b.minimize(cols, out, exe)
        elif key != "G":
            cols = b.phase(b.covers(values, masks, key=="E"))
        b.check(cols)
        for a, r, members, _ in cols:
            for j, neg in members:
                v = b.inv(values[j]) if neg else values[j]
                assert not b.diff(b.both(masks[j], v), a)
                assert not b.diff(b.diff(masks[j], v), r)
        body = equations(cols, key=="G")
        module = decoder(root, n, body)
        (out/"decoder.v").write_text(module)
        emit(root, out, module, n)
        stat = dict(columns=len(cols), products=len({c for _, _, _, seq in cols for c in seq}),
                    literals=sum(len(p) for _, _, _, seq in cols for p in seq),
                    operators=sum(body.count(c) for c in "&|~"),
                    sha256=hashlib.sha256((out/"MuraxJtag.v").read_bytes()).hexdigest())
        dump(out/"columns.json", [members for _, _, members, _ in cols])
        dump(out/"stats.json", stat)
        print(key, stat, "SAT PASS", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("espresso", type=Path)
    args = parser.parse_args()
    optimize(args.root, args.espresso.resolve(strict=True))
