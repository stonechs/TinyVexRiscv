"""Prove the PC adder from the actual correction base sources.

RS1 and the prediction operands are unrestricted. EX PC is word aligned.
Both JALR and PC-relative corrections see an arbitrary 32-bit offset.
"""
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile


def prove(root):
    rtl = (root / "MuraxJtag.v").read_text(encoding="utf8")
    width = int(re.search(r"wire\s+\[(\d+):0\]\s+AreaFetch_sum;", rtl)[1]) + 1
    model = """
module ALU #(parameter ALU_MODE=0)(input I0,I1,I3,CIN,output SUM,COUT);
  // Only the ADD mode used by the PC chain is modeled here.
  generate if (ALU_MODE == 0) begin
    assign {COUT,SUM} = {1'b0,I0} + {1'b0,I1} + CIN;
  end else begin
    unsupported_alu_mode invalid_mode();
  end endgenerate
endmodule
module LUT4 #(parameter [15:0] INIT=0)(input I0,I1,I2,I3,output F);
  assign F=INIT[{I3,I2,I1,I0}];
endmodule
module MUX2_LUT5(input I0,I1,S0,output O);
  assign O=S0 ? I1 : I0;
endmodule
module MUX2_LUT6(input I0,I1,S0,output O);
  assign O=S0 ? I1 : I0;
endmodule
module check(input [W-1:0] pb, input [31:0] pd,rs1,pc,cd, input indirect,sel, output bad);
  wire [W-1:0] got;
  VexRiscv u(.AreaFetch_predictedBase(pb),.AreaFetch_delta(pd),
    .execute_RS1(rs1),.execute_PC({pc[31:2],2'b00}),.AreaFetch_indirect(indirect),.AreaFetch_offset(cd),.AreaFetch_redirect(sel),
    .AreaFetch_sum(got));
  wire [31:0] cb = indirect ? rs1 : {pc[31:2],2'b00};
  wire [W-1:0] expected = (sel ? cb + cd : pb + pd) & 32'hfffffffc;
  assign bad = got != expected;
endmodule
""".replace("[W-1:0]", f"[{width-1}:0]")
    suite = Path(os.environ.get("OSS_CAD_SUITE", Path(os.environ["LOCALAPPDATA"]) /
                                "Programs/oss-cad-suite/oss-cad-suite"))
    env = os.environ.copy()
    env["PATH"] = os.pathsep.join([str(suite / "bin"), str(suite / "lib"), env["PATH"]])
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "compare.v"
        src.write_text(model, encoding="utf8")
        cmd = (f'read_verilog -sv MuraxJtag.v "{src.as_posix()}"; proc VexRiscv; '
               'expose -input VexRiscv/w:AreaFetch_predictedBase VexRiscv/w:AreaFetch_delta '
               'VexRiscv/w:execute_RS1 VexRiscv/w:execute_PC VexRiscv/w:AreaFetch_indirect VexRiscv/w:AreaFetch_offset VexRiscv/w:AreaFetch_redirect; '
               'expose VexRiscv/w:AreaFetch_sum; hierarchy -top check; proc; flatten; opt_clean -purge; '
               'check -assert; sat -verify -prove bad 0 -show-inputs -show-outputs check')
        subprocess.run([suite / "bin/yosys.exe", "-p", cmd], env=env, cwd=root, check=True)
    print(f"PASS {width}-bit PC addition and alignment")


if __name__ == "__main__":
    prove(Path(sys.argv[1]).resolve())
