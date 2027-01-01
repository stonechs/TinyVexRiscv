"""Recheck the final cut, storage aliases and joint freedom independently of Z3."""
from pathlib import Path
import hashlib
import re
import json
import shutil
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/"script/fpga"))
from auto_decode import run, prove
from unified_emit import proof, storage


def verify(root):
    if not __debug__:
        raise ValueError("Assertions required")
    def read(name):
        return json.loads((root/name).read_text())
    boundary = read("B/boundary.json")
    n = len(boundary["outputs"])
    assert hashlib.sha256((root/"A/MuraxJtag.v").read_bytes()).hexdigest() == boundary["source_sha256"]
    assert storage((root/"B/MuraxJtag.v").read_text()) == (root/"split/MuraxJtag.v").read_text()
    assert "Equivalence successfully proven!" in (root/"B/proof.log").read_text()
    h = root/"host_aligned"
    h.mkdir(exist_ok=True)
    shutil.copy2(root/"B/original.v", h/"original.v")
    for f in (root/"B").glob("MuraxJtag.v*.bin"):
        shutil.copy2(f, h/f.name)
    # equiv_make matches common names by packed position, not by HDL
    # subscript. Bind the gold [12:0] bus to the [12:0] alias, leaving
    # the physical [12:1] register in place with a private proof name.
    rtl = storage((root/"B/cpu.v").read_text())
    assert "reg [12:1] FazyFetch_base;" in rtl
    assert "wire [12:0] FazyFetch_base_alias;" in rtl
    rtl = re.sub(r"\bFazyFetch_base\b", "physical_pc", rtl)
    rtl = re.sub(r"\bFazyFetch_base_alias\b", "FazyFetch_base", rtl)
    (h/"cpu.v").write_text(rtl)
    prove(h)
    print("Restored register names CPU proof PASS", flush=True)
    for key in ["A", "split"]:
        proof(root, root/key, (root/"split/decoder.v").read_text(), n)
    # SAT over every simultaneous subset, all words and both bank orders.
    # Rebuild the constraint from the saved joint truth table, no SMT cache.
    folder = root/"care"
    table = read("care/joint.json")
    assert table["names"] == [s["name"] for s in boundary["outputs"]]
    top = (folder/"check.v").read_text()
    digits = ["wire [31:0] word = half ? {banks[15:0],banks[31:16]} : banks;",
              f'wire [{len(table["nodes"])-1}:0] mask;', "assign mask[1:0]=2'b10;"]
    for k, (i, lo, hi) in enumerate(table["nodes"][2:], 2):
        digits.append(f"assign mask[{k}] = word[{i}] ? mask[{hi}] : mask[{lo}];")
    depends = ",".join(f"mask[{x}]" for x in reversed(table["care"]))
    expr = "assign bad=|changed;"
    assert top.count(expr) == 1
    top = top.replace(expr, "\n".join(digits)+f"\nassign bad=(|changed) && !(|(flips & {{{depends}}}));")
    (folder/"joint_check.v").write_text(top)
    run(folder, "joint_check", "read_verilog -defer +/gowin/cells_sim.v; "
        "read_verilog cpu.v consumer.v joint_check.v; hierarchy -check -top check; "
        "proc; flatten; opt; check -assert; sat -verify -prove bad 0")
    print("Joint mask independent SAT PASS", flush=True)
    for key in ("exact", "C", "D", "E", "F", "G", "reuse"):
        out = root/key
        src = out/"MuraxJtag.v"
        if not src.exists() and key == "reuse":
            continue
        assert read(f"{key}/stats.json")["sha256"] == hashlib.sha256(src.read_bytes()).hexdigest()
        dec = (out/"decoder.v").read_text()
        assert dec in src.read_text()
        assert "no model found: SUCCESS" in (out/"phase.log").read_text()
        assert not any(token in dec for token in ("LUT4", "MUX2_LUT", "D6.v"))
    # An inverted short-instruction flag must break the observer.
    i, = [i for i, name in enumerate(table["names"]) if name == "execute_SHORT_INST"]
    dec = (root/"G/decoder.v").read_text()
    lhs = f"assign decoded[{i}] = "
    assert dec.count(lhs) == 1
    neg = root/"negative"
    neg.mkdir(exist_ok=True)
    try:
        proof(root, neg, dec.replace(lhs, lhs+"~"), n)
    except RuntimeError:
        assert "proof did fail" in (neg/"phase.log").read_text()
    else:
        raise AssertionError("Corrupt short flag accepted")
    print("Generated stages and negative test PASS", flush=True)


if __name__ == "__main__":
    verify(Path(sys.argv[1]))
