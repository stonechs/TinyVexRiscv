"""Rerun Gowin with only the 16 proven-unselected multiplier inputs excluded.

Use an existing routed AsicNano build and a NEW output directory. Never put
numbered wideMux constraints in the common SDC, since mapping can renumber them.
"""
import argparse
import os
from pathlib import Path
import re
import shutil
import subprocess

PNR = Path("impl/pnr")
SDC = Path("rtl/murax_tangnano4k_jtag.sdc")
CPU = "murax/system_cpu/"


def leaf_pins(vo):
    """Validate the VCC driver, RF buses and I0/I1 mapping before using names."""
    if not re.search(r"^VCC \S+\s*\(\s*\.V\(VCC\)\s*\);", vo, re.M):
        raise ValueError("Missing Gowin VCC primitive")
    cells = re.findall(r"^(SDPB|MUX2_LUT5) \\(murax/system_cpu/\w+)\s+\((.*?)^\);", vo, re.M | re.S)
    muxes = []
    wb = None
    for kind, name, body in cells:
        ports = dict(re.findall(r"\.(\w+)\(([^()]*)\)", body.replace("\\", "").replace(" ", "")))
        if kind == "SDPB" and ports["DO"] == "{" + CPU + "RegFilePlugin_regFile_spinal_port0[31:0]}":
            if "system_instructionRam_io_loaderRead[19:15]" not in ports["ADB"] or wb is not None:
                raise ValueError("Unexpected RS1 mapping")
            wb = ports["DI"].strip("{}").split(",")[::-1]
        if kind == "MUX2_LUT5" and ports["S0"] == "VCC":
            muxes.append((name, ports))
    if not wb or len(wb) != 32:
        raise ValueError("Missing 32-bit RF writeback bus")
    pins = {}
    for name, ports in muxes:
        m = re.fullmatch(CPU + r"RegFilePlugin_regFile_spinal_port0\[(\d+)\]", ports["I1"])
        if not m or int(m[1]) >= 16:
            continue
        bit = int(m[1])
        if bit in pins or ports["I0"] != wb[16 + bit]:
            raise ValueError(f"{name}: unexpected writeback or duplicate RS1[{bit}]")
        pins[bit] = name + "/I0"
    if set(pins) != set(range(16)) or len(set(pins.values())) != 16:
        raise ValueError("Expected exactly 16 distinct fixed-select multiplier leaves")
    return [pins[i] for i in range(16)]


def netlist(folder):
    return (folder / PNR / "MuraxV4.vo").read_text(encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("output", type=Path)
    ide = Path(os.environ.get("GOWIN_IDE", "C:/Gowin/Gowin_V1.9.11.03_Education_x64/IDE"))
    parser.add_argument("--gowin", type=Path, default=ide / "bin/gw_sh.exe")
    args = parser.parse_args()
    base, out = args.baseline.resolve(), args.output.resolve()
    if out.is_relative_to(base):
        raise ValueError("Choose a new output folder outside the baseline")
    original = netlist(base)
    pins = leaf_pins(original)
    commands = ["set_false_path -through [get_pins {" + pin + "}]" for pin in pins]
    sdc = (base / SDC).read_text(encoding="utf-8")
    if re.search(r"set_false_path.*-through", sdc):
        raise ValueError("Expected the original SDC without through exceptions")
    tcl = (base / "build_gowin.tcl").read_text(encoding="utf-8")
    if tcl.count("run all") != 1:
        raise ValueError("Expected original Gowin build script")
    out.mkdir(parents=True, exist_ok=False)
    shutil.copytree(base / "rtl", out / "rtl")
    for name in ("MuraxV4.8.44.gprj", "gw_jtag.v", "MuraxJtag.v"):
        shutil.copy2(base / name, out / name)
    for image in base.glob("MuraxJtag.v*.bin"):
        shutil.copy2(image, out / image.name)
    (out / SDC).write_text(sdc.rstrip() + "\n" + "\n".join(commands) + "\n", encoding="utf-8")
    options = "set_option -gen_text_timing_rpt 1\nset_option -gen_sdf 1\n"
    (out / "sta.tcl").write_text(tcl.replace("run all", options+"run all"), encoding="utf-8")
    with (out / "sta.log").open("w") as log:
        subprocess.run([args.gowin.resolve(), "sta.tcl"], cwd=out, stdout=log,
                       stderr=subprocess.STDOUT, check=True)
    routed = netlist(out)
    if leaf_pins(routed) != pins or routed.split("module ", 1)[1] != original.split("module ", 1)[1]:
        raise ValueError("Netlist changed: discard this timing result")
    report = (out / PNR / "MuraxV4.tr").read_text(errors="replace")
    active = re.findall(r"TC_FALSE_PATH\s+Actived\s+(set_false_path -through[^\r\n]*)", report)
    if sorted(line.strip() for line in active) != sorted(commands):
        raise ValueError("Gowin did not activate exactly the requested exceptions")
    detail = report.split("3.3.1 Setup Analysis Report\nReport Command:")[-1].split("3.7 Timing Exceptions Report")[0]
    if "Path Summary:" not in detail or any(pin in detail for pin in pins):
        raise ValueError("Check the timing paths for residual I0 arcs")
    print("Verified 16 inactive I0 inputs and identical logical netlist.")
    print(out / PNR / "MuraxV4.tr.html")


if __name__ == "__main__":
    main()
