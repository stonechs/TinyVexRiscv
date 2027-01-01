"""Exercise the actual D6 area path and the C2 and RVI fallbacks."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
ASIC = ROOT / "script/asic"
sys.path.insert(0, str(ASIC))
from d6_area import adapt
from nangate45 import LIBRARIES


def check(build, rvi, work, technologies):
    def run(src, out, tech, *flags):
        cmd = [sys.executable, "-B", ASIC/"nangate45.py", src, "--out", out, "--tech", tech, *flags]
        subprocess.run(cmd, check=True)
        report = json.loads((out/tech/"area.json").read_bytes())
        for name, digest in report["inputs_sha256"].items():
            assert hashlib.sha256((src/name).read_bytes()).hexdigest() == digest
        for mode in ("logic", "with_rf"):
            assert report[mode]["soc"]["total_ge"] > report[mode]["cpu"]["total_ge"] > 0
        return report

    raw = (build/"D6.v").read_text()
    model = adapt(raw)
    assert not re.search("^SDPB ", model, re.M)
    assert re.findall("^LUT.*", raw, re.M) == re.findall("^LUT.*", model, re.M)
    for pattern, wrong in [(r"BIT_WIDTH_0=32", "BIT_WIDTH_0=16"),
                           (r"(?m)^SDPB .*", "unexpected_cell ("),
                           (r"(?m)^\s*\.CEA\(.*", ".CEA(GND),"),
                           (r"(?m)^\s*\.ADA\(\{GND,", ".ADA({VCC,"),
                           (r"(?m)^\s*\.CLKA\(.*", ".CLKA(sys_clk),"),
                           (r"\.GSRI\(VCC\)", ".GSRI(GND)")]:
        changed, n = re.subn(pattern, wrong, raw, count=1)
        assert n == 1
        try:
            adapt(changed)
        except ValueError:
            continue
        raise AssertionError(f"Accepted incompatible D6 input: {pattern}")

    # A partial D6 build must not silently revert to C2.
    standalone = work/"board"
    (standalone/"intermediate").mkdir(parents=True)
    (standalone/"intermediate/manifest.json").write_text("{}")
    p = subprocess.run([sys.executable, "-B", ASIC/"nangate45.py", standalone],
                       capture_output=True, text=True)
    assert p.returncode and "Missing D6.v" in p.stderr
    for name in ("D6.v", "gw_jtag.v"):
        shutil.copy2(build/name, standalone/name)

    # Mirror word_route.run's reversible identifier escaping. This isolates
    # the D3-D6 substitutions from the effect of starting with a mapped board.
    runs = build.with_name(build.name+"_work")/"opt/runs"
    def flattened(name):
        return re.sub(r"\\\S+", lambda m: m[0].replace("/", "__H__"), (runs/name).read_text())
    assert flattened("d6.v") == raw
    control = work/"control_input"
    control.mkdir()
    (control/"D6.v").write_text(flattened("control.v"))
    shutil.copy2(build/"gw_jtag.v", control/"gw_jtag.v")

    for tech in technologies:
        auto = run(standalone, work/"d6", tech)
        assert auto["source"] == "d6" and set(auto["inputs_sha256"]) == {"D6.v","gw_jtag.v"}
        adapted = work/"d6"/tech/"d6_asic.v"
        assert adapted.read_text() == model
        assert hashlib.sha256(adapted.read_bytes()).hexdigest() == auto["adapted_sha256"]
        assert run(build, work/"c2", tech, "--source", "rtl")["source"] == "rtl"
        run(control, work/"control", tech, "--source", "d6")
    assert run(rvi, work/"rvi", "nangate45")["source"] == "rtl"
    print("PASS D6 area, C2 comparison, mapped control, RVI fallback and invalid inputs", work)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Python assertions required")
    parser = argparse.ArgumentParser()
    parser.add_argument("--all-tech", action="store_true")
    args = parser.parse_args()
    version = (ROOT/"VERSION").read_text().strip().replace(".", "")
    base = ROOT/"build"/f"asic_v{version}"
    work = Path(tempfile.mkdtemp(prefix="test_d6_area_", dir=ROOT/"build"))
    print("Checking", work, flush=True)
    check(Path(str(base)+"_rvc_d6_soc"), Path(str(base)+"_soc"), work,
          LIBRARIES if args.all_tech else ["nangate45"])
