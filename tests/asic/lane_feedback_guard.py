"""Classify the five PC13 upper-feedback muxes in a Gowin PNR build.

Run feedback_guard.py as well for the serial / fetch exclusion invariant.
This is a settled-value check of the mapped gates, not a timing exception.
"""
from itertools import product
from pathlib import Path
import re
import sys

if not __debug__:
    raise SystemExit("Assertions must be enabled")

pnr = Path(sys.argv[1]) / "impl/pnr"
vo = (pnr / "MuraxV4.vo").read_text().replace("\\murax/system_cpu/", "")
report = (pnr / "MuraxV4.tr").read_text()


def ports(kind, name):
    block = re.search(rf"^{kind} {name}\s+\((.*?)\);", vo, re.M | re.S)
    assert block, name
    return dict(re.findall(r"\.(\w+)\(([^)]+)\)", block[1].replace(" ", "")))


def lut(name, output, *inputs):
    pins = ports(f"LUT{len(inputs)}", name)
    assert pins["F"] == output
    assert [pins[f"I{i}"] for i in range(len(inputs))] == list(inputs), name
    init = int(re.search(rf"defparam {name} \.INIT=\d+'h(\w+);", vo)[1], 16)
    return lambda *bits: (init >> sum(b << i for i, b in enumerate(bits))) & 1


select = lut("wideMux_33_S0_s0", "wideMux_33_S0",
             "execute_FazySrc_left_4", "execute_FazyShift_running")
load = "memory_FazyDBus_bottom_0_4"
pick = lut("memory_FazyDBus_pick_s0", "memory_FazyDBus_pick",
           "memory_FazyDBus_pick_4", "system_instructionRam_io_loaderRead[13]", load)
upper = lut("memory_FazyDBus_selectUpper_s0", "memory_FazyDBus_selectUpper",
            load, "system_instructionRam_io_loaderRead[12]", "memory_FazyDBus_pick")
ext = lut("memory_FazyDBus_ext_s1", "memory_FazyDBus_ext",
          "system_instructionRam_io_loaderRead[13]", "system_instructionRam_io_loaderRead[12]",
          load, "memory_FazyDBus_fill_4")

# Any sign and second-byte values cover all lane choices. With a serial
# instruction held, LOAD and SLT are both deasserted. Preserve accumulator
# sensitivity, and check that an actual halfword load still reaches RF.
checked = set()
for i, idx in enumerate((48, 51, 54, 57, 60)):
    name = "gowinLut" + (f"_{i}" if i else "")
    mux = ports("MUX2_LUT5", f"wideMux_{idx}")
    assert mux["S0"] == "wideMux_33_S0"
    wb = lut(name, mux["I1"], f"FazyPipeline_upper[{i+6}]",
             f"memory_FazyDBus_second[{i}]", "memory_FazyDBus_selectUpper",
             "memory_FazyDBus_ext")
    for direction, sign, b13, b12, data, acc in product(range(2), repeat=6):
        assert not select(direction, 0)  # PC issue
        assert select(direction, 1) == direction
        sel = upper(0, b12, pick(sign, b13, 0))
        assert wb(acc, data, sel, ext(b13, b12, 0, 0)) == acc
        sel = upper(1, 1, pick(sign, 0, 1))
        assert wb(acc, data, sel, ext(0, 1, 1, 0)) == data
    checked.add(f"wideMux_{idx}/I1")

paths = report.split("3.3.1 Setup Analysis Report")[-1].split("3.3.2 Hold Analysis Report")[0]
paths = paths.split("Path Summary:")[1:]
assert paths
lane = [p for p in paths if re.search(r"From\s+: murax/system_cpu/FazyPipeline_lane_[01]_s0\b", p)
        and "murax/system_instructionRam/ram_ram_" in p
        and checked.intersection(re.findall(r"wideMux_\d+/I1\b", p))]
print(f"PASS 5 feedback muxes, {len(lane)}/{len(paths)} listed setup paths via lane and upper feedback")
