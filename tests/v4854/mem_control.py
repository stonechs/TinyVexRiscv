"""Check actual decode -> EX -> MEM state against V4.8.53 under arbitrary stalls.

Compare the full retirement word, write permission, load tag, load format
when loading, return bit and machine subtype when returning. The first two
steps fill EX and MEM. Both stages can then independently hold or advance.
"""
from pathlib import Path
import os
import re
import subprocess
import sys
import tempfile

INPUTS = ('decode_INSTRUCTION', 'execute_arbitration_isStuck', 'memory_arbitration_isStuck')
OUTPUTS = ('memory_INSTRUCTION', 'memory_REGFILE_WRITE_VALID', 'memory_MEMORY_ENABLE',
           'memory_ENV_CTRL', 'memory_SUBTYPE')


def prove(reference, candidate):
    suite = Path(os.environ.get('OSS_CAD_SUITE', Path(os.environ['LOCALAPPDATA']) /
                                'Programs/oss-cad-suite/oss-cad-suite'))
    env = os.environ.copy()
    env['PATH'] = os.pathsep.join([str(suite / 'bin'), str(suite / 'lib'), env['PATH']])
    src = """
module check(input clk, input [31:0] instruction, input ex_hold, mem_hold, output bad);
  wire [35:0] old_data, new_data;
  wire [2:0] new_format;
  assign bad = old_data[34:0] != new_data[34:0] ||
               (old_data[33] && new_format != old_data[14:12]) ||
               (old_data[34] && old_data[35] != new_data[35]);
"""
    cpus = []
    commands = ['read_verilog -sv compare.v']
    for module, path in [('old_cpu', reference), ('new_cpu', candidate)]:
        data = module[:3] + '_data'
        keys = INPUTS + OUTPUTS
        ports = ['instruction', 'ex_hold', 'mem_hold', data+'[31:0]']
        ports += [f'{data}[{i}]' for i in range(32, 36)]
        if module == 'new_cpu':
            keys += ('memory_LOAD_FORMAT_OR_CONTROL',)
            ports.append('new_format')
        src += module + ' dut_' + module + '(.io_mainClk(clk),' + ','.join(
            f'.{k}({v})' for k, v in zip(keys, ports)) + ');\n'
        cpu = re.search(r'(?ms)^module VexRiscv\s*\(.*?^endmodule', path.read_text(encoding='utf8'))[0]
        # Disconnect just the three external drivers before lowering RTL.
        # This prevents the signal aliases from reaching upstream logic.
        for signal in INPUTS:
            cpu, n = re.subn(r'(?m)^  assign ' + signal + r' = [^;]+;', '', cpu)
            assert n == 1, signal
        cpus.append(cpu.replace('module VexRiscv', 'module ' + module, 1))
        commands += ['proc ' + module,
                     'expose -input ' + ' '.join(f'{module}/w:{k}' for k in INPUTS),
                     'expose ' + ' '.join(f'{module}/w:{k}' for k in keys[len(INPUTS):])]
    # Keep only the fan-in of the comparison. Unrelated CPU cells include
    # hard macros with no model here. Any undriven input in the surviving
    # logic fails check -assert before SAT runs.
    commands += ['hierarchy -top check', 'proc', 'flatten',
                 'delete t:ExMulShift t:ALU t:LUT4 t:MUX2_LUT5 t:MUX2_LUT6',
                 'opt_clean -purge', 'delete check/* check/w:bad %ci* %d', 'opt_clean -purge',
                 'check -assert', 'sat -verify -seq 5 -set-at 1 ex_hold 0 -set-at 2 mem_hold 0 -prove-skip 2 '
                 '-prove bad 0 -show-inputs -show-outputs check']
    src += 'endmodule\n' + '\n'.join(cpus)
    with tempfile.TemporaryDirectory() as tmp:
        init = 'MuraxJtag.v_toplevel_system_cpu_RegFilePlugin_regFile.bin'
        (Path(tmp) / init).write_bytes((candidate.parent / init).read_bytes())
        (Path(tmp) / 'compare.v').write_text(src, encoding='utf8')
        subprocess.run([suite / 'bin/yosys.exe', '-p', '; '.join(commands)],
                       cwd=tmp, env=env, check=True)


if __name__ == '__main__':
    prove(Path(sys.argv[1]), Path(sys.argv[2]))
