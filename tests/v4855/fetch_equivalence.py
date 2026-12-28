"""Compare the complete combinational PC calculation to V4.8.54.

Expose the same instruction, PC, prediction state, RAS and CSR inputs on
both CPUs. All redirect combinations and forwarded RS1 bits are symbolic.
PCs are word aligned on this RV32 board. The trap payload is unrestricted.
"""
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile


def prove(reference, candidate):
    suite = Path(os.environ.get('OSS_CAD_SUITE', Path(os.environ['LOCALAPPDATA']) /
                                'Programs/oss-cad-suite/oss-cad-suite'))
    env = os.environ.copy()
    env['PATH'] = os.pathsep.join([str(suite / 'bin'), str(suite / 'lib'), env['PATH']])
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
module check(input [31:0] di, ei, rs1, trap_pc, input [10:0] dec, ex, ras,
             input valid, inc, redirect, trap, ret, input [1:0] ctrl, output bad);
  wire [12:0] old_pc, new_pc;
  assign bad = old_pc != new_pc;
"""
    commands = ['read_verilog -sv compare.v']
    cpus = []
    for name, path in [('old_cpu', reference), ('new_cpu', candidate)]:
        rtl = path.read_text(encoding='utf8')
        cpu = re.search(r'(?ms)^module VexRiscv\s*\(.*?^endmodule', rtl)[0]
        inputs = {
            'decode_INSTRUCTION': 'di', 'execute_INSTRUCTION': 'ei',
            'execute_RS1': 'rs1', 'execute_PC': "{19'b0,ex,2'b0}",
            'decode_PC': "{19'b0,dec,2'b0}", 'decode_arbitration_isValid': 'valid',
            'AreaFetch_fetchPc_inc': 'inc', 'AreaBranch_jumpInterface_valid': 'redirect',
            'AreaCsr_jumpInterface_valid': 'trap', 'AreaCsr_jumpInterface_payload': 'trap_pc',
            'decode_BRANCH_CTRL': 'ctrl', '_zz_AreaFetch_decodePrediction_cmd_hadBranch': 'ret',
            '_zz_AreaFetch_rasOrTrap': "{ras,2'b0}"
        }
        # Cut wire aliases before lowering the logic so the input
        # boundaries cannot be optimized into their upstream drivers.
        for key in inputs:
            cpu = re.sub(r'(?m)^  assign ' + key + r' = [^;]+;', '', cpu)
        model += name + ' u_' + name + '(' + ','.join(f'.{k}({v})' for k,v in inputs.items())
        model += f',.AreaFetch_sum({name[:3]}_pc));\n'
        cpus.append(cpu.replace('module VexRiscv', 'module ' + name, 1))
        commands += ['proc ' + name, 'expose -input ' + ' '.join(f'{name}/w:{k}' for k in inputs),
                     'expose ' + name + '/w:AreaFetch_sum']
    commands += ['hierarchy -top check', 'proc', 'flatten', 'delete t:ExMulShift t:ALU',
                 'opt_clean -purge', 'delete check/* check/w:bad %ci* %d', 'opt_clean -purge',
                 'check -assert', 'sat -verify -prove bad 0 -show-inputs -show-outputs check']
    with tempfile.TemporaryDirectory() as tmp:
        init = 'MuraxJtag.v_toplevel_system_cpu_RegFilePlugin_regFile.bin'
        (Path(tmp) / init).write_bytes((candidate.parent / init).read_bytes())
        (Path(tmp) / 'compare.v').write_text(model + 'endmodule\n' + '\n'.join(cpus), encoding='utf8')
        subprocess.run([suite / 'bin/yosys.exe', '-p', '; '.join(commands)],
                       cwd=tmp, env=env, check=True)


if __name__ == '__main__':
    prove(Path(sys.argv[1]), Path(sys.argv[2]))
