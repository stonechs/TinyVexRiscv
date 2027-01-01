"""Carry the PC13/S36 compressed instruction care relation into hierarchical Yosys mapping."""
import hashlib
import json
from pathlib import Path
import shutil
import sys
from types import SimpleNamespace

FPGA = Path(__file__).resolve().parents[1] / "fpga"
sys.path.insert(0, str(FPGA))
from auto_c_care import observe_fields
from auto_c_fields import extract, inputs, unpack
from auto_decode import DEC, dump, prepare, run
from auto_functions import truth
from care_ports import line
from f2_project import Projection
from ge_decode import boolean, cover_solver
from rvc_dc import FIELD
from rvc_f2 import E_PROFILE
from word_net import Diagram


def producer(out, b):
    """Derive the legal halfwords from the same Verilog contract as F2-E."""
    out.mkdir()
    (out / "cpu.v").write_text(f"""module {DEC}(input [31:0] banks, input half, output decoded);
    wire [15:0] h = half ? banks[31:16] : banks[15:0];
    {E_PROFILE}
    assign decoded = atto_normal;
endmodule
""")
    truth(out)
    valid, = unpack(b, json.loads((out / "functions.json").read_text()))
    if b.deps(valid) - set(range(16)) or b.vector(valid).bit_count() != 28460:
        raise ValueError("Unexpected S36 compressed domain")
    return valid


def expression(cubes, inverse):
    def term(cube):
        return "(" + " & ".join(("~" if i < 0 else "") + f"dc_h[{abs(i)-1}]" for i in cube) + ")" if cube else "1'b1"
    data = " | ".join(map(term, cubes)) or "1'b0"
    return ("~" if inverse else "") + "(" + data + ")"


def decode(b, fields, valid, masks, completions=None):
    """Project ON/OFF sets onto the first halfword and share the original native path."""
    model = SimpleNamespace(b=b)
    neg, both, either = boolean(model)
    solve = cover_solver(model)
    project = Projection(b)
    if len(fields) != 38 or len(masks) != 37 or fields[0] != fields[1]:
        raise ValueError("Unexpected C2 field layout")
    # Preserve zero padding and the break encoding in addition to the S36 domain.
    def eq(k):
        q = 1
        for i in reversed(range(16)):
            q = b.node(i, 0, q) if k >> i & 1 else b.node(i, q, 0)
        return q
    special = either(eq(0), eq(0x9002))
    # In C2 these fields still feed lowImm. The independent lowImm output of
    # the seed relation cannot mask a branch/store offset or an I immediate.
    native = both(b.node(0, 0, 1), b.node(1, 0, 1))
    split = both(fields[5], neg(fields[2]))
    lines, rows, guards = [], [], {}
    for i, v in enumerate(fields[:32]):
        c = masks[max(i-1, 0)]  # inst[1:0] is a single perturbation in the RTL mask.
        if 7 <= i <= 11:
            c = either(c, both(split, masks[32 + i - 7]))
        if 20 <= i <= 24:
            c = either(c, both(neg(split), masks[32 + i - 20]))
        for j in sorted(b.deps(c) - set(range(16))):
            c = project.drop(c, j)  # Existential care is conservative for every upper half.
        c = either(special, both(c, valid))
        on, off = both(c, v), either(native, both(c, neg(v)))
        if (b.deps(on) | b.deps(off)) - set(range(16)):
            raise ValueError("A compressed output depends on the adjacent instruction")
        choices = []
        for _, a, z in project.supports(on, off):
            for inv, lo, no in [(False, a, z), (True, z, a)]:
                cubes, result = solve(lo, neg(no))
                value = neg(result) if inv else result
                if both(c, b.lut(6, (v, value))):
                    raise ValueError("Incorrect care-set completion")
                choices.append((sum(map(len, cubes)) + len(cubes), inv, cubes, value))
        _, inv, cubes, value = min(choices)
        changed = b.vector(both(valid, b.lut(6, (v, value)))).bit_count()
        if completions is not None:
            # Keep the original factored network when no legal fill changes.
            completions.append(value if changed else None)
        required = either(c, native)
        if required not in guards:
            mask, _ = solve(required, required)
            guards[required] = f"dc_mask_{len(guards)}"
            lines.append(f"  wire {guards[required]} = {expression(mask, False)};")
        lines.append(f"  assign dc_care[{i}] = {guards[required]};")
        data = f"(FazyFetch_nativeWord[{i}] | {expression(cubes, inv)})" if changed else f"dc_original[{i}]"
        lines.append(f"  assign dc_data[{i}] = {data};")
        rows.append(dict(bit=i, care=b.vector(c).bit_count(), rewritten=bool(changed),
                         consumer_dc=b.vector(both(valid, neg(c))).bit_count(),
                         changed=changed))
    return lines, rows


def rewrite(gold, lines, *, proof=False):
    original = line(gold, FIELD)
    anchor = f"  assign {FIELD} = {original};"
    if gold.count(anchor) != 1 or "dc_h" in gold:
        raise ValueError("Unexpected C2 expansion boundary")
    decl = [f"  wire [31:0] dc_original = {original};",
            "  wire [15:0] dc_h = FazyFetch_firstHalf;",
            "  wire [31:0] dc_care, dc_data, dc_short;"]
    for i in range(32):
        free = f"delta[{i}]" if proof else "1'bx"
        decl.append(f"  assign dc_short[{i}] = dc_care[{i}] ? dc_data[{i}] : {free};")
    data = "dc_short"
    if proof:
        data = f"delta[32] ? {data} : dc_original"
    return gold.replace(anchor, "\n".join(decl + lines + [f"  assign {FIELD} = {data};"]))


def prove(out, raw, gold, lines):
    """Give each X an independent SAT input. The actual C2 consumers see all flips together."""
    out.mkdir()
    for image in raw.glob("MuraxJtag.v*.bin"):
        shutil.copy2(image, out / image.name)
    body = rewrite(gold, lines, proof=True).split("module VexRiscv (")[1].split("endmodule")[0]
    observe_fields(out, body, 33)
    f = out / "check.v"
    text = f.read_text()
    guard = """wire [15:0] h = half ? banks[31:16] : banks[15:0];
    """ + E_PROFILE + """
    wire required = (&h[1:0]) || atto_normal || h==0 || h==16'h9002 || boot;
    assign bad=required && |changed;"""
    if text.count("assign bad=|changed;") != 1:
        raise ValueError("Unexpected consumer miter")
    f.write_text(text.replace("assign bad=|changed;", guard))
    run(out, "compare", "read_verilog -defer +/gowin/cells_sim.v; read_verilog cpu.v consumer.v check.v; "
        "hierarchy -check -top check; proc; flatten; opt; check -assert; "
        "sat -verify -set flips[32] 1 -prove bad 0 -show banks,half,rsp,phase,flips,changed")


def apply(work, *, bdd_sta=False, report=None):
    if not __debug__:
        raise RuntimeError("RVC care proofs require Python assertions")
    src = work / "MuraxJtag.v"
    gold = src.read_text()
    out = work / "rvc_dc"
    prepare(src, out / "split")
    m, fields = extract(out / "split", out / "fields")
    if inputs(gold, m) != ("FazyFetch_firstHalf", "FazyFetch_nativeWord"):
        raise ValueError("Expected PC13 C2 decompressor")
    b = Diagram()
    valid = producer(out / "domain", b)
    seed = (FPGA / "rvc_d6_rtl.json").read_bytes()
    hints = json.loads(seed)
    values = []
    lines, rows = decode(b, unpack(b, fields), valid, unpack(b, hints, "care"), values)
    if bdd_sta:
        from bdd_sta import launches, optimize
        source = hashlib.sha256(src.read_bytes()).hexdigest()
        data, stats = optimize(b, values, launches(source, report))
        # Keep independent perturbations for the joint consumer proof only.
        lines = [s for s in lines if not s.startswith("  assign dc_data[")] + data
    prove(out / "proof", work, gold, lines)
    if bdd_sta:
        original = f"  assign {FIELD} = {line(gold, FIELD)};"
        replacement = [f"  wire [31:0] dc_original = {line(gold, FIELD)};",
                       "  wire [15:0] dc_h = FazyFetch_firstHalf;",
                       "  wire [31:0] dc_data;", *data, f"  assign {FIELD} = dc_data;"]
        rtl = gold.replace(original, "\n".join(replacement))
        if rtl == gold or "dc_care[" in rtl:
            raise ValueError("Failed to replace compressed expansion")
    else:
        rtl = rewrite(gold, lines)
    src.write_text(rtl)
    info = dict(sha256=hashlib.sha256(src.read_bytes()).hexdigest(),
                mask_sha256=hashlib.sha256(seed).hexdigest(), compressed=28460,
                consumer_sat=True, independent_x=32, fields=rows)
    if bdd_sta:
        info.update(bdd_sta=stats, independent_x=0, proof_perturbations=32)
    dump(out / "care.json", info)
    return info


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("--bdd-sta", action="store_true")
    parser.add_argument("--bdd-sta-report", type=Path)
    args = parser.parse_args()
    apply(args.work, bdd_sta=args.bdd_sta, report=args.bdd_sta_report)
