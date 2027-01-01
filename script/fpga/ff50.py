"""Prepare and verify the AsicNano FF experiment profiles (PC13, IRQ off)."""
import argparse
import csv
import hashlib
import re
import subprocess
import sys
from pathlib import Path

from reuse25 import CST, HERE, PC, PNR, SDC, TCL

# V6.0.36 direct GPIO/timer bus. Hash the whole mapped design, including
# the delayed RAM/MMIO tag. The old APB netlists have different endpoints.
MAPPINGS = {
    "state6": "d230aa49639ae8a8cd5dd6f1890cddfb1cedf01ababcd40728a55caf393fb539",
    "base": "94340989f42dda3374020068cf1bfe055747fa061659cffb69123c604b111ac3",
    "a": "3d244108d534ac0e7f9576ef5d050ae24eb03b5efcfd56121d18a2b3a319045b",
    "ac": "a3474a9b3bc6eddf279ea8cb22e6082313e11e8c53e364ddad72bc8e36c5de6f",
    "acb": "4f7c25d29d5cd914be33398095eb1e827b56dcbaf58c618ae72be3e4c5115807",
}
CPU = "murax/system_cpu/"
# Keep the two adjacent RS selector levels and the fill LUT close.
# EX_valid -> RS selector -> adder -> IRAM remains timed at half a cycle.
PLACEMENT = {
    "execute_FazySrc_rs_s0": "R11C12[1][A]",
    "execute_FazySrc_upperFill_s0": "R11C12[1][B]",
    "execute_FazySrc_rs_s1": "R11C11[0][B]",
}
STATE6_PLACEMENT = {
    CPU + "execute_FazySrc_rs_s0": "R12C13[1][A]",
    CPU + "execute_FazySrc_upperFill_s0": "R12C13[1][B]",
    CPU + "execute_FazySrc_rs_s3": "R12C14[0][B]",
    "murax/system_fetchRamEnable_s2": "R12C14[0][A]",
}


def placement(stage):
    if stage == "state6":
        return STATE6_PLACEMENT
    if stage == "acb":
        return {CPU + k: v for k, v in PLACEMENT.items()}
    return {}


INDEX = [f"execute_FazyShift_index_{i}_s{3 if i == 4 else 1}" for i in range(5)]


def constraints(stage):
    s = (HERE / "iram_yrx_25.sdc").read_text().replace("place 0", "place 2")
    s = s.replace("input_clk -period 40.000", "input_clk -period 37.037")
    if stage == "base":
        return s
    s = s.split("set_false_path -setup")[0]
    if stage == "state6":
        # State drives real PC-slot / redirect enables too. Exclude only
        # the multiplier term upstream of the audited PC-slot mask.
        src = " ".join(CPU + f"execute_FazyShift_state_{i}_s1/Q" for i in range(6))
        via = CPU + "execute_FazySrc_rs_s1/F"
        return s + (f"set_false_path -setup -from [get_pins {{{src}}}] "
                    f"-through [get_pins {{{via}}}] -to [get_pins {{{PC}}}]\n")
    if stage == "acb":
        s = s.replace("route 1", "route 2")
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
    if stage == "acb":
        tcl = tcl.replace("route_option 1", "route_option 2")
    if placement(stage):
        with (folder / CST).open("a") as cst:
            for name, loc in placement(stage).items():
                cst.write(f'\nINS_LOC "{name}" {loc};\n')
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
        # Gowin swaps the commutative EX and phase inputs on AC bit 4.
        controls = {ports["I1"], ports["I2"]}
        if (ports["I0"] != count or ports["F"] != f"execute_FazyShift_index[{i}]" or
                controls != {"execute_arbitration_isValid", "FazyPipeline_phase"}):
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
    if stage == "state6":
        # The fingerprint above pins both connectivity and truth tables.
        # PC slot = NOR(state[5],state[2]) (system_fetchRamEnable_s2).
        # With slot high, rs_s3 (000D, I3=slot) is zero, forcing rs_s0
        # (1000, I3=rs_s3) low for either value of its I0. The only
        # consumer of rs_s1/F is that I0. Do not cut the slot gate itself.
        net = vo.replace(" ", "")
        term = r"\\murax/system_cpu/execute_FazySrc_rs_4"
        uses = re.findall(rf"\.(\w+)\({term}\)", net)
        if sorted(uses) != ["F", "I0"]:
            raise RuntimeError("Unexpected multiplier term fanout")
        for bit in range(6):
            if f"DFFCE\\{CPU}execute_FazyShift_state_{bit}_s1(" not in net:
                raise RuntimeError(f"Missing state FF {bit}")
    elif stage != "base":
        check_index(stage, vo)
    tr = (pnr / "MuraxV4.tr").read_text()
    active = {s.strip() for s in re.findall(r"TC_\w+\s+Actived\s+(set_\w+ .*)", tr)}
    expected = {s for s in constraints(stage).splitlines() if s.startswith("set_")}
    if expected - active or not re.search(r"sys_clk\s+25\.000\(MHz\)", tr):
        raise RuntimeError("Missing 25 MHz clock or inactive constraints")
    violations = [int(re.search(rf"<Numbers of {kind} Violated Endpoints>:(\d+)", tr)[1])
                  for kind in ("Setup", "Hold")]
    print(f"{stage}: setup / hold violations {violations}")
    if any(violations) and stage in ("base", "acb", "state6"):
        raise RuntimeError("25 MHz validation failed")
    if any(violations):
        print("WARNING: intermediate experiment only. Timing failed, do not deploy.")
    audit = folder / "cls.csv"
    if not audit.exists():
        subprocess.run([sys.executable, "-B", HERE / "cls_audit.py", pnr, audit], check=True)
    with audit.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.reader(f))[1:]
    if placement(stage):
        placed = {item.split()[2]: f"{row[0]}[{item.split()[0]}]"
                  for row in rows for cells in row[4:6] for item in cells.split(" | ") if item}
        for name, loc in placement(stage).items():
            if placed.get(name) != loc:
                raise RuntimeError(f"Placement changed for {name}")
    cpu = sum(item.split()[1].startswith("DFF") for row in rows
              for item in row[4].split(" | ") if item)
    rpt = (pnr / "MuraxV4.rpt.txt").read_text()
    board = int(re.search(r"Logic Register as FF\s*\|\s*(\d+)", rpt)[1])
    target = {"base": 52, "a": 51, "ac": 51, "acb": 50, "state6": 49}[stage]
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
