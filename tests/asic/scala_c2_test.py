"""Check Scala C2 on the unprocessed, PC13 compressed build."""
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'script/fpga'))
from auto_decode import run
from care_ports import line
from rtl_ab import module
from rtl_c import solve


def verify(src, reference=None):
    gold=src.read_text()
    # Distinguish implementation from functional equivalence. The previous
    # native decoder would also pass the OP-class behavioral checks.
    if 'FazyPipeline_op' not in line(gold,'FazyPipeline_oddOp'):
        raise ValueError('Expected shared OP decoder')
    for key in ('FazyPipeline_oddOp','FazyPipeline_unsupported'):
        expr=line(gold,key)
        if 'FazyPipeline_di[' not in expr or 'execute_NATIVE' in expr:
            raise ValueError('Expected expanded instruction at '+key)
    out=Path(tempfile.mkdtemp(prefix='verify_c2_',dir=src.parent))
    cpu=module(gold).replace('module raw(', 'module raw(output odd,output mul,')
    cpu=cpu.replace('endmodule','assign odd=FazyPipeline_oddOp; assign mul=FazyPipeline_mul; endmodule')
    check="""
module check(input [31:0] banks,input half,output bad);
  wire [31:0] word=half ? {banks[15:0],banks[31:16]} : banks;
  wire odd,mul;
  raw dut(.banks(banks),.pc({11'b0,half,1'b0}),.odd(odd),.mul(mul));
  // The reduced RV32 decoder also matches 0x1b (RV64 OP-IMM-32).
  // Preserve that existing out-of-profile alias explicitly in this check.
  wire group=word[6:0]==7'h33 || word[6:0]==7'h1b;
  wire zmmul=group && word[31:25]==7'b1 && !word[14];
  assign bad=(odd!=(group && word[25])) || (mul!=zmmul);
endmodule
"""
    (out/'check.v').write_text(cpu+check)
    run(out,'decode','read_verilog -defer +/gowin/cells_sim.v; read_verilog check.v; '
        'hierarchy -check -top check; proc; flatten; opt; clean; check -assert; '
        'sat -verify -prove bad 0 -show banks,half,word,odd,mul')
    print('PASS Scala OP, MUL family, excluded DIV/REM and compressed instructions')
    if reference:
        solve(reference.read_text(),gold,out)
        print('PASS architectural comparison against',reference)


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Run with assertions enabled')
    verify(*map(Path,sys.argv[1:]))
