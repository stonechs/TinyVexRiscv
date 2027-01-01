"""Generic decoder emission. Restore Scala storage names for the unmodified board SDC."""
import json
import re
import shutil
from pathlib import Path
from auto_decode import run


def storage(text):
    # Plain Yosys Verilog splits each multi-alias Q into a register and
    # an alias. Preserve the original bit numbers, including the tied PC[0].
    for width, name in [(6, "execute_FazyShift_state"), (12, "FazyFetch_base"),
                        (30, "FazyPipeline_upper"), (2, "FazyPipeline_lane")]:
        found = re.findall(rf"  reg \[{width-1}:0\] (_\d+_);\n  always @\([^\n]*\)\n"
                           rf"(?:(?!  assign)[^\n]*\n){{1,3}}  assign [^\n]+ = \1;", text)
        if width == 12:
            found = [w for w in found if f"reg [11:0] {w};\n  always @(negedge" in text]
        tmp, = found
        if name == "FazyFetch_base":
            text = text.replace("reg [11:0] "+tmp+";", "reg [12:1] "+tmp+";")
        text = re.sub(rf"\b{name}\b", name+"_alias", text)
        text = re.sub(rf"\b{tmp}\b", name, text)
    return text


def boundary(root):
    d = root / "split"
    d.mkdir()
    src = (root / "B/MuraxJtag.v").read_text()
    rtl = storage(src)
    (d / "MuraxJtag.v").write_text(rtl)
    dec = (root / "B/cpu.v").read_text().split("endmodule")[0]+"endmodule\n"
    (d / "decoder.v").write_text(dec)
    return d


def decoder(root, n, body):
    fields = json.loads((root / "fields/functions.json").read_text())
    info = json.loads((root / "B/split.json").read_text())["modules"]
    inst = info["VexRiscv"]["netnames"]["execute_INSTRUCTION"]["bits"]
    taps = [inst.index(w) for w in info["AsicNanoDecode"]["ports"]["trace"]["bits"]]
    # Preserve the expanded instruction as a non-consuming simulation tap.
    # It never drives a data/control pin, and synthesis prunes the view.
    view = ["  wire [1:0] mon = 2'b10;"]
    def mon(x):
        return f"mon[{x}]" if x < 2 else f"view_{x}"
    for j, (i, lo, hi) in enumerate(fields["nodes"][2:], 2):
        view.append(f"  wire view_{j} = word[{i}] ? {mon(hi)} : {mon(lo)};")
    view += [f"  assign monitor[{i}] = {mon(v)};" for i, v in enumerate(fields["roots"][:32])]
    view += [f"  assign trace[{i}] = monitor[{v}];" for i, v in enumerate(taps)]
    return f"""module AsicNanoDecode(input [31:0] banks, input half, output [{n-1}:0] decoded,
                      output [{len(taps)-1}:0] trace, output [31:0] monitor);
  wire [31:0] word = half ? {{banks[15:0],banks[31:16]}} : banks;
{body}
  // Original simulation trace, unused by the processor.
""" + "\n".join(view)+"\nendmodule\n"


def emit(root, out, module, n):
    ref = (root / "split/MuraxJtag.v").read_text()
    a, b = ref.split("module AsicNanoDecode(")
    b = b.split("endmodule", 1)[1]
    if len(re.findall(r"\bexecute_INSTRUCTION\b", b)) != 33:
        raise ValueError("Review the changed trace interface")
    b, replaced = re.subn(r"^  assign execute_INSTRUCTION\[\d+\] = [^;]+;\n", "", b, flags=re.M)
    assert replaced == 32 and b.count("  AsicNanoDecode auto_decode (") == 1
    b = b.replace("  AsicNanoDecode auto_decode (", "  AsicNanoDecode auto_decode (\n    .monitor(execute_INSTRUCTION),")
    (out/"MuraxJtag.v").write_text(a+module+b)
    for f in (root / "B").glob("MuraxJtag.v*.bin"):
        shutil.copy2(f, out/f.name)
    proof(root, out, module, n)


def proof(root, out, module, n):
    obs = root/"care"
    for name in ("cpu.v", "consumer.v"):
        shutil.copy2(obs/name, out/name)
    top = (obs/"check.v").read_text().replace(f"input [{n-1}:0] flips,", "")
    top = top.replace(" Consumer trial(", f""" wire [{n-1}:0] proposed;
 Candidate candidate(.banks(banks),.half(half),.decoded(proposed));
 Consumer trial(""").replace("values^flips", "proposed")
    if "flips" in top or ".decoded(proposed)" not in top:
        raise ValueError("Unexpected observer interface")
    (out/"candidate.v").write_text(module.replace("module AsicNanoDecode(", "module Candidate(")+top)
    run(out, "phase", "read_verilog -defer +/gowin/cells_sim.v; read_verilog cpu.v consumer.v candidate.v; "
        "hierarchy -check -top check; proc; flatten; opt; check -assert; "
        "sat -verify -prove bad 0 -show banks,half,rsp,phase,changed")



if __name__ == "__main__":
    import sys
    boundary(Path(sys.argv[1]))
