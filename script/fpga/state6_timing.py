"""Generate and audit phase exceptions for the state6 pipeline.

Use a mapped reference for pin discovery. Regenerate from the actual routed
netlist before accepting a report. No placement digest or LUT ordinal here.
"""
import argparse
from functools import lru_cache
from fnmatch import fnmatchcase
from pathlib import Path
import re

from reuse25 import PNR, SDC

CPU = "murax/system_cpu/"
IR = "murax/system_instructionRam/ram_ram_"
RF = CPU + "RegFilePlugin_regFile"
BASE = CPU + "FazyFetch_base"
STATE = CPU + "execute_FazyShift_state"
PC = IR + "*/AD* " + BASE + "*/D"


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def bits(bus):
    for part in bus.strip("{}").split(","):
        m = re.fullmatch(r"(.*)\[(\d+):(\d+)]", part)
        if m:
            yield from (f"{m[1]}[{i}]" for i in range(int(m[2]), int(m[3])-1, -1))
        else:
            yield part


def addsub_table(output):
    # GW1N prim_sim.v, ALU_MODE=2. The low two sums are discarded by
    # instruction fetch, but their carry into bit 2 must still be modeled.
    mask = 0
    for row in range(16):
        a,b,add,carry = ((row >> i) & 1 for i in range(4))
        propagate = a ^ b ^ (1-add)
        bit = (propagate ^ carry) if output == "SUM" else (carry if propagate else a)
        mask |= bit << row
    return mask


class Net:
    """Single-bit dependency analysis. Unknown ALU modes retain all inputs.
    For LUTs and muxes eliminate only arcs masked for every free input value.
    """
    def __init__(self, vo):
        self.cells, self.logic = {}, {}
        modes = dict(re.findall(r"^defparam\s+\\?(\S+)\s*\.ALU_MODE=(\d+);", vo, re.M))
        init = dict(re.findall(r"^defparam\s+\\?(\S+)\s*\.INIT=\d+'h(\w+);", vo, re.M))
        for kind, name, raw in re.findall(r"^(\w+)\s+\\?(\S+)\s+\(([^;]+?)\);", vo, re.M):
            p = dict(re.findall(r"\.(\w+)\(([^()]*)\)", re.sub(r"[\\\s]", "", raw)))
            self.cells[name] = kind, p
            if kind.startswith("LUT"):
                self.logic[p["F"]] = (name, [p[f"I{i}"] for i in range(int(kind[-1]))], int(init[name], 16))
            elif kind.startswith("MUX2_LUT"):
                self.logic[p["O"]] = (name, [p[k] for k in ("I0", "I1", "S0")], 0xca)
            elif kind == "INV":
                self.logic[p["O"]] = (name, [p["I"]], 1)
            elif kind == "ALU":
                for y in ("COUT", "SUM"):
                    if p.get(y):
                        if modes.get(name) == "2":
                            args = [p[k] for k in ("I0", "I1", "I3", "CIN")]
                            self.logic[p[y]] = (name, args, addsub_table(y))
                        else:
                            args = [v for k, v in p.items() if k not in ("COUT","SUM")]
                            self.logic[p[y]] = (name, args, None)
            elif name.startswith("murax/"):
                require(kind.startswith("DFF") or kind in ("SP", "SDPB"), "Unknown cell "+kind)
        self.state = {}
        for name, (kind, p) in self.cells.items():
            m = re.fullmatch(STATE + r"_(\d+)(?:_\w+)?", name)
            if m and kind.startswith("DFF"):
                i = int(m[1])
                require(i not in self.state and p["CLK"] == "sys_clk", "Ambiguous state register")
                self.state[i] = name
        require(set(self.state) == set(range(6)), "Expected six state FFs")
        self.q = [self.cells[self.state[i]][1]["Q"] for i in range(6)]
        self.irq = any(n.startswith(CPU+"irqActive") and k.startswith("DFF")
                       for n,(k,p) in self.cells.items())

    def trace(self, fixed):
        # Results are (constant or None, possible sources). Distinct unknown
        # inputs are free even when correlated, a conservative overestimate.
        @lru_cache(None)
        def walk(wire):
            if wire in fixed:
                if fixed[wire] is None:
                    return None, {wire}
                return fixed[wire], set()
            if wire not in self.logic:
                return None, {wire}
            name, inputs, table = self.logic[wire]
            args = [walk(w) for w in inputs]
            if table is None:
                return None, set().union(*(v for _, v in args))
            rows = {i: (table >> i) & 1 for i in range(1 << len(args))
                    if all(x is None or x == (i >> j) & 1 for j,(x,_) in enumerate(args))}
            if len(set(rows.values())) == 1:
                return next(iter(rows.values())), set()
            sources = set()
            for j, (_, deps) in enumerate(args):
                if any(rows.get(i ^ (1 << j), v) != v for i, v in rows.items()):
                    sources.update(deps)
            return None, sources
        return walk

    def inspect(self, rvc=False, phase_audit=None):
        ff = {n:p for n,(k,p) in self.cells.items() if k.startswith("DFF")}
        pcs = [p for n,p in ff.items() if n.startswith(BASE)]
        ir = [p for n,(k,p) in self.cells.items() if k == "SP" and n.startswith(IR)]
        rf = [p for n,(k,p) in self.cells.items() if k == "SDPB" and n.startswith(RF)]
        inv = {w for w,(_,x,t) in self.logic.items() if x == ["sys_clk"] and t == 1}
        require(len(pcs)==(12 if rvc else 11) and len(ir)==4 and len(rf)==2, "Expected PC13, IRAM and two RF copies")
        require(all(p["CLK"] in inv for p in pcs+ir) and
                all(p["CLKA"] in inv and p["CLKB"]=="sys_clk" for p in rf), "Wrong memory/PC edges")
        tags = {p["Q"] for n,p in ff.items() if re.fullmatch(r"murax/(?:_zz_)?system_(?:mmioRead|readPending)(?:_\w+)?", n)}
        selected = {p["Q"] for n,p in ff.items()
                    if n.startswith("murax/system_readPending") or fnmatchcase(n,"murax/*system_mmioRead*")}
        require(len(tags)==2 and selected == tags, "Missing or ambiguous PMB response tags")
        require({n for n in ff if n.startswith(STATE+"_")} == set(self.state.values()),
                "Unexpected register in the state group")
        require(len([n for n in ff if n.startswith(CPU+"FazyPipeline_upper")])==30 and
                len([n for n in ff if n.startswith(CPU+"FazyPipeline_lane")])==2,
                "Changed writeback boundaries")
        addrs = [p["D"] for p in pcs] + [w for p in ir for w in bits(p["AD"])]
        constants = {"GND":0, "VCC":1}
        raw = self.trace(constants)
        slot = dict(constants, **{self.q[2]:0, self.q[5]:0})
        live = self.trace(slot)
        for a,b in ((1,0),(0,1),(1,1)):
            ex = self.trace({**constants, self.q[2]:a, self.q[5]:b})
            normal = self.trace({**constants, self.q[2]:a, self.q[5]:b, "loader_status[4]":0})
            require(all(normal(p["CE"])[0]==0 for p in ir), "IRAM enabled in EX")
            require(all(ex(p["CEB"])[0]==0 for p in rf), "RF reads while EX is busy")
            require(all(ex(p["CE"])[0]==0 for p in pcs), "PC updates in EX")
        # In a PC slot no writeback feedback may reach any CPU/loader address.
        if not rvc and phase_audit is None:  # Only the legacy profile requests a PMB false path.
            require(not any(tags & live(w)[1] for w in addrs), "PMB tag reaches PC in MEM")
        require(tags <= set().union(*(raw(w)[1] for w in addrs)), "Missing tag paths")
        loader = self.trace({**constants, "loader_status[4]":1})
        for p in ir:
            for w in bits(p["AD"]):
                require(all(x.startswith("loader_adr[") for x in loader(w)[1]), "Loader shares CPU address")
        # With IRQ, take and MRET cancel issue at the decode edge. Keep
        # state[2], RF enables and all IRQ registers on the half-cycle path.
        valid, = [p["Q"] for n,p in ff.items() if n.startswith("murax/system_instructionRspValid")]
        for v in (0, 1):
            decode = self.trace({**slot, valid:v})
            for i in range(6):
                p = ff[self.state[i]]
                if self.irq and i == 2 and v:
                    continue
                require(decode(p["CE"])[0]==1 and decode(p["D"])[0]==(v if i==2 else 0),
                        f"Decode edge now consumes data in state bit {i}")
            if not self.irq or not v:
                require(all(decode(p["CEB"])[0]==v for p in rf), "RF issue condition changed")
        if phase_audit is not None:
            phase_audit(self)
            return [], []
        if rvc:
            # Raw IRAM bit positions are no longer opcode positions. Leave all
            # opcode-dependent paths timed, including both halfword banks.
            require(not self.irq, "RVC IRQ requires a separate MRET audit")
            return [], []
        if self.irq:
            active, = [p["Q"] for n,p in ff.items() if n.startswith(CPU+"irqActive")]
            level, = [p["Q"] for n,p in ff.items() if n.startswith(CPU+"areaInterrupt_buffercc/buffers_1")]
            word = [f"system_instructionRam_io_loaderRead[{i}]" for i in range(32)]
            require(set(word) <= {w for p in ir for w in bits(p["DO"])}, "IRQ instruction inputs missing")
            p = ff[self.state[2]]
            for inside, request, inst, issue in [(0,0,None,1), (0,1,None,0), (1,None,0x30200073,0)] + [
                    (1,None,0x30200073 ^ (1<<i),1) for i in range(32)]:
                fixed = {**slot, valid:1, active:inside, level:request}
                if inst is not None:
                    fixed.update({w:(inst>>i)&1 for i,w in enumerate(word)})
                dec = self.trace(fixed)
                require(dec(p["CE"])[0]==1 and dec(p["D"])[0]==issue and
                        all(dec(port["CEB"])[0]==issue for port in rf), "IRQ decode/issue mismatch")
        # Only unobservable data inputs of CPU LUTs in the PC cone. The
        # controlling input and the EX->PC transition must stay timed.
        cone = set()
        def visit(w):
            if w in cone or w not in self.logic:
                return
            cone.add(w)
            for x in self.logic[w][1]:
                visit(x)
        for w in addrs:
            visit(w)
        masked = []
        for out in sorted(cone):
            name, args, _ = self.logic[out]
            if not name.startswith(CPU) or not self.cells[name][0].startswith("LUT"):
                continue
            if live(out)[0] != 0:
                continue
            for i, w in enumerate(args):
                if w not in self.logic or not raw(w)[1].intersection(self.q) or live(w)[0] is not None:
                    continue
                if all(self.trace({**slot, w:v})(out)[0] == 0 for v in (0,1)):
                    masked.append(f"{name}/I{i}")
        # An EX-only input of the RS1 enable may converge with the actual
        # JALR select. Require a proof under BOTH instruction[2] cofactors.
        # Never relax the select itself or any path ending outside PC/IRAM.
        serial = []
        use = CPU+"execute_FazySrc_useA"
        if use in cone and self.cells[self.logic[use][0]][0].startswith("LUT"):
            owner, inputs, _ = self.logic[use]
            opcode = "system_instructionRam_io_loaderRead[2]"
            require(any(opcode in set(bits(p["DO"])) for p in ir), "Instruction bit 2 missing")
            indirect = self.trace({**constants, opcode:1})
            direct = self.trace({**slot, opcode:0, use:None})
            if all(use not in direct(w)[1] for w in addrs):
                for i,w in enumerate(inputs):
                    if w in self.logic and raw(w)[1].intersection(self.q) and indirect(w)[0]==0:
                        serial.append(f"{owner}/I{i}")
        return sorted(masked), serial

    def pc_exceptions(self):
        """Prove data-only exceptions in the address cone of the state6 core.

        Do not match LUT or MUX ordinals. A selector arc remains live even if
        both data legs of the same mux are false for state[0] as the source.
        """
        ff = {name: p for name, (k, p) in self.cells.items() if k.startswith("DFF")}
        ir = [p for name, (k, p) in self.cells.items() if k == "SP" and name.startswith(IR)]
        addresses = [p["D"] for name, p in ff.items() if name.startswith(BASE)]
        addresses += [w for p in ir for w in bits(p["AD"])]
        writeback = [w for k, p in self.cells.values() if k == "SDPB" for w in bits(p["DI"])]
        const = {"VCC": 1, "GND": 0}
        slot = {**const, self.q[2]: 0, self.q[5]: 0}
        raw, live = self.trace(const), self.trace(slot)

        # Only registered peripheral read data reaching both RF and address
        # cones can qualify. Preserve the data path to RF and every hold check.
        def sources(trace, wires):
            return set().union(*(trace(w)[1] for w in wires))

        feedback = sources(raw, addresses) & sources(raw, writeback)
        peripheral = {name: p["Q"] for name, p in ff.items()
                      if name.startswith(("murax/system_timer/", "murax/system_gpio"))
                      and p["Q"] in feedback and p["CLK"] == "sys_clk"}
        observed = sources(live, addresses)
        require(not observed.intersection(peripheral.values()), "Peripheral feedback reaches PC in MEM")
        replies = sorted(name + "/Q" for name in peripheral)

        # Resolve instruction pins by their physical RAM outputs. The decoder
        # identifies indirect jumps by inst[6,4,3,2] = 1001. Other bits stay free.
        ir_bits = {w for p in ir for w in bits(p["DO"])}
        opcode = [f"system_instructionRam_io_loaderRead[{i}]" for i in (2, 3, 4, 6)]
        require(ir_bits.issuperset(opcode), "Missing instruction outputs")
        cases = [dict(zip(opcode, ((value >> i) & 1 for i in range(4)))) for value in range(16)]
        direct = [self.trace({**slot, **op}) for i, op in enumerate(cases) if i != 9]
        # An indirect jump in EX must transition to redirect MEM (000011).
        # The same instruction is held until the MEM falling edge.
        ex = self.trace({**const, **cases[9], **{q: int(i == 2) for i, q in enumerate(self.q)}})
        for i, name in self.state.items():
            p = ff[name]
            require(ex(p["CE"])[0] == 1 and ex(p["D"])[0] == int(i < 2),
                    "Indirect jump no longer enters redirect MEM")

        q0 = self.q[0]
        phases = [self.trace({**slot, q0: bit}) for bit in (0, 1)]
        pins = [[], []]
        for out, (name, args, _) in self.logic.items():
            if not name.startswith(CPU) or not self.cells[name][0].startswith("MUX2_LUT"):
                continue
            # Recognize a PC delta mux by its selector, not its position.
            if [trace(args[2])[0] for trace in phases] != [0, 1]:
                continue
            # For JALR even an arbitrary mux output cannot reach AD or PC D.
            jalr = self.trace({**slot, **cases[9], q0: 1, out: None})
            if out in sources(jalr, addresses):
                continue
            for i, wire in enumerate(args[:2]):
                # For all other opcodes, vary q0 freely. Every data input
                # we exclude must be independent of q0 in the PC slot.
                if q0 in live(wire)[1] and all(q0 not in trace(wire)[1] for trace in direct):
                    pins[i].append(f"{name}/I{i}")
        return sorted(pins[0]), replies, sorted(pins[1])


PC_RULES = ("pick", "peripherals", "both", "offsets", "rvc")


def constraints(vo, mhz, pc_rules="both", phase_audit=None):
    require(pc_rules in PC_RULES, "Invalid PC rule set")
    require(0 < mhz <= 100, "Invalid clock frequency")
    net = Net(vo)
    masked, serial = net.inspect(rvc=pc_rules == "rvc", phase_audit=phase_audit)
    lines = [
        "# PC13 state6, CPU owns the IRAM address only in the PC slot.",
        "create_clock -name input_clk -period 37.037 [get_ports {clk27M}]",
        f"create_clock -name sys_clk -period {1000/mhz:.3f} [get_pins {{pll_inst/CLKOUTD}}]",
        "create_clock -name jtag_tck -period 1000 [get_ports {tck_pad_i}]",
        "set_false_path -from [get_clocks {sys_clk}] -to [get_clocks {jtag_tck}]",
        "set_false_path -from [get_clocks {jtag_tck}] -to [get_clocks {sys_clk}]",
        "set_max_delay -from [get_pins {murax/system_spRam/gowinSp16*/DO*}] "
        "-to [get_pins {" + IR + "*/AD*}] 34.5",
    ]
    def pair(src, dst):
        for mode in ("2 -setup", "1 -hold"):
            lines.append(f"set_multicycle_path {mode} -from [get_pins {{{src}}}] -to [get_pins {{{dst}}}]")
    # Keep RF address/enable and instruction response -> issue at T/2.
    delayed = [net.state[i] for i in (0,1,3,4,5)] if net.irq else [STATE+"_*"]
    data = " ".join(name+"/D" for name in delayed)
    enables = " ".join(name+"/CE" for name in delayed)
    # In RVC the falling-edge PC[1] chooses the two RAM halfwords. It
    # has the same EX sampling edge as DO, but the RF and issue still
    # have only half a cycle. Select exactly the bit-1 FF, never bit 10/11.
    window = IR+"*/DO*"
    if pc_rules == "rvc":
        select, = [name for name, (kind, p) in net.cells.items()
                   if kind.startswith("DFF") and re.fullmatch(BASE + r"_1_\w+", name)]
        window += " " + select + "/Q"
    pair(window, " ".join([CPU+"FazyPipeline_upper*/*", CPU+"FazyPipeline_lane*/*",
         data, enables, "murax/system_gpio*/*/*", "murax/system_readPending*/*",
         "murax/*system_mmioRead*/D", "murax/system_spRam/gowinSp16*/*", "murax/system_timer/*/*"]))
    pair(RF+"*/DO*", PC)
    if masked:
        src = " ".join(net.state[i]+"/Q" for i in range(6))
        lines.append(f"set_false_path -setup -from [get_pins {{{src}}}] "
                     f"-through [get_pins {{{' '.join(masked)}}}] -to [get_pins {{{PC}}}]")
    if pc_rules == "rvc":
        upper = " ".join(name + "/Q" for name, (kind, p) in net.cells.items()
                         if name.startswith(BASE) and name != select and kind.startswith("DFF"))
        pair(upper, data)
        return "\n".join(lines)+"\n"
    lines.append("set_false_path -setup -from [get_pins {murax/system_readPending*/Q "
                 "murax/*system_mmioRead*/Q}] -to [get_pins {" + PC + "}]")
    pair(BASE+"*/Q", data)
    if serial:
        lines.append("set_false_path -setup -from [get_pins {" + STATE + "_*/Q}] "
                     f"-through [get_pins {{{' '.join(serial)}}}] -to [get_pins {{{PC}}}]")
    if phase_audit is not None:
        return "\n".join(lines)+"\n"
    zero, replies, offset = net.pc_exceptions()
    cuts = []
    if pc_rules != "peripherals":
        cuts.append((zero, True))
    if pc_rules != "pick":
        cuts.append((replies, False))
    if pc_rules == "offsets":
        cuts.append((offset, True))
    for data, via in cuts:
        if not data:
            continue
        src = net.state[0] + "/Q" if via else " ".join(data)
        through = f"-through [get_pins {{{' '.join(data)}}}] " if via else ""
        lines.append(f"set_false_path -setup -from [get_pins {{{src}}}] "
                     f"{through}-to [get_pins {{{PC}}}]")
    return "\n".join(lines)+"\n"



def generate(folder, mhz, pc_rules="both"):
    return constraints((folder / PNR / "MuraxV4.vo").read_text(), mhz, pc_rules)


def commands(text):
    return [s.strip() for s in text.splitlines() if s.strip() and not s.lstrip().startswith("#")]


# Tighten only the falling-edge IRAM/halfword to rising-edge RF address path.
RF25 = (f"set_max_delay -from [get_pins {{{IR}*/DO* {BASE}_1_s0/Q}}] "
        f"-to [get_pins {{{RF}*/ADB*}}] 20.000")


def check_board_clock(folder):
    """Verify the mapped PLL and STA clock together. SDC alone cannot set the PLL."""
    pnr = folder / PNR
    vo = (pnr / 'MuraxV4.vo').read_text()
    report = (pnr / 'MuraxV4.tr').read_text()
    params = dict(re.findall(r'defparam pll_inst\.(\w+)="?([^";]+)"?;', vo))
    expected = dict(FCLKIN='27', IDIV_SEL='8', FBDIV_SEL='39', ODIV_SEL='8',
                    DYN_SDIV_SEL='6', CLKOUTD_SRC='CLKOUT', CLKOUTD_BYPASS='false',
                    CLKOUT_BYPASS='false', CLKFB_SEL='internal')
    require(all(params.get(k) == v for k, v in expected.items()) and '.CLKOUTD(sys_clk)' in vo,
            'Expected 27 MHz / 9 * 40 / 6 on pll_inst/CLKOUTD')
    require(re.search(r'\binput_clk\s+Base\s+37\.037\s+27\.000MHz.*\bclk27M\b', report) and
            re.search(r'\bsys_clk\s+Base\s+50\.000\s+20\.000MHz.*\bpll_inst/CLKOUTD\b', report),
            'Expected a 27 MHz oscillator and 20 MHz system clock in the routed report')


def rf_timing(report):
    """Read the half-cycle budget and setup slack from the same RF constraint."""
    # PC[1] can acquire a different suffix when Gowin remaps the design.
    pins = re.escape(RF25.rsplit(' ', 1)[0]).replace('FazyFetch_base_1_s0/', r'FazyFetch_base_1_\w+/')
    header = re.search(r'Timing Path Constraint\[\d+\]: ' + pins + r' ([\d.]+)', report)
    require(header, 'Missing RF address timing constraint')
    section = report[header.end():].split('Timing Path Constraint[', 1)[0]
    slack = re.search(r'Slack\s*:\s*([-\d.]+)', section)
    require(slack, 'Missing RF address slack')
    return float(header[1]), float(slack[1])


def check(folder, mhz, pc_rules="both", rf25=False):
    if mhz == 20:
        check_board_clock(folder)
    expected = commands(generate(folder, mhz, pc_rules))
    if rf25:
        require(pc_rules == "rvc" and mhz == 16, "RF25 requires the 16 MHz RVC profile")
        expected.append(RF25)
    require(commands((folder / SDC).read_text()) == expected, "SDC no longer matches the mapped logic")
    report = (folder / PNR / "MuraxV4.tr").read_text()
    active = re.findall(r"TC_\w+\s+Actived\s+((?:set_|create_)[^\n]+)", report)
    require(sorted(expected) == sorted(s.strip() for s in active), "Inactive or unexpected constraints")
    # Check actual exception paths, not just the presence of a command.
    tables = {}
    for section in re.split(r"Timing Path Constraint\[\d+]: ", report)[1:]:
        rule, _, body = section.partition("\n")
        tables.setdefault(rule.strip(), body.split("Path Summary:", 2)[1:2])
    for rule in expected:
        if not rule.startswith(("set_multicycle_path", "set_max_delay")):
            continue
        rows = tables.get(rule)
        require(rows and "No timing paths" not in rows[0], "No path for "+rule)
        from_pin = rule.split("{",1)[1]
        edges = "FR" if from_pin.startswith((IR, BASE)) else "RF"
        row = rows[0]
        edge = "".join(re.findall(r"(?:Launch|Latch) Clk\s*: sys_clk:\[([RF])]", row))
        require(edge == edges, "Unexpected clock edges for "+rule)
        slack = float(re.search(r"Slack\s*:\s*([-\d.]+)", row)[1])
        require(slack >= 0, "Negative exception slack: "+rule)
        if " -setup " in rule:
            relation = float(re.search(r"Setup Relationship: ([\d.]+)", row)[1])
            require(abs(relation-1.5*1000/mhz)<0.005, "Wrong setup budget: "+rule)
        elif " -hold " in rule:
            relation = float(re.search(r"Hold Relationship: ([-\d.]+)", row)[1])
            require(abs(relation+0.5*1000/mhz)<0.005, "Wrong hold relationship: "+rule)
        if rule == RF25:
            require("/ADB[" in row and "20.000" in row, "Unexpected RF address report")
            print(f"RF address WNS {slack:+.3f} ns, half-cycle equivalent {500/(20-slack):.3f} MHz")
        print(rule.split()[0], edges, slack, "ns")
    v = [int(re.search(rf"<Numbers of {kind} Violated Endpoints>:(\d+)", report)[1])
         for kind in ("Setup", "Hold")]
    clk = re.search(r"sys_clk\s+([\d.]+)\(MHz\)\s+([\d.]+)\(MHz\)", report)
    require(clk and abs(float(clk[1])-mhz)<0.002, "Wrong sys_clk")
    html = (folder / PNR / "MuraxV4_tr_content.html").read_text()
    frequencies = re.findall(r"([\d.]+)\(MHz\)", html)
    require(len(frequencies)>=2 and float(frequencies[0])==float(clk[1]) and
            abs(float(frequencies[1])-float(clk[2])) < 0.002, "Clock summary mismatch")
    print(f"sys_clk {clk[1]} MHz, HTML Fmax {frequencies[1]} MHz, setup/hold violations {v}")
    require(not any(v), "Timing failed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["emit","check"])
    parser.add_argument("design", type=Path)
    parser.add_argument("--mhz", type=float, default=25)
    parser.add_argument("--pc-rules", choices=PC_RULES, default="both",
                        help="Select PC data exceptions. offsets includes both and the I1 legs.")
    args = parser.parse_args()
    if args.action == "check":
        check(args.design, args.mhz, args.pc_rules)
    else:
        print(generate(args.design, args.mhz, args.pc_rules), end="")
