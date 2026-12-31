"""Exercise the state6 timing generator on an actual routed Gowin netlist."""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "script/asic"))
from state6_timing import BASE, Net, PNR, constraints, require


def test(vo):
    orig = constraints(vo, 25, "offsets")
    net = Net(vo)
    masked, serial = net.inspect()
    require(len(serial)==1, "Expected one EX operand gate")
    require(masked, "Expected at least one PC-slot mask in this test fixture")
    # Regenerate even if the mapper has renumbered all LUT/MUX instances.
    names = {n: n.rpartition("/")[0]+"/changed_" + str(i) if "/" in n else "changed_"+str(i) for i,(n,(k,p)) in enumerate(net.cells.items())
             if k.startswith(("LUT", "MUX"))}
    new_vo = re.sub(r"(?m)^(?:LUT\d+|MUX2_LUT\d+|defparam) (\\?)([^.\s]+)(?=[. ])",
                    lambda m: m[0].replace(m[2],names.get(m[2],m[2])), vo)
    new = constraints(new_vo, 25, "offsets")
    zero, replies, offset = net.pc_exceptions()
    require((len(zero),len(replies),len(offset)) == (9,29,6), "Unexpected PC27 fixture")
    require(all("system_timer/" in pin for pin in replies), "Unconnected GPIO cut")
    default = constraints(vo, 25)
    require(all(pin in default for pin in zero + replies), "Missing PC exception")
    require(all(pin not in default for pin in offset), "Unexpected offset exception")
    peripherals = constraints(vo, 25, "peripherals")
    require(all(pin not in peripherals for pin in zero), "Unexpected pick cut")
    pick = constraints(vo, 25, "pick")
    require(all(pin not in pick for pin in replies), "Unexpected peripheral cut")
    for pin in masked + serial + zero + offset:
        cell, port = pin.rsplit("/",1)
        require(pin not in new and names[cell]+"/"+port in new, "Stale LUT exception")
    require("set_false_path -setup" in orig and " -hold " in orig, "Incomplete SDC")

    # Change a masked LUT to pass its input through. The old pin should
    # disappear automatically, or a stricter guard should refuse the mapping.
    cell, port = masked[0].rsplit("/",1)
    width = int(net.cells[cell][0][-1])
    truth = sum(((r >> int(port[1:])) & 1) << r for r in range(1<<width))
    bad, count = re.subn(r"(defparam \\" + re.escape(cell) + r"\s+\.INIT=\d+'h)\w+",
                         lambda m: m[1]+f"{truth:X}", vo)
    require(count==1, "Could not perturb the LUT")
    require(masked[0] not in constraints(bad,25), "Unmasked data arc still excluded")

    # Break the JALR cofactor and then the low-bit carry proof.
    cell, pin = serial[0].rsplit("/",1)
    wire = net.cells[cell][1][pin]
    source = net.logic[wire][0]
    bad, count = re.subn(r"(defparam \\"+re.escape(source)+r"\s+\.INIT=\d+'h)\w+", r"\g<1>FFFF", vo)
    require(count==1 and serial[0] not in constraints(bad,25), "Bad EX gate still excluded")
    bad, count = re.subn(r"(defparam \\\S+/addSubBit .ALU_MODE=)2;", r"\g<1>0;", vo)
    require(count==1 and serial[0] not in constraints(bad,25), "Unverified carry still excluded")

    for name, port, value, reason in ((net.state[0],"D","VCC","Decode edge"),
                                     (next(n for n in net.cells if n.startswith(BASE) and
                                           net.cells[n][0].startswith("DFF")), "CE","VCC","PC updates")):
        bad, count = re.subn(r"(\\"+re.escape(name)+r"\s+\([^;]*?\."+port+r"\()[^()]*\)",
                             lambda m: m[1]+value+")",vo)
        require(count==1, "Failed to mutate "+name)
        try:
            constraints(bad,25)
        except ValueError as e:
            require(reason in str(e), "Unexpected validation error: "+str(e))
        else:
            raise AssertionError("Accepted invalid "+name)
    test_pc_gates(vo, zero, replies, offset)
    print("PASS mapped instance rename, mask removal, decode and PC guard mutations")


def test_pc_gates(vo, zero, replies, offset):
    # A newly sensitized data pin cannot inherit the old exception.
    for leg, samples in ((0,zero), (1,offset)):
        net = Net(vo)
        cell, port = samples[0].rsplit("/", 1)
        output = net.cells[cell][1]["O"]
        net.logic[output][1][leg] = net.q[0]
        require(samples[0] not in net.pc_exceptions()[2*leg], "Live data path excluded")
        # Let the entire mux drive PC directly, bypassing the JALR guard.
        net = Net(vo)
        pc = next(p for name,(k,p) in net.cells.items() if name.startswith(BASE) and k.startswith("DFF"))
        pc["D"] = output
        require(samples[0] not in net.pc_exceptions()[2*leg], "JALR bypass unguarded")
    for mutation in ("redirect", "feedback"):
        net = Net(vo)
        if mutation == "redirect":
            net.cells[net.state[0]][1]["D"] = "GND"
            reason = "Indirect jump"
        else:
            pc = next(p for name,(k,p) in net.cells.items() if name.startswith(BASE) and k.startswith("DFF"))
            pc["D"] = net.cells[replies[0].rsplit("/",1)[0]][1]["Q"]
            reason = "Peripheral feedback"
        try:
            net.pc_exceptions()
        except ValueError as exc:
            require(reason in str(exc), f"Unexpected failure: {exc}")
        else:
            raise AssertionError("Undetected " + mutation)
    print("PASS PC mux legs, indirect redirection, live Timer path and GPIO exclusion")


if __name__ == "__main__":
    test((Path(sys.argv[1]) / PNR / "MuraxV4.vo").read_text())
