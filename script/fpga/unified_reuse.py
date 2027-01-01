"""G alternative: resubstitute the original multilevel subexpressions under the joint mask."""
import hashlib
import json
from pathlib import Path
import re
import sys

from auto_c_fields import unpack
from auto_decode import dump
from unified_emit import decoder, emit
from unified_logic import Logic, equations


def reuse(root):
    if not __debug__:
        raise RuntimeError("Python assertions required")
    b = Logic()

    def read(name):
        return json.loads((root/name).read_text())

    vals = unpack(b, read("B/functions.json"))
    care = unpack(b, read("care/joint.json"), "care")
    names = read("F/columns.json")
    n = len(vals)
    # The original word functions are available as multilevel expressions.
    # Check both polarities on the whole care set of each Espresso column.
    candidates = [(0, "1'b0")] + [(b.node(i, 0, 1), f"word[{i}]") for i in range(32)]
    candidates += [(v, f"orig[{i}]") for i, v in enumerate(vals)]
    funcs = []
    for v, name in candidates:
        for inv in [False, True]:
            f = b.inv(v) if inv else v
            funcs.append((b.best(f, b.inv(f))[0], f, ("~" if inv else "")+name))
    cubes = [[] for _ in names]
    for row in (root/"F/optimized.pla").read_text().splitlines():
        if not row or row.startswith((".", "#")):
            continue
        pat, bits = row.split()
        for j, bit in enumerate(bits):
            if bit == "1":
                cubes[j].append(tuple(i if v == "1" else -i for i, v in enumerate(pat,1) if v != "-"))
    residual, lines, used = [], [], []
    for j, members in enumerate(names):
        a = r = 0
        for i, neg in members:
            v = b.inv(vals[i]) if neg else vals[i]
            a = b.either(a, b.both(v, care[i]))
            r = b.either(r, b.diff(care[i], v))
        assert not b.both(a, r)
        valid = [(cost, len(expr), expr) for cost, f, expr in funcs
                 if not b.diff(a, f) and not b.both(r, f)]
        # Keep small joint cover terms when a full original function would
        # re-introduce substantially more literals on unobservable words.
        if not valid or min(valid)[0] > 2*sum(len(p)+1 for p in cubes[j]):
            residual.append((a, r, members, cubes[j]))
            continue
        expr = min(valid)[2]
        used.append((j, expr))
        lines.extend(f"  assign decoded[{i}] = {'~' if neg else ''}({expr});" for i, neg in members)
    b.check(residual)
    orig = (root/"split/decoder.v").read_text().split("endmodule")[0]
    header = f"  wire [{n-1}:0] decoded;"
    if orig.count(header) != 1:
        raise ValueError("Unsupported decoder interface")
    orig = re.sub(r"\bdecoded\b", "orig", orig.split(header+"\n", 1)[1])
    # The monitor in the outer module already supplies the six trace wires.
    orig = re.sub(r"\btrace\b", "old_trace", orig)
    lines += [f"  wire [{n-1}:0] orig;", "  wire [5:0] old_trace;", orig]
    # Move declarations before references (Icarus and Gowin).
    body = "\n".join(lines[-3:]+lines[:-3])+"\n"+equations(residual, True)
    module = decoder(root, n, body)
    out = root/"reuse"
    out.mkdir()
    (out/"decoder.v").write_text(module)
    emit(root, out, module, n)
    stat = dict(original=used, remaining=len(residual),
                sha256=hashlib.sha256((out/"MuraxJtag.v").read_bytes()).hexdigest())
    dump(out/"stats.json", stat)
    print(len(used), "shared columns,", len(residual), "residual, SAT PASS")


if __name__ == "__main__":
    reuse(Path(sys.argv[1]))
