"""Prove default Atto PC reconstruction, fetch, EX selection, link and retry logic."""
import argparse
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from atto_v700_equiv import CELLS, extract_cpu


# Mode 2 is the 32-bit CPU carry chain. Resolve parameters before flattening
# so all explicit LUT4 instances use their individual truth tables.
ADDSUB = """
module ALU #(parameter ALU_MODE=2)(input I0,I1,I3,CIN,output SUM,COUT);
  wire s = I0 ^ I1 ^ !I3;
  assign SUM = s ^ CIN;
  assign COUT = s ? CIN : I0;
endmodule
"""

REFERENCE = """
  wire [31:0] i = srcInst;
  wire [31:0] offB = {{19{i[31]}},i[31],i[7],i[30:25],i[11:8],1'b0};
  wire [31:0] offJ = {{11{i[31]}},i[31],i[19:12],i[20],i[30:21],1'b0};
  wire [31:0] offI = {{20{i[31]}},i[31:20]};
  wire eqbr = i[6:0]==7'h63 && i[14:13]==0;
  wire relbr = i[6:0]==7'h63 && i[14];
  wire jal = i[6:0]==7'h6f;
  wire jr = i[6:0]==7'h67 && !i[14:12];
  wire early = eqbr || ((jal || jr) && !i[11:7]);
  wire taken = eqbr ? ((srcRs1==srcRs2) ^ i[12]) :
               relbr ? ((i[13] ? (srcRs1<srcRs2) : ($signed(srcRs1)<$signed(srcRs2))) ^ i[12]) : 1'b1;
  wire [31:0] target = jr ? srcRs1+offI : srcPc+(jal ? offJ : offB);
  wire [31:0] link = srcPc+4;
  wire issue = early && taken;
  wire retry = taken && !(issue && iBus_cmd_ready);
  assign bad = bad_pc || srcEx && !srcRedirect && (srcPc[1:0]==0) && !srcPc[31:13] &&
    (eqbr || relbr || jal || jr) &&
    ((execute_EX_TARGET != early) || (execute_BRANCH_COND_RESULT != taken) ||
     (iBus_cmd_valid != issue) || (execute_BRANCH_DO != retry) ||
     (issue && (iBus_cmd_payload_pc != (target & 32'h1ffc))) ||
     (!early && !relbr && (execute_SRC_ADD_SUB != link)));
"""

SHARED_PC = """
  wire [8:0] word_pc = srcDecPc[10:2] - ((srcEx || execute_REDIRECT) ? 9'd1 : 9'd0);
  wire [10:0] fetch_pc = srcDecPc[12:2] + srcInc;
  wire bad_pc = (FazyPipeline_current[10:2] != word_pc) ||
                (!srcEx && !execute_REDIRECT && execute_SRC_ADD_SUB[12:2] != fetch_pc);
"""

SCRIPT = """
read_verilog -sv -DSYNTHESIS cells.v check.v
hierarchy -top cpu
proc
delete -output cpu/o:iBus* cpu/o:dBus* cpu/o:debug* cpu/o:storeSource cpu/o:_zz_io_debugPc
delete -output cpu/o:instr cpu/o:a cpu/o:b cpu/o:logicBits cpu/o:factor cpu/o:amount cpu/o:ctrl
delete t:ExMulShift t:MUX2_LUT6
flatten cpu
hierarchy -top cpu
opt -full
check -assert
sat -verify -prove bad 0 -show-inputs
"""


def verify(build, work):
    rf = "MuraxJtag.v_toplevel_system_cpu_RegFilePlugin_regFile.bin"
    shutil.copyfile(build / rf, work / rf)
    rtl = extract_cpu(build, "cpu")
    rtl = rtl.replace("module cpu (", "module cpu (output bad,")
    # A firing EX instruction holds Decode. The fetcher is running, and
    # iBus_cmd_ready remains unconstrained. Jumps read rs1 on port two.
    cuts = {
        "execute_RS1": "srcInst[2] ? 32'b0 : srcRs1",
        "execute_RS2": "srcInst[2] ? srcRs1 : srcRs2",
        "execute_arbitration_isFiring": "srcEx",
        "FazyFetch_fetchPc_output_valid": "1'b1",
        "FazyFetch_iBusRsp_output_ready": "1'b0",
    }
    pc_check = "  wire bad_pc = 1'b0;\n"
    if "FazyPipeline_previous" in rtl:
        # EX targets use the independent PC input. In the fetch slot keep
        # the real B operand, including the low word address reconstruction.
        cuts["execute_PC"] = "srcEx ? srcPc : {srcPc[31:11], FazyPipeline_current[10:0]}"
        pc_check = SHARED_PC
    for name, expr in cuts.items():
        rtl, n = re.subn(rf"  assign {name} = .*?;", f"  assign {name} = {expr};", rtl)
        if n != 1:
            raise ValueError(f"Unexpected driver for {name}")
    (work / "check.v").write_text(rtl.replace("endmodule", pc_check + REFERENCE + "endmodule"))
    (work / "cells.v").write_text(CELLS + ADDSUB)
    (work / "check.ys").write_text(SCRIPT)
    subprocess.run(["yosys", "-s", "check.ys"], cwd=work, check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("build", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as temp:
        verify(args.build, Path(temp))
