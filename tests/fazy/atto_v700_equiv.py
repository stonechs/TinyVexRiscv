"""Check the Atto V7.0.0 area changes against a baseline Gowin build using Yosys."""
import argparse
from pathlib import Path
import re
import shutil
import subprocess
import tempfile


def extract_cpu(build, name):
    # Cut the pipeline at the capture and at the EX operands. Keep the actual
    # RHS of the saved instruction and upper-window register in each cone.
    source = (build / "MuraxJtag.v").read_text()
    rtl = source[source.index("module VexRiscv ("):].split("endmodule", 1)[0]
    rtl = rtl.replace("module VexRiscv (", f"""module {name} (
  input [31:0] srcInst, srcRs1, srcRs2, srcPc, srcDecPc,
  input srcEx, srcRedirect, srcInc, srcBeat,
  output [31:0] instr, a, b, logicBits, factor,
  output [4:0] amount,
  output [7:0] ctrl,
""")
    inputs = {
        "FazyPipeline_di": "srcInst",
        "execute_RS1": "srcRs1",
        "execute_RS2": "srcRs2",
        "execute_PC": "srcPc",
        "decode_PC": "srcDecPc",
        # FazyBranch.taken implies opcode bit 6 for every redirect.
        "execute_REDIRECT": "srcRedirect && execute_INSTRUCTION[6]",
        "execute_PC_INC": "srcInc",
    }
    for signal, value in inputs.items():
        rtl, count = re.subn(rf"  assign {signal} = .*?;", f"  assign {signal} = {value};", rtl)
        if count != 1:
            raise ValueError(f"Unexpected driver for {signal}")
    saved = re.search(r"FazyPipeline_saved <= (.*?);", rtl)[1]
    upper = re.search(r"dual18High <= (.*?);", rtl)[1]
    for signal, expr in (("FazyPipeline_saved", saved), ("dual18Second", "srcBeat"), ("serialStall", "srcEx")):
        rtl = rtl.replace(signal + " <=", "unused_" + signal + " <=")
        rtl, count = re.subn(
            rf"  reg +(\[\d+:0\] +)?{signal};",
            lambda m: f"  reg {m[1] or ''}unused_{signal};\n  wire {m[1] or ''}{signal};",
            rtl,
        )
        if count != 1:
            raise ValueError(f"Unexpected declaration for {signal}")
        rtl += f"\n  assign {signal} = {expr};\n"
    return rtl + """  assign instr = execute_INSTRUCTION;
  assign a = execute_FazySrc_a;
  assign b = execute_FazySrc_b;
  assign logicBits = execute_LOGIC_DATA;
  assign factor = execute_FazyMul_factor;
  assign amount = execute_SHAMT;
  assign ctrl = {execute_FazyMul_active, execute_USE_LOGIC, execute_IS_SLT, dual18First,
                 execute_FazyMul_unit_signedA, execute_FazyMul_unit_signedB,
                 execute_FazyMul_unit_ordinary, """ + upper + """};
endmodule
"""


CELLS = """
module LUT4 #(parameter [15:0] INIT=0)(input I0,I1,I2,I3,output F);
  assign F=INIT[{I3,I2,I1,I0}];
endmodule
module MUX2_LUT5(input I0,I1,S0,output O);
  assign O=S0?I1:I0;
endmodule
"""
CPU = """
read_verilog -sv -DSYNTHESIS cells.v gold.v gate.v
proc
delete -output gold/o:iBus* gold/o:dBus* gold/o:debug* gold/o:storeSource gold/o:_zz_io_debugPc
delete -output gate/o:iBus* gate/o:dBus* gate/o:debug* gate/o:storeSource gate/o:_zz_io_debugPc
delete t:ExMulShift t:ALU t:MUX2_LUT6
flatten gold gate
opt_clean -purge
miter -equiv -flatten gold gate check_cpu
hierarchy -top check_cpu
opt -full
check -assert
sat -verify -prove trigger 0 -show-inputs
"""
LOADER = """
read_verilog -sv cells.v {name}_ram.v {name}_sync_ip.v
chparam -set MEM_BYTES 12292 -set WORD_ADDR_WIDTH 12 -set USER2_SCAN_WIDTH 8 -set BOUNDS_CHECK 0 jtag_user1_word_loader_sync_ip
prep -flatten -top jtag_user1_word_loader_sync_ip
rename jtag_user1_word_loader_sync_ip {name}
design -stash {name}
"""


def verify(base, candidate, work):
    (work / "cells.v").write_text(CELLS)
    for name, folder in (("gold", base), ("gate", candidate)):
        (work / f"{name}.v").write_text(extract_cpu(folder, name))
        for part in ("ram", "sync_ip"):
            shutil.copyfile(folder / "rtl" / f"jtag_user1_word_loader_{part}.v", work / f"{name}_{part}.v")
    rf = "MuraxJtag.v_toplevel_system_cpu_RegFilePlugin_regFile.bin"
    if (base / rf).read_bytes() != (candidate / rf).read_bytes():
        raise ValueError("RF initialization changed")
    shutil.copyfile(base / rf, work / rf)
    # Only internal token wires differ during idle capture. Leave all outputs,
    # including idle WB data, and the state comparison visible.
    gate = LOADER.format(name="gate").replace("rename jtag", """rename -hide w:ram_controller.i_token w:ram_controller.o_wb_dat w:ram_controller.token_address w:ram_controller.token_word_address
rename jtag""")
    loader = LOADER.format(name="gold") + gate + """
design -copy-from gold -as gold gold
design -copy-from gate -as gate gate
equiv_make gold gate equiv
hierarchy -top equiv
equiv_simple -seq 2
equiv_induct -seq 3
equiv_status -assert
"""
    for target, script in (("cpu", CPU), ("loader", loader)):
        path = work / f"{target}.ys"
        path.write_text(script)
        subprocess.run(["yosys", "-s", path.name], cwd=work, check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("candidate", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as temp:
        verify(args.base, args.candidate, Path(temp))
