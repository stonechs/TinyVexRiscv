"""Map a generated ASIC branch board build to Nangate45, with and without RF."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

LOCAL = Path(os.environ.get("LOCALAPPDATA", Path.home() / ".cache"))
LIB = LOCAL / "Vex/nangate45/NangateOpenCellLibrary_typical.lib"
SHA256 = "8d540a4d4cf6d09d27c87ad067857a9c0c2eeb023ab7a56e058cd3113db4e9b1"
CPU = "VexRiscv"
TOP = "murax_tangnano4k_jtag"
MACROS = {"SP": 6, "GW_JTAG": 1, "PLLVR": 1}
INPUTS = ["MuraxJtag.v", "MuraxJtag.v_toplevel_system_cpu_RegFilePlugin_regFile.bin",
          "gw_jtag.v", "rtl/jtag_user1_word_loader_ram.v",
          "rtl/jtag_user1_word_loader_sync_ip.v", "rtl/top.v"]


def stage(build, lib, work):
    data = lib.read_bytes()
    if hashlib.sha256(data).hexdigest() != SHA256:
        raise ValueError(f"Unexpected Nangate45 SHA-256 for {lib}, expected {SHA256}")
    (work / "cells.lib").write_bytes(data)
    hashes = {}
    for name in INPUTS:
        src = (build / name).read_bytes()
        hashes[name] = hashlib.sha256(src).hexdigest()
        (work / Path(name).name).write_bytes(src)

    # proc_dff needs the asynchronous reset separate from the clocked lock check.
    top = work / "top.v"
    text = top.read_text(encoding="utf-8")
    text = text.replace("if (!reset_n || !pll_lock) reset_sync <= 2'b00;",
                        "if (!reset_n) reset_sync <= 2'b00;\n"
                        "        else if (!pll_lock) reset_sync <= 2'b00;")
    top.write_text(text, encoding="utf-8")
    shutil.copyfile(Path(__file__).with_suffix(".ys"), work / "map.ys")
    return hashes


def check_rf(work):
    modules = json.loads((work / "logic_netlist.json").read_bytes())["modules"]
    rf = modules[CPU]["cells"]["RegFilePlugin_regFile"]
    shape = [int(rf["parameters"][key], 2) for key in ("SIZE", "WIDTH", "RD_PORTS", "WR_PORTS")]
    if rf["type"] != "$mem_v2" or shape != [32, 32, 2, 1]:
        raise ValueError(f"Review the RF area boundary, found {rf['type']} {shape}")


def measure(stat, areas, expected):
    counts = stat["num_cells_by_type"]
    # stat includes hierarchy markers and black boxes as well as priced cells.
    extra = {k: n for k, n in counts.items() if k not in areas and k != "$scopeinfo"}
    if extra != expected:
        raise ValueError(f"Unexpected unpriced cells: {extra}, expected {expected}")
    cells = {k: n for k, n in counts.items() if k in areas}
    total = sum(areas[k] * n for k, n in cells.items())
    if abs(total - stat["area"]) > 1e-5 or total <= 0:
        raise ValueError(f"Liberty sum {total} disagrees with Yosys area {stat['area']}")
    seq = stat["sequential_area"]
    return {"cells": sum(cells.values()), "area_um2": round(total, 3),
            "sequential_um2": round(seq, 3), "combinational_um2": round(total - seq, 3),
            "nand2_ge": round(total / areas["NAND2_X1"], 2)}


def report(work, hashes):
    check_rf(work)
    # Independently verify stat -liberty using the pinned library's cell areas.
    areas = {}
    for line in (work / "cells.lib").read_text(encoding="utf-8").splitlines():
        if match := re.match(r"\s*cell\s*\((\w+)\)", line):
            name = match[1]
        elif match := re.match(r"\s*area\s*:\s*([\d.]+)\s*;", line):
            areas[name] = float(match[1])
    result = {"liberty_sha256": SHA256, "inputs_sha256": hashes,
              "excluded_board_macros": MACROS, "nand2_um2": areas["NAND2_X1"]}
    for mode in ("logic", "with_rf"):
        stat = json.loads((work / f"{mode}.json").read_bytes())
        result["yosys"] = stat["creator"]
        modules = stat["modules"]
        if set(modules) != {"\\" + CPU, "\\" + TOP}:
            raise ValueError(f"Unexpected hierarchy: {list(modules)}")
        rf = {"$mem_v2": 1} if mode == "logic" else {}
        result[mode] = {
            "cpu": measure(modules["\\" + CPU], areas, rf),
            "soc": measure(stat["design"], areas, {**rf, **MACROS, CPU: 1}),
        }
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("build", type=Path)
    parser.add_argument("--lib", type=Path, default=os.environ.get("NANGATE45_LIB", LIB))
    args = parser.parse_args()
    if not args.lib.is_file():
        parser.error(f"Missing {args.lib}. See docs/environment.md for Nangate45 setup.")
    out = args.build.resolve() / "nangate45"
    out.mkdir(exist_ok=True)
    env = os.environ.copy()
    suite = Path(env.get("OSS_CAD_SUITE", LOCAL / "oss-cad-suite"))
    if suite.is_dir():
        env["PATH"] = os.pathsep.join([str(suite / "bin"), str(suite / "lib"), env["PATH"]])
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        work = Path(tmp)
        hashes = stage(args.build, args.lib, work)
        log = out / "yosys.log"
        with log.open("wb") as stream:
            yosys = shutil.which("yosys", path=env["PATH"]) or "yosys"
            run = subprocess.run([yosys, "-Q", "-s", "map.ys"], cwd=work, env=env,
                                 stdout=stream, stderr=subprocess.STDOUT)
        if run.returncode:
            raise SystemExit(f"Yosys failed ({run.returncode}), see {log}")
        result = report(work, hashes)
        (work / "area.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        for name in ("logic.json", "with_rf.json", "area.json"):
            (work / name).replace(out / name)
    print(result["yosys"])
    for mode in ("logic", "with_rf"):
        for scope, row in result[mode].items():
            print(f"{mode:8} {scope:3} {row['cells']:5} cells {row['area_um2']:10.3f} um^2 "
                  f"({row['combinational_um2']:.3f} comb + {row['sequential_um2']:.3f} seq)"
                  f" {row['nand2_ge']:.2f} NAND2 GE")
    print("Excluded: 6 SP, GW_JTAG, PLLVR. Logic also excludes the 32x32 RF.")
    print(out / "area.json")


if __name__ == "__main__":
    main()
