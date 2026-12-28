"""Prove Atto's two DSP result windows and low 32 feedback bits for arbitrary inputs."""
import argparse
from pathlib import Path
import re
import subprocess
import tempfile

from atto_ex_redirect import ADDSUB, CELLS, expose_dsp


# Independent, word-wide V7.0.10 reference. No assumptions about whether
# window flags, sign extension and the previous SLT tag can coincide.
REFERENCE = """
  wire tag = prev[53];
  wire select_high = right || (fill && sign);
  wire [7:0] byte0 = (left || tag) ? 8'b0 : right ? prev[23:16] : prev[7:0];
  wire [7:0] byte1 = (fill || tag || left) ? {8{select_high}} :
                     select_high ? prev[31:24] : prev[15:8];
  wire [15:0] high = left ? prev[15:0] : (fill || tag) ? {16{select_high}} :
                     select_high ? prev[47:32] : prev[31:16];
  wire [31:0] window = {high, byte1, byte0};
  wire [31:0] expected = {window[31:1], tag ? prev[32] : byte0[0]};
  wire [31:0] add = useLogic ? window : {logicData[31:16], lhs[15:0]};
  assign bad = writeData != expected || pin_c[31:0] != add ||
               addressLane != prev[1:0] || less != prev[32];
"""

SCRIPT = """
read_verilog -sv -DSYNTHESIS cells.v window.v
hierarchy -check -top ExMulShift
proc
flatten
opt -full
check -assert
sat -verify -prove bad 0 -show-inputs -show writeData -show expected -show pin_c
"""


def routed_bits(build):
    """Trace the mapped sign/window selector to the two RF data inputs."""
    text = (build / "impl/pnr/MuraxV4.vo").read_text()
    # Without explicit muxes the output net can move to the parent scope.
    pick = None
    fanout = {}
    words = []
    for kind, name, body in re.findall(
            r"^(LUT\d|MUX2_LUT\d|SDPB)\s+(\S+)\s+\((.*?)\);", text, re.M | re.S):
        pins = dict(re.findall(r"\.(\w+)\(([^)]+)\)", body))
        if kind == "SDPB":
            if "RegFilePlugin_regFile" in name:
                data = pins["DI"].strip("{}")
                # Gowin can concatenate scalar mux outputs and a bus slice.
                # DI is MSB first, while the reachability check numbers from bit 0.
                word = []
                for net in reversed(data.split(",")):
                    bus = re.fullmatch(r"(\S+) \[(\d+):(\d+)\]", net.strip())
                    if bus:
                        high, low = int(bus[2]), int(bus[3])
                        step = 1 if high >= low else -1
                        word.extend(f"{bus[1]} [{i}]" for i in range(low, high + step, step))
                    else:
                        word.append(net.strip())
                words.append(word)
            continue
        output = pins.pop("F" if kind.startswith("LUT") else "O").strip()
        if name == r"\murax/system_cpu/execute_FazyMul_unit/pick_s0":
            pick = output
        for net in pins.values():
            fanout.setdefault(net.strip(), set()).add(output)
    if len(words) != 2 or any(len(word) != 32 for word in words) or pick not in fanout:
        raise ValueError("Unexpected Gowin net names or RF pin mapping")
    seen = {pick}
    todo = [pick]
    while todo:
        for net in fanout.get(todo.pop(), set()) - seen:
            seen.add(net)
            todo.append(net)
    for index, word in enumerate(words):
        bits = [i for i, net in enumerate(word) if net in seen]
        print(f"RF{index} reachable from pick via routed LUTs and muxes: {bits}")
        if bits != list(range(8, 32)):
            raise ValueError("Expected pick only on bits 31:8")


def feedback_muxes(build):
    """Check actual DSP C pins, independent of the generated mux numbering."""
    text = (build / "impl/pnr/MuraxV4.vo").read_text()
    units = re.findall(r"^MULTALU36X18\s+\S+\s+\((.*?)\);", text, re.M | re.S)
    if len(units) != 1:
        raise ValueError("Expected one registered DSP")
    # Gowin lists the least significant inputs last. Upper slices may be grouped.
    low = re.search(r"\.C\(\{([^}]+)\}\)", units[0])
    if not low:
        raise ValueError("Missing DSP addend bus")
    inputs = [pin.strip() for pin in low[1].split(",")][::-1]
    drivers = {}
    for kind, body in re.findall(r"^(MUX2_LUT[56])\s+\S+\s+\((.*?)\);", text, re.M | re.S):
        pins = dict(re.findall(r"\.(\w+)\(([^)]+)\)", body))
        drivers[pins["O"].strip()] = kind
    kinds = [drivers.get(pin) for pin in inputs[2:16]]
    print("DSP C[2] through C[15]:", kinds)
    print("Routed MUX2_LUT5/6:", *(list(drivers.values()).count("MUX2_LUT" + i) for i in "56"))
    if kinds != ["MUX2_LUT5"] * 14:
        raise ValueError("Expected fourteen direct MUX2_LUT5 drivers on DSP C[15:2]")


def verify(build, work):
    _, unit = expose_dsp(build, "")
    unit = unit.replace("module ExMulShift (", "module ExMulShift (output bad,", 1)
    (work / "window.v").write_text(unit.replace("endmodule", REFERENCE + "endmodule"))
    (work / "cells.v").write_text(CELLS + ADDSUB)
    (work / "window.ys").write_text(SCRIPT)
    subprocess.run(["yosys", "-s", "window.ys"], cwd=work, check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("build", type=Path)
    parser.add_argument("--routed", action="store_true", help="also inspect Gowin V7.0.10 RF routes")
    parser.add_argument("--feedback-mux", action="store_true", help="verify DSP C[15:2] drivers")
    args = parser.parse_args()
    if args.feedback_mux:
        feedback_muxes(args.build)
    if args.routed:
        routed_bits(args.build)
    with tempfile.TemporaryDirectory() as temp:
        verify(args.build, Path(temp))
