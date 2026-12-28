"""Check the actual decode to EX registers and control outputs against V4.8.51.

Accept one arbitrary instruction, then either stall EX or advance with an
independent instruction. Compare both cycles, including all opcode patterns.
"""
from pathlib import Path
import os
import re
import subprocess
import sys
import tempfile

INPUTS = ('decode_INSTRUCTION', 'execute_arbitration_isStuck',
          'execute_arbitration_isFiring', 'execute_AreaMul_amount')
OUTPUTS = ('execute_REGFILE_WRITE_VALID', 'execute_AreaAlu_codeLo',
           'execute_AreaAlu_codeHi', 'execute_USE_LOGIC', 'execute_IS_SLT',
           'execute_AreaBranch_push', 'execute_AreaBranch_decRet',
           'execute_AreaMul_zeroShift', 'execute_SHIFT_CTRL', 'execute_AreaMul_index',
           'execute_MEMORY_ENABLE', 'execute_IS_CSR', 'execute_ENV_CTRL')


def prove(reference, candidate):
    suite = Path(os.environ.get('OSS_CAD_SUITE', Path(os.environ['LOCALAPPDATA']) /
                                'Programs/oss-cad-suite/oss-cad-suite'))
    env = os.environ.copy()
    env['PATH'] = os.pathsep.join([str(suite / 'bin'), str(suite / 'lib'), env['PATH']])
    src = """
module check(input clk, input [31:0] instruction, input stall, fire,
             input [4:0] amount, output bad);
  wire [17:0] old_data, new_data;
"""
    if 'execute_AreaMul_unit_live' in candidate.read_text(encoding='utf8'):
        # The new two-bit LUT function is an encoding, not an architectural
        # output. Compare the other 16 bits and independently predict both
        # function bits from the held instruction and reference controls.
        src += """
  reg [31:0] ex;
  always @(posedge clk) if (!stall) ex <= instruction;
  wire mul = (ex & 32'h02000074) == 32'h02000030;
  wire shift = |old_data[9:8];
  wire csr = old_data[16];
  wire bitop = !(mul || shift || csr) && ex[4] && !ex[2] && ex[14] && (ex[13] || !ex[12]);
  wire branch = ((ex & 32'h58) == 32'h40) && !(ex[6] && ex[3]) &&
                ((ex & 32'h1c) != 32'h04);
  wire mask = (mul && ex[13:12]==0) || (shift && !ex[14]);
  wire lo = csr || (bitop && (!ex[13] || ex[12])) || (branch && !ex[14]) || mask;
  wire hi = csr || (bitop && ex[13]) || mul || shift;
  assign bad = {old_data[17:3],hi,lo,old_data[0]} != new_data;
"""
    else:
        src += "  assign bad = old_data != new_data;\n"
    cpus = []
    commands = ['read_verilog -sv compare.v']
    for module, path in [('old_cpu', reference), ('new_cpu', candidate)]:
        data = module[:3] + '_data'
        outputs = [f'{data}[{i}]' for i in range(8)] + [data+'[9:8]', data+'[14:10]']
        outputs += [f'{data}[{i}]' for i in range(15, 18)]
        ports = zip(INPUTS + OUTPUTS, ['instruction', 'stall', 'fire', 'amount'] + outputs)
        src += module + ' dut_' + module + '(.io_mainClk(clk),' + ','.join(
            f'.{k}({v})' for k, v in ports) + ');\n'
        cpu = re.search(r'(?ms)^module VexRiscv\s*\(.*?^endmodule', path.read_text(encoding='utf8'))[0]
        # Disconnect just the four external drivers before lowering RTL.
        # This prevents the signal aliases from reaching upstream logic.
        for signal in INPUTS:
            cpu, n = re.subn(r'(?m)^  assign ' + signal + r' = [^;]+;', '', cpu)
            assert n == 1, signal
        cpus.append(cpu.replace('module VexRiscv', 'module ' + module, 1))
        commands += ['proc ' + module,
                     'expose -input ' + ' '.join(f'{module}/w:{k}' for k in INPUTS),
                     'expose ' + ' '.join(f'{module}/w:{k}' for k in OUTPUTS)]
    # Keep only the fan-in of the comparison. Unrelated CPU cells include
    # hard macros with no model here. Any undriven input in the surviving
    # logic fails check -assert before SAT runs.
    commands += ['hierarchy -top check', 'proc', 'flatten',
                 'delete t:ExMulShift t:ALU t:LUT4 t:MUX2_LUT5 t:MUX2_LUT6',
                 'opt_clean -purge', 'delete check/* check/w:bad %ci* %d', 'opt_clean -purge',
                 'check -assert', 'sat -verify -seq 3 -set-at 1 stall 0 -prove-skip 1 '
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
