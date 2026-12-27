"""Compare both generated load formatters for every input, including unused lanes."""
from pathlib import Path
import os
import re
import subprocess
import sys
import tempfile

INPUTS = ('memory_MEMORY_READ_DATA', 'memory_MEMORY_ADDRESS_LOW',
          'memory_INSTRUCTION', 'memory_MEMORY_ENABLE', 'memory_REGFILE_WRITE_DATA')
OUTPUTS = ('AreaHazard_forward', 'memory_FILL', 'memory_SIGN')


def prove(reference, candidate):
    suite = Path(os.environ.get('OSS_CAD_SUITE', Path(os.environ['LOCALAPPDATA']) /
                                'Programs/oss-cad-suite/oss-cad-suite'))
    env = os.environ.copy()
    env['PATH'] = os.pathsep.join([str(suite / 'bin'), str(suite / 'lib'), env['PATH']])
    src = """
module LUT4 #(parameter [15:0] INIT=0)(input I0,I1,I2,I3,output F);
  assign F=INIT[{I3,I2,I1,I0}];
endmodule
module MUX2_LUT5(input I0,I1,S0,output O);
  assign O=S0 ? I1 : I0;
endmodule
module MUX2_LUT6(input I0,I1,S0,output O);
  assign O=S0 ? I1 : I0;
endmodule
module check(input [31:0] raw, ins, ordinary, input [1:0] lane, input load, output bad);
  wire [33:0] old_data, new_data;
  assign bad = old_data != new_data;
"""
    cpus = []
    commands = ['read_verilog -sv compare.v']
    for module, path in [('old_cpu', reference), ('new_cpu', candidate)]:
        data = module[:3] + '_data'
        # Only the formatter's input changed. mem_control.py proves the
        # new EX/MEM register feeds funct3 for every accepted load.
        inputs = list(INPUTS)
        fmt = 'ins'
        if module == 'new_cpu':
            inputs[2] = 'memory_LOAD_FORMAT_OR_CONTROL'
            fmt = 'ins[14:12]'
        ports = zip(tuple(inputs) + OUTPUTS, ('raw', 'lane', fmt, 'load', 'ordinary',
                                       data+'[31:0]', data+'[32]', data+'[33]'))
        src += module + ' dut_' + module + '(' + ','.join(f'.{k}({v})' for k,v in ports) + ');\n'
        cpu = re.search(r'(?ms)^module VexRiscv\s*\(.*?^endmodule', path.read_text(encoding='utf8'))[0]
        cpus.append(cpu.replace('module VexRiscv', 'module ' + module, 1))
        commands += ['proc ' + module,
                     'expose -input ' + ' '.join(f'{module}/w:{k}' for k in inputs),
                     'expose ' + ' '.join(f'{module}/w:{k}' for k in OUTPUTS)]
    # Keep only the fan-in of the comparison. Unrelated CPU cells include
    # hard macros with no model here. Any undriven input in the surviving
    # logic fails check -assert before SAT runs.
    commands += ['hierarchy -top check', 'proc', 'flatten',
                 'delete check/* check/w:bad %ci* %d', 'opt_clean -purge',
                 'check -assert', 'sat -verify -prove bad 0 -show-inputs -show-outputs check']
    src += 'endmodule\n' + '\n'.join(cpus)
    with tempfile.TemporaryDirectory() as tmp:
        init = 'MuraxJtag.v_toplevel_system_cpu_RegFilePlugin_regFile.bin'
        (Path(tmp) / init).write_bytes((candidate.parent / init).read_bytes())
        (Path(tmp) / 'compare.v').write_text(src, encoding='utf8')
        subprocess.run([suite / 'bin/yosys.exe', '-p', '; '.join(commands)],
                       cwd=tmp, env=env, check=True)


if __name__ == '__main__':
    prove(Path(sys.argv[1]), Path(sys.argv[2]))
