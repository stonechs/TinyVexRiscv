"""Check the default Atto load writeback and DSP RHS muxes for arbitrary inputs."""
import argparse
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from atto_ex_redirect import ADDSUB, CELLS


# Keep the generated selectors intact. Drive the data and controls independently
# of the pipeline, including combinations that the decoder normally excludes.
INPUTS = {
    "memory_MEMORY_READ_DATA": "data",
    "memory_REGFILE_WRITE_DATA": "result",
    "memory_INSTRUCTION": "insn",
    "memory_MEMORY_ADDRESS_LOW": "lane",
    "memory_MEMORY_ENABLE": "load",
    "execute_LOGIC_DATA": "logicdata",
    "execute_INSTRUCTION": "inst",
    "execute_SRC2": "reg2",
    "execute_USE_LOGIC": "bitop",
    "execute_USE_UPPER": "upper",
}

PORTS = """
module cpu (
  input [31:0] data, result, insn, reg2, logicdata, inst,
  input [1:0] lane, input load, bitop, upper, output bad,
"""

REFERENCE = """
  wire [7:0] low = data >> (8 * lane);
  wire [7:0] high = lane == 2 ? data[31:24] : data[15:8];
  wire [31:0] expected = !load ? result :
      {insn[13] ? data[31:16] : result[31:16], insn[13:12] == 0 ? result[15:8] : high, low};
  wire [31:0] rhs = bitop ? logicdata : upper ? inst : reg2;
  assign bad = (memory_FazyDBus_writeData != expected) ||
               (execute_FazyMul_unit_rhs != {rhs[31:13], reg2[12:0]});
endmodule
"""

SCRIPT = """
read_verilog -sv -DSYNTHESIS cpu.v
hierarchy -top cpu
proc
delete -output cpu/o:iBus* cpu/o:dBus* cpu/o:debug* cpu/o:storeSource cpu/o:_zz_io_debugPc
delete t:ExMulShift
flatten cpu
hierarchy -top cpu
opt -full
check -assert
sat -verify -prove bad 0 -show-inputs
"""


def verify(build, work):
    source = (build / "MuraxJtag.v").read_text()
    cpu = source.split("module VexRiscv (", 1)[1].split("endmodule", 1)[0]
    for signal, value in INPUTS.items():
        cpu, count = re.subn(rf"  assign {signal} = .*?;", f"  assign {signal} = {value};", cpu)
        if count != 1:
            raise ValueError(f"Unexpected driver for {signal}")
    rf = "MuraxJtag.v_toplevel_system_cpu_RegFilePlugin_regFile.bin"
    shutil.copyfile(build / rf, work / rf)
    (work / "cpu.v").write_text(CELLS + ADDSUB + PORTS + cpu + REFERENCE)
    (work / "mux.ys").write_text(SCRIPT)
    subprocess.run(["yosys", "-s", "mux.ys"], cwd=work, check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("build", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as temp:
        verify(args.build, Path(temp))
