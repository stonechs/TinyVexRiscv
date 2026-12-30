"""Prepare and verify the four AsicNano FF experiment profiles (PC13, IRQ off)."""
import argparse
import csv
import hashlib
import re
import subprocess
import sys
from pathlib import Path

from reuse25 import HERE, MAPPING, PC, PNR, SDC, TCL

MAPPINGS = {
    "base": MAPPING,
    "a": "5b636cb99dbcba595d7bcc7a69a000fb67fa0254119dd4e789f26c197c93bb70",
    "ac": "f1899ea6ab246f12637d3868b5a29abb82d0a42d390e5053f1ddd5c0e7cc4d15",
    "acb": "0bd9ca3d5dbfc30bbb231cd5ded5d7c8f7b4ce218a9c94b9a5bdb958667e057a",
}
CPU = "murax/system_cpu/"
INDEX = [f"execute_FazyShift_index_{i}_s{3 if i == 4 else 1}" for i in range(5)]


def constraints(stage):
    s = (HERE / "iram_yrx_25.sdc").read_text().replace("place 0", "place 2")
    s = s.replace("input_clk -period 40.000", "input_clk -period 37.037")
    if stage == "base":
        return s
    s = s.split("set_false_path -setup")[0]
    if stage == "acb":
        counter = ["_zz_execute_TARGET_PENDING_s1"] + [
            f"_zz_execute_FazyShift_count_{i}_s0" for i in range(4)]
        # Only the renamed EX registers. Their first useful sample is
        # after EX, not the decode edge. Preserve the paired hold rule.
        group = CPU + "execute_*/*"
        s = s.replace(group, group + " " + " ".join(CPU + x + "/*" for x in counter))
    else:
        counter = [f"execute_FazyShift_count_{i}_s0" for i in range(5)]
    src = " ".join(CPU + x + "/Q" for x in ["FazyPipeline_phase_s1"] + counter)
    via = " ".join(CPU + x + "/F" for x in INDEX)
    return s + (f"set_false_path -setup -from [get_pins {{{src}}}] "
                f"-through [get_pins {{{via}}}] -to [get_pins {{{PC}}}]\n")


def prepare(stage, folder):
    (folder / SDC).write_text(constraints(stage))
    tcl = (folder / TCL).read_text()
    (folder / TCL).write_text(tcl.replace(
        "run all", "set_option -gen_text_timing_rpt 1\nset_option -gen_sdf 1\nrun all"))


def check_index(stage, vo):
    # EX_valid = 0 whenever the PC is sampled. Check all five mapped
    # LUTs, including the one that now also receives the redirect bit.
    # The EX_valid arc, direct redirect path, MEM and hold checks stay live.
    net = vo.replace("\\" + CPU, "").replace("\\murax/", "").replace(" ", "")
    for i, name in enumerate(INDEX):
        count = f"execute_FazyShift_count[{i}]"
        if stage == "acb":
            count = f"_zz_execute_FazyShift_count[{i-1}]" if i else "_zz_execute_TARGET_PENDING"
        block = re.search(rf"LUT4{name}\(([^;]*)\);\s*defparam{name}\.INIT=16'h(\w+)", net)
        if not block:
            raise RuntimeError(f"Missing index LUT {name}")
        ports = dict(re.findall(r"\.(\w+)\(([^)]+)\)", block[1]))
        if (ports["I0"], ports["I1"], ports["I2"], ports["F"]) != (
                count, "execute_arbitration_isValid", "FazyPipeline_phase",
                f"execute_FazyShift_index[{i}]"):
            raise RuntimeError(f"Changed index inputs on {name}")
        for row in range(16):
            bit, ex, phase, invert = [(row >> j) & 1 for j in range(4)]
            expected = (bit if ex and phase else 1) ^ invert
            if (int(block[2], 16) >> row) & 1 != expected:
                raise RuntimeError(f"Invalid serial gating on {name}, LUT row {row}")


def check(stage, folder):
    pnr = folder / PNR
    vo = (pnr / "MuraxV4.vo").read_text().split("module ", 1)[1]
    fingerprint = hashlib.sha256(vo.encode()).hexdigest()
    if fingerprint != MAPPINGS[stage]:
        raise RuntimeError(f"Unaudited netlist {fingerprint}. Recheck FF and index pins.")
    if stage != "base":
        check_index(stage, vo)
    tr = (pnr / "MuraxV4.tr").read_text()
    active = {s.strip() for s in re.findall(r"TC_\w+\s+Actived\s+(set_\w+ .*)", tr)}
    expected = {s for s in constraints(stage).splitlines() if s.startswith("set_")}
    if expected - active or not re.search(r"sys_clk\s+25\.000\(MHz\)", tr):
        raise RuntimeError("Missing 25 MHz clock or inactive constraints")
    violations = [int(re.search(rf"<Numbers of {kind} Violated Endpoints>:(\d+)", tr)[1])
                  for kind in ("Setup", "Hold")]
    print(f"{stage}: setup / hold violations {violations}")
    if any(violations) and stage in ("base", "acb"):
        raise RuntimeError("25 MHz validation failed")
    if any(violations):
        print("WARNING: intermediate experiment only. Timing failed, do not deploy.")
    audit = folder / "cls.csv"
    if not audit.exists():
        subprocess.run([sys.executable, "-B", HERE / "cls_audit.py", pnr, audit], check=True)
    with audit.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.reader(f))[1:]
    cpu = sum(item.split()[1].startswith("DFF") for row in rows
              for item in row[4].split(" | ") if item)
    rpt = (pnr / "MuraxV4.rpt.txt").read_text()
    board = int(re.search(r"Logic Register as FF\s*\|\s*(\d+)", rpt)[1])
    target = {"base": 52, "a": 51, "ac": 51, "acb": 50}[stage]
    if (cpu, board) != (target, target + 128):
        raise RuntimeError(f"Unexpected CPU / board FF {cpu} / {board}")
    print(f"CPU / board FF {cpu} / {board}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=MAPPINGS)
    parser.add_argument("folder", type=Path)
    parser.add_argument("action", choices=["prepare", "check"])
    args = parser.parse_args()
    (prepare if args.action == "prepare" else check)(args.stage, args.folder)
