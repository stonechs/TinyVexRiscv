"""Check direct RS1[11] against the released decode and bitwise datapath.

Cut the already forwarded inputs, including all possible load results.
MUL/shift do not consume the low 21 logic bits, so exclude them only while
the DSP is performing either of those operations. Exercise stalls too.
"""
from pathlib import Path
import os, re, subprocess, sys, tempfile

INPUTS = ('decode_INSTRUCTION','execute_arbitration_isStuck','execute_arbitration_isFiring',
          'execute_RS1','execute_RS2','execute_PC')

def prove(reference, candidate):
    suite = Path(os.environ['OSS_CAD_SUITE'])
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
module check(input clk, input [31:0] instruction,rs1,rs2,pc,input stall,fire,output bad);
  wire [31:0] old_data,new_data;
  wire old_dsp,new_dsp;
  // Check all funct fields within the supported opcodes except reserved SYSTEM funct3=100.
  // This board implements neither compressed instructions nor floating point.
  reg [31:0] ex;
  always @(posedge clk) if (!stall) ex <= instruction;
  wire checked = (ex[6:2] == 5'h00) || (ex[6:2] == 5'h03) ||
                 (ex[6:2] == 5'h04) || (ex[6:2] == 5'h05) ||
                 (ex[6:2] == 5'h08) || (ex[6:2] == 5'h0c) ||
                 (ex[6:2] == 5'h0d) || (ex[6:2] == 5'h18) ||
                 (ex[6:2] == 5'h19) || (ex[6:2] == 5'h1b) || ((ex[6:2] == 5'h1c) && ex[14:12] != 4);
  assign bad = checked && ((old_dsp != new_dsp) || (old_data[31:21] != new_data[31:21]) ||
               (!old_dsp && (old_data[20:0] != new_data[20:0])));
"""
    commands = ['read_verilog -sv compare.v']
    cpus = []
    for module, path in [('old_cpu',reference),('new_cpu',candidate)]:
        ports = zip(INPUTS, ['instruction','stall','fire','rs1','rs2','pc'])
        src += module + ' dut_' + module + '(.io_mainClk(clk),' + ','.join(
            f'.{k}({v})' for k,v in ports)
        src += f',.execute_LOGIC_DATA({module[:3]}_data),.execute_AreaAlu_dsp({module[:3]}_dsp));\n'
        cpu = re.search(r'(?ms)^module VexRiscv\s*\(.*?^endmodule', path.read_text(encoding='utf8'))[0]
        for signal in INPUTS:
            cpu,n = re.subn(r'(?m)^  assign '+signal+r' = [^;]+;', '', cpu)
            assert n==1,signal
        cpus.append(cpu.replace('module VexRiscv','module '+module,1))
        commands += ['proc '+module,
                     'expose -input '+' '.join(f'{module}/w:{k}' for k in INPUTS),
                     f'expose {module}/w:execute_LOGIC_DATA {module}/w:execute_AreaAlu_dsp']
    commands += ['hierarchy -top check','proc','flatten','delete t:ExMulShift t:ALU',
                 'opt_clean -purge','delete check/* check/w:bad %ci* %d','opt_clean -purge',
                 'check -assert','sat -verify -seq 3 -set-at 1 stall 0 -prove-skip 1 '
                 '-prove bad 0 -show-inputs -show-outputs check']
    with tempfile.TemporaryDirectory() as tmp:
        init = 'MuraxJtag.v_toplevel_system_cpu_RegFilePlugin_regFile.bin'
        (Path(tmp)/init).write_bytes((candidate.parent/init).read_bytes())
        (Path(tmp)/'compare.v').write_text(src+'endmodule\n'+'\n'.join(cpus),encoding='utf8')
        subprocess.run([suite/'bin/yosys.exe','-p','; '.join(commands)],cwd=tmp,env=env,check=True)

if __name__=='__main__':
    prove(Path(sys.argv[1]),Path(sys.argv[2]))
