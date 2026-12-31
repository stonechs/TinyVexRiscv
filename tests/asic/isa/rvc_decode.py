"""Compare the generated RV32C/native decode against a separately built reference."""
import argparse
import os
import shutil
from pathlib import Path
import re
import subprocess
import tempfile


def expose(folder, name):
    text = (folder / "MuraxJtag.v").read_text()
    body = text.split("module VexRiscv (", 1)[1].split("endmodule", 1)[0]
    assert "FazyFetch_base[1]" in body
    body = body.replace("FazyFetch_base[1]", "half")
    return f"""module {name}(input half, output [34:0] result, {body}
    assign result = {{execute_SHORT_INST, FazyPipeline_mul, FazyPipeline_oddOp, execute_INSTRUCTION}};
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
      wire [34:0] a,b;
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
