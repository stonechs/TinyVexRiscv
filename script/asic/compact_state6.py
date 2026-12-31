"""Repack the audited PC13 state6 guide, optionally regenerating phase constraints."""
import argparse
import csv
import hashlib
from pathlib import Path
import re
import shutil
import subprocess

import ff50
import state6_timing
from route_state6 import placement
from reuse25 import CST, PNR, SDC, TCL

# GW1NSR-4C, Gowin Education 1.9.11.03. Dedicated MUXes follow their LUTs.
# This digest covers every other movable cell and its reference location.
GUIDE = "8388c6cd53ee1047fbc088e4943d0bcb82020f14d8fb77be2de4cebcbd88d84b"
TARGET = {"A": (199, 338), "B": (192, 331), "C": (186, 328)}

# A: fold nine falling-edge PC FFs into five occupied LUT pairs.
A = {
    "FazyFetch_base_11_s0": "R12C17[2][A]",
    "FazyFetch_base_12_s0": "R12C17[2][B]",
    "FazyFetch_base_9_s0": "R12C16[2][A]",
    "FazyFetch_base_6_s0": "R12C16[2][B]",
    "FazyFetch_base_7_s0": "R8C12[0][A]",
    "FazyFetch_base_4_s0": "R12C12[1][A]",
    "FazyFetch_base_3_s0": "R12C12[1][B]",
    "FazyFetch_base_2_s0": "R12C14[0][A]",
    "FazyFetch_base_5_s0": "R12C14[0][B]",
}

# B: pair isolated LUTs, leaving the PC slot and carry chain in place.
B = {
    "n7383_s4": "R7C13[0][B]",
    "n7383_s12": "R7C17[1][B]",
    "memory_FazyDBus_second_4_s1": "R7C17[0][A]",
    "n7380_s4": "R9C8[1][B]",
    "execute_FazyShift_index_4_s0": "R12C8[1][A]",
    "n7383_s15": "R12C16[1][A]",
    "FazyPipeline_result_0_s1": "R12C16[0][B]",
}

# C: group the load and bus LUTs. Move each loader FF with its driving LUT.
C = {
    "memory_FazyDBus_second_5_s1": "R8C20[0][A]",
    "memory_FazyDBus_fill_s1": "R8C14[0][A]",
    "memory_FazyDBus_second_1_s1": "R9C21[3][A]",
    "n7383_s16": "R9C13[0][A]",
    "n7383_s3": "R8C13[3][A]",
    "n7383_s18": "R8C15[1][A]",
    "murax/system_takeByte_s4": "R7C12[0][B]",
    "murax/system_takeByte_s3": "R7C15[1][A]",
    "murax/system_ramBus_cmd_payload_address_6_s0": "R8C22[3][B]",
    "murax/system_ramBus_cmd_payload_mask_2_s2": "R12C21[0][A]",
    "loader/scan_shift_user1_12_s1": "R7C21[0][B]",
    "loader/n192_s0": "R7C21[0][B]",
    "loader/scan_shift_user1_8_s1": "R8C14[1][A]",
    "loader/n196_s0": "R8C14[1][A]",
    "loader/scan_shift_user1_13_s1": "R9C17[1][B]",
    "loader/n191_s0": "R9C17[1][B]",
}


def check_guide(folder):
    if (folder / SDC).read_text() != ff50.constraints("state6"):
        raise RuntimeError("Unexpected state6 timing constraints")
    ff50.check("state6", folder)


def audit(folder, timing_mhz=None):
    if timing_mhz is not None:
        state6_timing.check(folder, timing_mhz)
        placement(folder)  # Generate the physical audit independently of STA.
    else:
        check_guide(folder)

    with (folder / "cls.csv").open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.reader(stream))[1:]
    pins = {}
    for row in rows:
        for group in row[4:6]:
            for item in filter(None, group.split(" | ")):
                pin, kind, name = item.split()
                if not kind.startswith("MUX"):
                    pins[name] = f"{row[0]}[{pin}]"
    cpu = sum(bool(row[4]) for row in rows)
    shared = sum(bool(row[4] and row[5]) for row in rows)
    report = (folder / PNR / "MuraxV4.rpt.txt").read_text()
    board = int(re.search(r"CLS\s*\|\s*(\d+)", report)[1])
    print(f"CPU / board CLS {cpu} / {board}, exclusive {cpu-shared}, shared {shared}")
    return pins, (cpu, board)


def build(guide, out, gowin, stage, timing_mhz=None):
    if timing_mhz is not None and stage != "C":
        raise ValueError("Regenerated timing requires the complete compact layout")
    if out.exists() or out.is_relative_to(guide):
        raise FileExistsError("Use a fresh output directory outside the guide")
    pins, totals = audit(guide)
    digest = "\n".join(sorted(f"{n} {p}" for n, p in pins.items()))
    if hashlib.sha256(digest.encode()).hexdigest() != GUIDE or totals != (204, 343):
        raise RuntimeError("Reference placement changed. Re-audit before packing.")
    for step in {"A": (A,), "B": (A, B), "C": (A, B, C)}[stage]:
        for name, site in step.items():
            key = name if "/" in name else ff50.CPU + name
            if key not in pins:
                raise RuntimeError(f"Missing cell {key}")
            pins[key] = site
    out.mkdir()
    for folder in ("rtl", "firmware"):
        shutil.copytree(guide / folder, out / folder)
    for name in ("MuraxV4.8.44.gprj", "gw_jtag.v", "MuraxJtag.v", TCL):
        shutil.copy2(guide / name, out / name)
    for image in guide.glob("MuraxJtag.v*.bin"):
        shutil.copy2(image, out / image.name)
    # Replace just the four state6 LUT constraints. Preserve IO and RAM sites.
    cst = (guide / CST).read_text()
    for name, site in ff50.placement("state6").items():
        line = f'INS_LOC "{name}" {site};'
        if cst.count(line) != 1 or pins[name] != site:
            raise RuntimeError(f"Reference constraint mismatch for {name}")
        cst = cst.replace(line, "")
    lines = sorted(f'INS_LOC "{n}" {p};' for n, p in pins.items())
    (out / CST).write_text(cst.rstrip() + "\n" + "\n".join(lines) + "\n")
    if timing_mhz is not None:
        (out / SDC).write_text(state6_timing.generate(guide, timing_mhz))
    with (out / "gowin.log").open("w") as log:
        subprocess.run([gowin, str(TCL)], cwd=out, stdout=log,
                       stderr=subprocess.STDOUT, check=True)
    if not (out / PNR / "MuraxV4.fs").is_file() or "Bitstream generation completed" not in (
            out / "gowin.log").read_text(errors="replace"):
        raise RuntimeError("Incomplete bitstream")
    placed, totals = audit(out, timing_mhz)
    if placed != pins or totals != TARGET[stage]:
        raise RuntimeError(f"Stage {stage} placement or utilization mismatch")
    print(f"PASS stage {stage}, {len(placed)} fixed cells at {timing_mhz or 25} MHz")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("guide", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--stage", choices=TARGET, default="C")
    parser.add_argument("--timing-mhz", type=float, help="Regenerate stage C timing from the guide")
    parser.add_argument("--gowin", type=Path,
                        default=Path("C:/Gowin/Gowin_V1.9.11.03_Education_x64/IDE/bin/gw_sh.exe"))
    args = parser.parse_args()
    build(args.guide.resolve(), args.output.resolve(), args.gowin.resolve(strict=True), args.stage, args.timing_mhz)
