"""Compare the generated RV32C/native decode against a separately built reference."""
import argparse
import os
import shutil
from pathlib import Path
import subprocess
import tempfile


def expose(folder, name):
    text = (folder / "MuraxJtag.v").read_text()
    body = text.split("module VexRiscv (", 1)[1].split("endmodule", 1)[0]
    assert "FazyFetch_base[1]" in body
    body = body.replace("FazyFetch_base[1]", "half")
    return f"""module {name}(input half, output [62:0] result, {body}
    // Compare the fields only at consumers that use them. For 32-bit
    // instructions all RF addresses and all immediate bits must match.
    wire [6:0] op = execute_INSTRUCTION[6:0];
    wire shortOp = execute_SHORT_INST;
    wire useA = !shortOp || (op != 7'h6f && op != 7'h37);
    wire useB = !shortOp || op == 7'h33 || op == 7'h23 || op == 7'h63;
    wire useImmediate = !shortOp || op != 7'h33;
    assign result = {{execute_SHORT_INST, FazyPipeline_mul, FazyPipeline_oddOp, execute_INSTRUCTION,
        execute_BRANCH_CTRL, execute_SHIFT_CTRL, execute_MEMORY_ENABLE, memory_LOAD_DATA,
        execute_REGFILE_WRITE_VALID, execute_MEMORY_STORE,
        useA ? FazyRegFile_first : 5'b0, useB ? FazyRegFile_second : 5'b0,
        (execute_REGFILE_WRITE_VALID || !shortOp) ? lastStageRegFileWrite_payload_address : 5'b0,
        useImmediate ? execute_LOW_IMM : 5'b0}};
    endmodule
    """


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path)
    parser.add_argument("design", type=Path)
    args = parser.parse_args()
    suite = Path(shutil.which('yosys')).parents[1]
    os.environ['PATH'] = os.pathsep.join([str(suite / 'bin'), str(suite / 'lib'), os.environ['PATH']])
    top = """
    module check(input [31:0] banks, input half, output mismatch);
      wire [62:0] a,b;
      reference r(.iBus_rsp_payload_inst(banks), .half(half), .result(a));
      design d(.iBus_rsp_payload_inst(banks), .half(half), .result(b));
      assign mismatch = |(a ^ b);
    endmodule
    """
    with tempfile.TemporaryDirectory(dir=args.design) as path:
        miter = Path(path) / "decode.v"
        miter.write_text(expose(args.reference, "reference") + expose(args.design, "design") + top)
        lib = suite / "share/yosys/gowin/cells_sim.v"
        cmd = (f'read_verilog -defer "{lib.as_posix()}"; read_verilog "{miter.resolve().as_posix()}"; hierarchy -top check; '
               'proc; flatten; opt_clean; opt; check -assert; sat -verify -prove mismatch 0 -show-ports')
        subprocess.run(["yosys", "-p", cmd], cwd=args.design, check=True)
    print("PASS all bank data and both halfword positions")


if __name__ == "__main__":
    main()
