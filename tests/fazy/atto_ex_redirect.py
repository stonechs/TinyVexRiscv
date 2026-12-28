"""Prove default Atto PC, redirect, arithmetic and bus address logic."""
import argparse
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from atto_v700_equiv import CELLS, extract_cpu


# Mode 2 implements the PC and address carry chain. Resolve parameters before flattening
# so all explicit LUT4 instances use their individual truth tables.
ADDSUB = """
module MUX2_LUT6(input I0,I1,S0,output O);
  assign O=S0?I1:I0;
endmodule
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
  // PREDICATE_CHECKS
  assign bad = bad_pc || bad_math || srcEx && !srcRedirect && (srcPc[1:0]==0) && !srcPc[31:13] &&
    (eqbr || relbr || jal || jr) &&
    ((execute_EX_TARGET != early) || (execute_BRANCH_COND_RESULT != pending) ||
     (iBus_cmd_valid != issue) || (execute_BRANCH_DO != retry_ex) ||
     (issue && (iBus_cmd_payload_pc != (target & 32'h1ffc))) ||
     (!early && !relbr && (link_result != link)));
"""

# Check the real pins going into the registered macro. For these operations
# the factor must be exactly +1 or -1, so no general multiplier is needed.
DSP_PINS = """
  wire [17:0] mult;
  wire [35:0] rhs;
  wire [53:0] lhs;
  wire [32:0] arithmetic = mult[17] ? lhs[32:0]-rhs[32:0] : lhs[32:0]+rhs[32:0];
"""

DSP_CHECK = """
  wire pending = relbr || taken;
  wire retry_ex = relbr || retry;
  wire [31:0] link_result = arithmetic[31:0];
  // Every reachable factor is in [-32768,65535] and the top nibble of
  // B is sign or zero extension. Test every signed 49-bit product as
  // an independent input to the biased adder, including both extremes.
  wire [53:0] guarded_sum = lhs + {{5{prod[48]}}, prod};
  wire bad_tag = mult[17] != mult[16] || (mult[17] && !mult[15]) ||
                 (|rhs[35:32] && !(&rhs[35:32])) ||
                 lhs[52:49] != 4'b1000 || guarded_sum[53] != execute_IS_SLT;
  wire [31:0] offS = {{20{i[31]}},i[31:25],i[11:7]};
  wire load = i[6:0]==7'h03 && (i[14:12]<=2 || i[14:12]==4 || i[14:12]==5);
  wire store = i[6:0]==7'h23 && i[14:12]<=2;
  wire regop = i[6:0]==7'h33 && (i[31:25]==0 || (i[31:25]==32 && !i[14:12]));
  wire add = (regop || i[6:0]==7'h13) && !i[14:12];
  wire slt = (regop || i[6:0]==7'h13) && i[14:13]==1;
  wire [31:0] second = regop ? srcRs2 : offI;
  wire [31:0] addr = srcRs1 + (store ? offS : offI);
  wire minus = slt || relbr || (add && regop && i[30]);
  wire utype = i[6:0]==7'h17 || i[6:0]==7'h37;
  wire [31:0] upper = {i[31:12],12'b0} + (i[5] ? 0 : srcPc);
  wire bad_math = bad_tag || srcEx && !srcRedirect && !srcBeat && !srcPc[1:0] && !srcPc[31:13] &&
    (((add || slt || relbr || load || utype || ((jal || jr) && !early)) &&
       mult != (minus ? 18'h3ffff : 18'd1)) ||
     (add && arithmetic[31:0] != (minus ? srcRs1-second : srcRs1+second)) ||
     ((slt || add || load || utype || relbr || jal || jr) && execute_IS_SLT != slt) ||
     (slt && arithmetic[32] != (i[12] ? srcRs1<second : $signed(srcRs1)<$signed(second))) ||
     (utype && arithmetic[31:0] != upper) ||
     ((load || store) && execute_SRC_ADD != addr) ||
     (load && arithmetic[31:0] != addr) ||
     (relbr && memory_FazyBranch_allow != taken));
"""


def expose_dsp(build, rtl):
    text = (build / "MuraxJtag.v").read_text()
    unit = text[text.index("module ExMulShift ("):].split("endmodule", 1)[0]
    unit = unit.replace("module ExMulShift (", """module ExMulShift (
      output [17:0] pin_a, output [35:0] pin_b, output [53:0] pin_c, input [53:0] prev,""")
    unit, n = re.subn(r"  MULTALU36X18 #.*?\n  \);", """
      assign pin_a = unit_A;
      assign pin_b = unit_B;
      assign pin_c = unit_C;
      assign unit_DOUT = prev;""", unit, flags=re.S)
    if n != 1:
        raise ValueError("Unexpected registered DSP instance")
    rtl = rtl.replace("module cpu (", "module cpu (input [53:0] prev, input [48:0] prod,")
    inst = "  ExMulShift execute_FazyMul_unit ("
    rtl = rtl.replace(inst, DSP_PINS + inst + ".prev(prev), .pin_a(mult), .pin_b(rhs), .pin_c(lhs),")
    return rtl, unit + "endmodule"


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
delete t:ExMulShift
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
    checks = """
  wire pending = taken;
  wire retry_ex = retry;
  wire [31:0] link_result = execute_SRC_ADD_SUB;
  wire bad_math = 1'b0;
"""
    script, unit = SCRIPT, ""
    if "execute_FazyMul_unit_less" in rtl:
        rtl, unit = expose_dsp(build, rtl)
        # The held opcode selects the registered comparison in MEM.
        cuts["execute_SRC_LESS"] = "arithmetic[32]"
        checks = DSP_CHECK
        if "execute_SAVED_IMM" in rtl:
            # Model the instruction field captured in the preceding Decode.
            # Leave the rest of the previous result unconstrained. Check the
            # new Decode input independently of the held EX instruction.
            cuts["FazyPipeline_di"] = "decode_INSTRUCTION"
            rtl = re.sub(r"  assign FazyPipeline_saved = .*?;", lambda m: m[0].replace("FazyPipeline_di", "srcInst"), rtl)
            rtl = rtl.replace(".prev(prev)", ".prev({prev[53],srcInst[19:17],prev[49:48],srcInst[16:15],srcInst[31],srcInst[29:26],srcInst[24:20],prev[35:0]})")
            checks = checks.replace("lhs[52:49] != 4'b1000 || guarded_sum[53] != execute_IS_SLT;", """
                 lhs[49]==lhs[48] || guarded_sum[53:50] != lhs[53:50] ||
                 guarded_sum[53] != (!srcEx || execute_IS_SLT);
  wire [53:0] ext = {{18{rhs[35]}},rhs};
  wire [53:0] result = lhs + (mult[17] ? -ext : mult[0] ? ext : 54'd0);
  wire [14:0] payload = {decode_INSTRUCTION[19:15],decode_INSTRUCTION[31],decode_INSTRUCTION[29:26],decode_INSTRUCTION[24:20]};
  wire bad_capture = !srcEx && (mult>1 || result[48] || {result[52:50],result[47:36]} != payload);
  wire bad_retry = srcEx && (eqbr || relbr || jal || jr) &&
                   ((mult!=1 && mult!=18'h3ffff) || result[45:36] != {i[31],i[29:26],i[24:20]});
  // In feedback mode every upper lane must replicate the previous
  // product sign, independently of the new Decode word.
  wire bad_extend = srcEx && execute_USE_LOGIC && lhs[48:32] != {17{prev[48]}};
  wire bad_fields = execute_INSTRUCTION[31:7] != i[31:7];
  wire logic_reg = i[6:0]==7'h33 && i[31:25]==0;
  wire [31:0] logic_b = logic_reg ? srcRs2 : offI;
  wire [31:0] logic_result = (i[14:12]==4) ? (srcRs1 ^ logic_b) :
                             (i[14:12]==6) ? (srcRs1 | logic_b) : (srcRs1 & logic_b);
  wire bad_logic = srcEx && !srcRedirect && !srcBeat && (logic_reg || i[6:0]==7'h13) &&
                   i[14] && (i[13] || !i[12]) &&
                   (!execute_USE_LOGIC || execute_IS_SLT || mult!=1 || rhs[31:0]!=logic_result);
""").replace("bad_tag ||", "bad_tag || bad_capture || bad_retry || bad_fields || bad_extend || bad_logic ||")
            if "execute_LOAD_LANE" in rtl:
                # Check the registered lane tap and the new column decoder
                # against independent references for every shift amount.
                checks = checks.replace("  wire bad_math =", """
  wire shift_op = (i[6:0]==7'h33 || i[6:0]==7'h13) && i[13:12]==2'b01 &&
                  (i[31:25]==0 || (i[14] && i[31:25]==7'h20));
  wire [4:0] shamt_ref = i[5] ? srcRs2[4:0] : i[24:20];
  wire [4:0] index_ref = i[14] ? -shamt_ref : shamt_ref;
  wire [15:0] factor_ref = 16'd1 << index_ref[3:0];
  wire bad_shift = srcEx && !srcRedirect && !srcBeat && shift_op &&
                   (mult!={2'b00,factor_ref} || rhs[31:0]!=srcRs1 || !execute_USE_LOGIC);
  wire bad_lane = memory_MEMORY_ADDRESS_LOW != prev[1:0];
  // Check the addend pins even when a comparison hides operand errors.
  // The low halfword contributes only bit 12 of the U immediate on C.
  wire linked = (jal || jr) && !early;
  wire check_addend = srcEx && !srcRedirect && !srcBeat &&
                      (linked || add || slt || relbr || load || utype);
  wire [13:0] addend_ref = linked ? 14'd1 : utype ? {3'b0,i[12],10'b0} : srcRs1[15:2];
  wire bad_addend = check_addend && (execute_USE_LOGIC || lhs[15:2] != addend_ref);
  wire bad_math = bad_addend || bad_lane || bad_shift ||""")
        # Any old multiplier/window state may be present in the feedback
        # path. Cut its FF outputs without constraining the values.
        script = (SCRIPT.replace("delete t:ExMulShift", "")
                  .replace("check -assert", "cutpoint t:$*dff*\nopt_clean\ncheck -assert"))
    for name, expr in cuts.items():
        rtl, n = re.subn(rf"  assign {name} = .*?;", f"  assign {name} = {expr};", rtl)
        if n != 1:
            raise ValueError(f"Unexpected driver for {name}")
    reference = REFERENCE.replace("// PREDICATE_CHECKS", checks)
    (work / "check.v").write_text(rtl.replace("endmodule", pc_check + reference + "endmodule") + "\n" + unit)
    (work / "cells.v").write_text(CELLS + ADDSUB)
    (work / "check.ys").write_text(script)
    subprocess.run(["yosys", "-s", "check.ys"], cwd=work, check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("build", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as temp:
        verify(args.build, Path(temp))
