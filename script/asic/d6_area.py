"""Adapt a final Gowin D6 board netlist for the shared ASIC mapping script."""
import re

CPU_PREFIX = "murax__H__system_cpu__H__"
RF = re.compile(
    r"^SDPB\s+\\(\S+)\s+\(([^;]+)\);\n((?:defparam\s+\\\1\s*\.\w+=[^;]+;\n)+)", re.M)
RF_PARAMS = dict(READ_MODE="1'b0", BIT_WIDTH_0="32", BIT_WIDTH_1="32",
                 RESET_MODE='"SYNC"', BLK_SEL_0="3'b000", BLK_SEL_1="3'b000")
RF_FIXED = dict(RESETA="GND", RESETB="GND", OCE="GND", CLKB="sys_clk",
                BLKSELA="{GND,GND,GND}", BLKSELB="{GND,GND,GND}")

# Only the FPGA-specific infrastructure is adapted. All LUT truth tables,
# datapath cells, CE signals and connections come from the actual D6.v.
MODELS = """
module INV(input I, output O);
  assign O = ~I;
endmodule

module AsicRF(input clk, we, re, input [13:0] wa, ra, rb,
              input [31:0] d, output reg [31:0] a, b);
  reg [31:0] RegFilePlugin_regFile [0:31];
  always @(posedge clk) if (re) begin
    a <= RegFilePlugin_regFile[ra[9:5]];
    b <= RegFilePlugin_regFile[rb[9:5]];
  end
  always @(negedge clk) if (we) RegFilePlugin_regFile[wa[9:5]] <= d;
endmodule
"""


def compact(s):
    return re.sub(r"[\\\s]", "", s)


def adapt(text):
    """Fold only the supported replicated 32-bit 2R1W memory configuration."""
    def require(ok, why):
        if not ok:
            raise ValueError("Unsupported D6 mapping: " + why)

    require(re.search(r"^VCC \w+\s*\(\s*\.V\(VCC\)\s*\);", text, re.M) and
            re.search(r"^GND \w+\s*\(\s*\.G\(GND\)\s*\);", text, re.M), "supply nets")
    text, count = re.subn(r"^GSR \w+\s*\(\s*\.GSRI\(VCC\)\s*\);", "", text, flags=re.M)
    require(count == 1, "expected one inactive global reset")
    matches = list(RF.finditer(text))
    require(len(matches) == 2 and len(re.findall(r"^SDPB\b", text, re.M)) == 2,
            "expected exactly two CPU SDPBs")
    ports = []
    for name, body, params in (m.groups() for m in matches):
        require(name.startswith(CPU_PREFIX + "RegFilePlugin_regFile"), "RF hierarchy")
        require(dict(re.findall(r"\.(\w+)=([^;]+);", params)) == RF_PARAMS, "RF parameters")
        p = dict(re.findall(r"\.(\w+)\(([^()]*)\)", body))
        require(set(p) == set(RF_FIXED) | {"CLKA","CEA","CEB","DI","ADA","ADB","DO"},
                "RF interface")
        require(all(compact(p[k]) == value for k,value in RF_FIXED.items()), "RF enables or clock")
        for pin, low in (("ADA", ["GND"]+["VCC"]*4), ("ADB", ["GND"]*5)):
            addr = compact(p[pin]).strip("{}").split(",")
            # A contiguous five-bit RF index may be printed as one vector
            # instead of five scalar wires. Only the address field can vary.
            if len(addr) == 10:
                part = re.fullmatch(r"(\w+)\[(\d+):(\d+)\]", addr[4])
                require(part and int(part[2])-int(part[3]) == 4, "RF index width")
                addr[4:5] = [f"{part[1]}[{i}]" for i in range(int(part[2]), int(part[3])-1, -1)]
            require(len(addr) == 14 and addr[:4] == ["GND"]*4 and addr[9:] == low,
                    "RF address range or byte enables")
        ports.append(p)
    a,b = ports
    require(all(compact(a[k]) == compact(b[k]) for k in a if k not in ("DO","ADB")),
            "replicas disagree on write port or read enable")
    require(a["DO"] != b["DO"] and a["ADB"] != b["ADB"], "independent read ports")
    clocks = re.findall(r"^INV\s+\S+\s+\(\s*\.I\(sys_clk\),\s*\.O\(([^)]+)\)\s*\);", text, re.M)
    require(compact(a["CLKA"]) in map(compact, clocks), "RF write clock")
    inst = f"""AsicRF {CPU_PREFIX}rf (
    .clk(sys_clk), .we({a['CEA']}), .re({a['CEB']}), .wa({a['ADA']}), .d({a['DI']}),
    .ra({a['ADB']}), .rb({b['ADB']}), .a({a['DO']}), .b({b['DO']})
);
"""
    first, second = matches
    return (text[:first.start()] + inst + text[first.end():second.start()] +
            text[second.end():] + MODELS)


def prepare(work, script):
    raw = (work/"D6.v").read_text(encoding="utf-8")
    (work/"d6_asic.v").write_text(adapt(raw), encoding="utf-8")
    # Split the named primitives before flattening their behavioral models.
    before, sep, after = script.partition("proc\n")
    if not sep or "MuraxJtag.v" not in before:
        raise ValueError("Review ASIC mapping script front end")
    return f"""read_verilog +/gowin/cells_sim.v
read_verilog -lib gw_jtag.v
read_verilog -sv -DSYNTHESIS d6_asic.v
hierarchy -check -top murax_tangnano4k_jtag
proc
submod -name VexRiscv murax_tangnano4k_jtag/c:{CPU_PREFIX}*
""" + after
