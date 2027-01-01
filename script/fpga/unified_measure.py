"""Measure every independently emitted, verified version with the same RF25 constraints."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys

from auto_c_route import prepare_board, route


def measure(root, raw, key, target):
    out = root/key
    digest = hashlib.sha256((raw/"MuraxJtag.v").read_bytes()).hexdigest()
    if digest != json.loads((root/"B/boundary.json").read_text())["source_sha256"]:
        raise ValueError("Analysis and source RTL differ")
    if key in ("A", "split"):
        from unified_emit import storage
        expected = (raw/"MuraxJtag.v").read_text() if key == "A" else storage((root/"B/MuraxJtag.v").read_text())
        if (out/"MuraxJtag.v").read_text() != expected:
            raise ValueError("Unexpected baseline RTL")
        if "Equivalence successfully proven!" not in (root/"B/proof.log").read_text():
            raise ValueError("Missing CPU proof")
    else:
        stat = json.loads((out/"stats.json").read_text())
        if hashlib.sha256((out/"MuraxJtag.v").read_bytes()).hexdigest() != stat["sha256"]:
            raise ValueError("RTL differs from the verified version")
        if "no model found: SUCCESS" not in (out/"phase.log").read_text():
            raise ValueError("Missing SAT proof")
    if target == "asic":
        # The board shell and RF image are source files. No fitted design,
        # D6 intermediate, Gowin installation or FPGA run is needed.
        separate = root/"asic"/key
        separate.mkdir(parents=True)
        shutil.copy2(out/"MuraxJtag.v", separate/"MuraxJtag.v")
        prepare_board(raw, separate)
        out = separate
    else:
        route(raw, out)
        if target == "fpga":
            return
    for tech in ("nangate45", "saed32", "sky130"):
        subprocess.run([sys.executable, "-B", Path(__file__).resolve().parents[1]/"asic/nangate45.py", out,
                        "--source", "rtl", "--tech", tech], check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("raw", type=Path)
    parser.add_argument("keys", nargs="+")
    parser.add_argument("--target", choices=["asic", "fpga", "both"], default="both")
    args = parser.parse_args()
    for stage in args.keys:
        measure(args.root, args.raw, stage, args.target)
