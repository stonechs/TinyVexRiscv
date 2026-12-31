"""Diagnose the two hidden AD[3] setup checks in the 27 MHz PC13 experiment.

Compare an original route with a second run using only the printed reporting
group. No change to the production SDC. This is a fixture audit, not an STA
replacement. Physical auxiliary endpoint data comes from Gowin, not the SDF.
"""
import argparse
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "script/asic"))
from state6_timing import IR, RF, PNR, SDC, Net, bits, commands, require

SOURCE = RF + "_RegFilePlugin_regFile_0_0_s0/DO[4]"
VIA = "murax/system_ramBus_cmd_payload_address_2_s0/F"
GROUP = f"set_multicycle_path 1 -setup -from [get_pins {{{SOURCE}}}] -through [get_pins {{{VIA}}}]"


def mapped_checks(vo):
    net = Net(vo)
    net.inspect()
    r = net.cells[SOURCE.split("/DO")[0]]
    require(r[0] == "SDPB" and r[1]["CLKB"] == "sys_clk", "Unexpected RF")
    rs2 = list(bits(r[1]["DO"]))[-5]
    addr = net.cells[VIA[:-2]][1]["F"]
    ir = [p for n, (k, p) in net.cells.items() if k == "SP" and n.startswith(IR)]
    require(len(ir) == 4 and all(list(bits(p["AD"]))[-4] == addr for p in ir), "Changed AD3")
    const = {"VCC": 1, "GND": 0}
    require(rs2 in net.trace(const)(addr)[1], "Missing physical dependency")
    for loader in [0, 1]:
        for running in [0, 1]:
            for entry in [0, 1]:
                tr = net.trace({**const, "loader_status[4]": loader,
                                net.q[5]: running, net.q[2]: entry})
                # Address is irrelevant with CE low. When selected, treat
                # all unassigned bits as free, including the instruction.
                if (running or entry) and not loader:
                    require(all(tr(p["CE"])[0] == 0 for p in ir), "IRAM active in EX")
                else:
                    require(rs2 not in tr(addr)[1], "RS2 can alter the sampled IRAM address")
    print("PASS IRAM CE and AD[3] for all 8 loader/state[5]/state[2] combinations")


def sdf_arcs(sdf):
    # SDF 3.0, fixed Gowin writer, one max propagation delay per arc.
    s = sdf.replace("\\", "")
    require("(TIMESCALE 1 ns)" in s, "Unexpected units")
    arcs = {}
    for cell in s.split("(INSTANCE ")[1:]:
        name = cell.partition(")")[0] + "/"
        for a, b, d in re.findall(r"\(IOPATH (\S+) (\S+) \([^()]*?:([\d.]+)\)", cell):
            arcs[name+a, name+b] = float(d)
    for a, b, d in re.findall(r"\(INTERCONNECT (\S+) (\S+) \([^()]*?:([\d.]+)\)", s):
        arcs[a, b] = float(d)
    require(len(arcs) == s.count("(IOPATH ") + s.count("(INTERCONNECT "), "SDF arc mismatch")
    require(sum(a == VIA for a, _ in arcs) == 6, "Unexpected address fanout in SDF")
    return arcs


def rows(block):
    return [line.split() for line in block.split("Data Required Path:")[0].splitlines()
            if re.match(r"\s*[\d.]+\s+[\d.]+\s+t(?:NET|C2Q|INS)\s", line)]


def sdf_delay(arcs, path):
    # Start with CLK->Q, omitting launch clock insertion. The report
    # distinguishes polarities that the per-arc SDF maxima combine.
    return sum(arcs[a[-1], b[-1]] for a, b in zip(path, path[1:]))


def summary(tr):
    tns, count = re.search(r"sys_clk +setup +([-\d.]+) +(\d+)", tr).groups()
    require(count == "2" and "<Numbers of Hold Violated Endpoints>:0" in tr, "Wrong fixture")
    return float(tns)


def audit(ref, probe):
    for ext in ("bin", "vo", "sdf"):
        a, b = [(p / PNR / ("MuraxV4."+ext)).read_bytes() for p in (ref, probe)]
        if ext != "bin":
            a, b = [re.sub(rb"(?m)^//Created Time:.*$", b"", v) for v in (a, b)]
        require(a == b, f"Route changed: {ext}")
    mapped_checks((ref / PNR / "MuraxV4.vo").read_text())
    arcs = sdf_arcs((ref / PNR / "MuraxV4.sdf").read_text())
    orig, diag = [(p / PNR / "MuraxV4.tr").read_text() for p in (ref, probe)]
    require(commands((ref / SDC).read_text()) + [GROUP] == commands((probe / SDC).read_text()),
            "Unexpected SDC difference")
    require("Actived   "+GROUP in diag and summary(orig) == summary(diag), "Changed timing")
    # Calibrate against the 25 ordinary setup paths on this design.
    errors = []
    for block in orig.split("Path Summary:")[1:26]:
        p = rows(block)
        data = float(p[-1][0]) - float(p[0][0])
        errors.append(abs(data-sdf_delay(arcs, p)))
    print(f"{len(errors)} ordinary setup paths, max SDF discrepancy {max(errors):.3f} ns")
    require(len(errors) == 25 and max(errors) < 0.05, "Unexpected SDF discrepancy")
    section = diag.split("]: "+GROUP+"\n", 1)[1].split("Timing Path Constraint[", 1)[0]
    slacks = []
    for block in section.split("Path Summary:")[1:5]:
        p = rows(block)
        require(p[1][-1] == SOURCE and p[-2][-1] == VIA and p[-2][4] == "10", "Changed route")
        require("Setup Relationship: 18.518" in block and "sys_clk:[R]" in block and
                "sys_clk:[F]" in block and "-0.400   tSu" in block, "Changed timing check")
        pin = p[-1][-1]
        require(pin.startswith(IR) and pin.endswith("/AD[3]"), "Changed endpoint")
        prefix = sdf_delay(arcs, p[:-1]) + float(p[0][0])
        # SDF has the SP arc, not the auxiliary physical sink with the
        # same logical name. Never add the SP delay to the auxiliary one.
        delay = float(p[-1][1])
        required = float(re.search(r"Data Required Time:\s*([\d.]+)", block)[1])
        slack = float(re.search(r"Slack\s*:\s*([-\d.]+)", block)[1])
        require(abs(required-prefix-delay-slack) < 0.05, "Prefix does not reproduce slack")
        print(pin, p[-1][-2], "via", "useA" if any("useA_s0/F" in y[-1] for y in p) else "left",
              f"SDF SP net {arcs[VIA,pin]:.3f}, physical net {delay:.3f}, "
              f"hybrid slack {required-prefix-delay:+.3f}, STA {slack:+.3f} ns")
        if slack < 0:
            slacks.append((pin, slack))
    require({p for p, _ in slacks} == {IR+"1/AD[3]", IR+"0/AD[3]"} and
            abs(sum(s for _, s in slacks)-summary(orig)) < 0.002, "TNS mismatch")
    print("PASS both original negative endpoints accounted for (27 MHz still fails)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path)
    parser.add_argument("probe", type=Path)
    args = parser.parse_args()
    audit(args.reference, args.probe)
