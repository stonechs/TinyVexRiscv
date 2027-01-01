"""B-D. Derive single and joint word masks from a Scala C2 processor."""
import argparse
import shutil
from pathlib import Path

from auto_decode import prepare, prove, run, dump
from auto_consumers import probe
from auto_functions import truth
from auto_c_care import instrument, masks
from auto_c_fields import extract


def derive(raw, root):
    if not __debug__:
        raise RuntimeError("Enable Python assertions for the formal checks")
    src = raw / "MuraxJtag.v"
    ab, obs = root / "B", root / "care"
    if ab.exists() or obs.exists():
        raise FileExistsError("Choose a fresh analysis directory")
    graph, inside, roots, users, names = prepare(src, ab)
    (root / "A").mkdir()
    for source in raw.glob("MuraxJtag.v*"):
        shutil.copy2(source, root / "A" / source.name)
    truth(ab)
    prove(ab)
    _, fields = extract(ab, root / "fields")
    # The step predicate is taken from the reference only. Re-prove that
    # serial states are reached only on step instructions before using it.
    instrument(root / "invariant", src.read_text(), raw)
    obs.mkdir()
    shutil.copy2(ab / "cpu.v", obs / "cpu.v")
    serial = graph["netnames"]["execute_FazyShift_step"]["bits"]
    probe(obs, graph, inside, roots, users, names, serial=serial)
    v = (obs / "check.v").read_text()
    v = v.replace("output bad);", "output bad,output [2:0] eventno);")
    v = v.replace("endmodule", "assign eventno=id?0:ex?1:iter?2:mem?3:redirect?4:5;\nendmodule")
    (obs / "mapped.v").write_text(v)
    dump(obs / "names.json", [names.get(w, f"bit_{w}") for w in roots])
    run(obs, "prep", "read_verilog -defer +/gowin/cells_sim.v; read_verilog cpu.v consumer.v mapped.v; "
        "hierarchy -check -top check; proc; flatten; opt; setundef -zero; opt; check -assert; "
        "write_smt2 -stbv mapped.smt2; techmap; opt; aigmap; write_json graph.json")
    masks(obs, fields, "single,joint")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("root", type=Path)
    args = parser.parse_args()
    derive(args.raw, args.root)
