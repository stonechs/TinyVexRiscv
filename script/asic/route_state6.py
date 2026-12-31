"""Re-route a frozen compact build or a state6 IRQ experiment with audited timing."""
import argparse
import csv
from pathlib import Path
import re
import shutil
import subprocess
import sys

from reuse25 import CST, HERE, PNR, SDC, TCL
from state6_timing import PC_RULES, Net, check, generate, require


def placement(folder):
    audit = folder / "cls.csv"
    if not audit.exists():
        subprocess.run([sys.executable, "-B", HERE / "cls_audit.py", folder / PNR, audit], check=True)
    with audit.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.reader(stream))[1:]
    report = (folder / PNR / "MuraxV4.rpt.txt").read_text()
    cpu = sum(bool(row[4]) for row in rows)
    board = int(re.search(r"CLS\s*\|\s*(\d+)", report)[1])
    require((cpu, board) == (186, 328), "Not the frozen 186/328 layout")
    # Column 7 only records cells seen in the timing report, which can change.
    return sorted(row[:6] for row in rows)


def verify(base, out, mhz, pc_rules="both"):
    for f in [CST, "MuraxJtag.v", "gw_jtag.v", *[x.relative_to(base) for x in
              [*base.glob("MuraxJtag.v*.bin"), *base.glob("rtl/*.v")]]]:
        require((base / f).read_bytes() == (out / f).read_bytes(), f"Changed input: {f}")
    require(placement(base) == placement(out), "Placement changed")
    print("Unchanged RTL, CST and mapped positions. CPU / board 186 / 328 CLS.")
    check(out, mhz, pc_rules)


def build(base, out, mhz, gowin, route, pc_rules="both", route_maxfan=None, irq=False):
    if out.exists() or out.is_relative_to(base):
        raise FileExistsError("Choose a new directory outside the reference build")
    sdc = generate(base, mhz, pc_rules)
    if irq:
        require(Net((base / PNR / "MuraxV4.vo").read_text()).irq, "Expected IRQ reference")
    elif pc_rules != "rvc":
        placement(base)
    out.mkdir(parents=True)
    for folder in ("rtl", "firmware", "firmware_o3"):
        if (base / folder).is_dir():
            shutil.copytree(base / folder, out / folder)
    for f in ["MuraxV4.8.44.gprj", "gw_jtag.v", "MuraxJtag.v", *base.glob("MuraxJtag.v*.bin")]:
        shutil.copy2(base / f, out)
    tcl = (base / TCL).read_text()
    if irq:
        tcl = tcl.replace("run all", "set_option -gen_text_timing_rpt 1\nrun all")
    require(tcl.count("set_option -route_option 1") == 1, "Expected V6.0.38 route 1 input")
    options = f"route_option {route}"
    if route_maxfan is not None:
        options += f"\nset_option -route_maxfan {route_maxfan}"
    (out / TCL).write_text(tcl.replace("route_option 1", options))
    (out / SDC).write_text(sdc)
    with (out / "gowin.log").open("w") as log:
        subprocess.run([gowin, str(TCL)], cwd=out, stdout=log, stderr=subprocess.STDOUT, check=True)
    require((out / PNR / "MuraxV4.fs").is_file() and "Bitstream generation completed" in
            (out / "gowin.log").read_text(errors="replace"), "Incomplete bitstream")
    if irq:
        require(Net((out / PNR / "MuraxV4.vo").read_text()).irq, "IRQ disappeared during mapping")
        check(out, mhz, pc_rules)
    elif pc_rules == "rvc":
        check(out, mhz, pc_rules)
    else:
        verify(base, out, mhz, pc_rules)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--mhz", type=float, default=25)
    parser.add_argument("--irq", action="store_true", help="Use the IRQ reference without the IRQ-off placement lock")
    parser.add_argument("--route", type=int, choices=[1,2], default=1)
    parser.add_argument("--pc-rules", choices=PC_RULES, default="both")
    parser.add_argument("--route-maxfan", type=int, choices=range(5, 16))
    parser.add_argument("--gowin", type=Path,
                        default=Path("C:/Gowin/Gowin_V1.9.11.03_Education_x64/IDE/bin/gw_sh.exe"))
    args = parser.parse_args()
    build(args.base.resolve(), args.output.resolve(), args.mhz, args.gowin.resolve(strict=True),
          args.route, args.pc_rules, args.route_maxfan, args.irq)
