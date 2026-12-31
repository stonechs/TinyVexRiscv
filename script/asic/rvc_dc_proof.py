"""Compare two generated RF25 decoders over arbitrary bank data and halfword selection."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess

from rvc_care import env


def module(d, name):
    body = (d/'MuraxJtag.v').read_text().split('module VexRiscv (', 1)[1].split('endmodule', 1)[0]
    body = body.replace('FazyFetch_base[1]', 'half')
    return 'module '+name+'(input half,output [31:0] inst,output [95:0] control, '+body+"""
    assign inst=execute_INSTRUCTION;
    assign control={execute_SHORT_INST, FazyPipeline_mul, FazyPipeline_oddOp, decode_IS_EBREAK,
        execute_BRANCH_CTRL,execute_SHIFT_CTRL,execute_MEMORY_ENABLE,memory_LOAD_DATA,
        execute_REGFILE_WRITE_VALID,execute_MEMORY_STORE,execute_SRC1_CTRL,execute_SRC2_CTRL,
        execute_SRC2_FORCE_ZERO,execute_SRC_USE_SUB_LESS,
        execute_FazyAlu_hi,execute_FazyAlu_lo,execute_FazySrc_regOperand,execute_FazySrc_indirect,
        memory_FazyDBus_slt,execute_FazyAlu_logicGroup,
        (execute_BRANCH_CTRL == BranchCtrlEnum_JAL || execute_BRANCH_CTRL == BranchCtrlEnum_B) ? execute_PC_OFFSET : 13'b0,
        FazyRegFile_second,execute_LOW_IMM,lastStageRegFileWrite_payload_address,
        inst[6:0]==7'h6f ? 5'b0 : FazyRegFile_first};
    endmodule
    """


def yosys(out, cmd, log):
    lib = Path(shutil.which('yosys')).parents[1]/'share/yosys/gowin/cells_sim.v'
    with (out/log).open('w') as f:
        subprocess.run(['yosys', '-p', f'read_verilog -defer "{lib.as_posix()}"; '+cmd],
                       cwd=out, env=env(), stdout=f, stderr=subprocess.STDOUT, check=True)


def prove(base, out, strict=False):
    m = module(base,'gold')+module(out,'candidate')+"""
    module check(input [31:0] banks,input half,output bad);
    wire [31:0] a,b;wire [95:0] x,y;
    gold ref0(.iBus_rsp_payload_inst(banks),.half(half),.inst(a),.control(x));
    candidate dut(.iBus_rsp_payload_inst(banks),.half(half),.inst(b),.control(y));
    wire [15:0] first=half ? banks[31:16] : banks[15:0];
    wire shift=a[6:0]==7'h13 && (a[14:12]==1 || a[14:12]==5);
    wire [31:0] mask= first[1:0]==3 ? 32'hffffffff :
       a[6:0]==7'h6f ? 32'hfff01fff :
       (a[6:0]==7'h33 || shift) ? 32'h43ffffff : 32'hffffffff;
    assign bad= |((a^b)&mask) || x!=y;
    endmodule
    """
    if strict:
        m = m.replace('((a^b)&mask)', '(a^b)')
    (out/'miter.v').write_text(m)
    cmd = ('read_verilog miter.v; hierarchy -top check; proc; flatten; opt; '
           'check -assert; sat -verify -prove bad 0 -show-ports')
    yosys(out, cmd, 'sat.log')
    assert 'SUCCESS' in (out/'sat.log').read_text()


def map_fields(out):
    # Same semantic ports for every design. These are not the routed 60 net cut.
    (out/'fields.v').write_text(module(out, 'fields'))
    cmd = ('read_verilog fields.v; hierarchy -top fields; proc; flatten; '
           'delete -output fields/o:* fields/o:inst fields/o:control %u %d; '
           'opt; clean; check -assert; synth -top fields -lut 4; write_json fields.json')
    yosys(out, cmd, 'fields.log')
    cells = json.loads((out/'fields.json').read_text())['modules']['fields']['cells']
    assert all(c['type'] in ('$lut', '$scopeinfo') for c in cells.values())
    return sum(c['type'] == '$lut' for c in cells.values())


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('base', type=Path)
    p.add_argument('design', type=Path)
    p.add_argument('--strict', action='store_true')
    args = p.parse_args()
    prove(args.base, args.design, args.strict)
    print('PASS, semantic output LUT4', map_fields(args.design))
