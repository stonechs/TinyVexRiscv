"""Replay each generic edit on the Scala graph, with no FPGA netlist inputs."""
import hashlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/"script/fpga"))
from bdd_network import load, Network
from bdd_windows import OPS
from unified_emit import decoder
from unified_test import verify


def replay(root):
    if not __debug__:
        raise RuntimeError("Assertions required")
    g = Network(root)
    n = len(g.outputs)
    assert len(set(g.gold)) == 68 and n == 72
    assert all(not g.b.lut(2, (s, j)) for s, j in zip(g.masks["single"], g.masks["joint"]))
    for code, op in OPS.items():
        args = (g.b.node(0, 0, 1), g.b.node(1, 0, 1))
        assert g.calc(op, args[::-1] if code in (4, 13) else args) == g.b.lut(code, args)
    for key in ("exact", "C", "D", "E", "F", "G"):
        if key == "D":
            g = Network(root)
        info = load(root, key+"/stats.json")
        masks = g.masks["joint"]
        if key == "exact":
            masks = [1]*n
            assert not info["edits"]
        if key == "C":
            assert len(info["edits"]) == 1
            masks = [1]*n
            j = info["edits"][0]["output"]
            masks[j] = g.masks["single"][j]
        if key == "G":
            assert info["search"]["windows"] == info["search"]["unsat"]+len(info["edits"])
        for edit in info["edits"]:
            w, op, args, idx = (edit[k] for k in ("target", "op", "inputs", "output"))
            assert idx is None or g.outputs[idx] == w
            assert all(x in g.v and g.depth[x] <= g.depth[w] and x != w for x in args)
            if idx is None:
                # Validate each replacement against its own local mask,
                # recomputed with all earlier edits in place.
                val = g.calc(op, tuple(g.v[x] for x in args)) if op else g.v[args[0]]
                assert g.compatible(g.v[w], g.internal_care(w))(val)
            g.replace(w, op, args, masks, idx)
            assert g.changes[-1] == edit
        assert g.verify(masks) == info["changed"]
        assert (g.weight, len(g.net), max(g.depth.values())) == (info["cost"], info["nodes"], info["depth"])
        module = decoder(root, n, g.body())
        assert module == (root/key/"decoder.v").read_text()
        assert module in (root/key/"MuraxJtag.v").read_text()
        assert info["sha256"] == hashlib.sha256((root/key/"MuraxJtag.v").read_bytes()).hexdigest()
        print("Replay PASS", key, len(info["edits"]), flush=True)
    assert not any("espresso" in k.lower() for k in sys.modules)


if __name__ == "__main__":
    dest = Path(sys.argv[1])
    replay(dest)
    verify(dest)
