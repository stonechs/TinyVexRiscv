"""SAT proof of every CPU and loader write word at the data RAM input."""
from pathlib import Path
import os
import re
import subprocess
import sys
import tempfile


def cut(path, version):
    # Keep the generated CPU -> DBus -> RAM connection intact. Only the
    # instruction and forwarded RS2 are cut, so the high tap is checked too.
    rtl = path.read_text(encoding='utf8')
    def module(name):
        return re.search(r'(?ms)^module ' + name + r' \(.*?^endmodule', rtl)[0]
    top = module('MuraxJtag').replace('module MuraxJtag (', f'''module {version} (
        input [31:0] rs2, ins, output [31:0] ramData,''')
    top = top.replace('VexRiscv system_cpu (', f'''{version}_cpu system_cpu (
        .execute_RS2(rs2), .execute_INSTRUCTION(ins),''')
    top = top.replace('endmodule', 'assign ramData = system_ramBus_cmd_payload_data;\nendmodule')
    cpu = module('VexRiscv').replace('module VexRiscv (', f'module {version}_cpu (')
    return top + '\n' + cpu + '\n'


def prove(reference, candidate):
    suite = Path(os.environ.get('OSS_CAD_SUITE', Path(os.environ['LOCALAPPDATA']) /
                                'Programs/oss-cad-suite/oss-cad-suite'))
    env = os.environ.copy()
    env['PATH'] = os.pathsep.join([str(suite / 'bin'), str(suite / 'lib'), env['PATH']])
    src = """
module MUX2_LUT5(input I0,I1,S0,output O);
  assign O=S0 ? I1 : I0;
endmodule
module MUX2_LUT6(input I0,I1,S0,output O);
  assign O=S0 ? I1 : I0;
endmodule
module check(input [31:0] rs2, ins, loader, input hold, output bad);
  wire [31:0] a,b;
  base u0(.rs2(rs2),.ins(ins),.io_loaderDat(loader),.io_loaderHold(hold),.ramData(a));
  revised u1(.rs2(rs2),.ins(ins),.io_loaderDat(loader),.io_loaderHold(hold),.ramData(b));
  assign bad = a != b;
endmodule
"""
    commands = ['read_verilog -sv compare.v']
    for name, path in [('base', reference), ('revised', candidate)]:
        src += cut(path, name)
        commands += [f'proc {name}_cpu', f'expose -input {name}_cpu/w:execute_RS2 {name}_cpu/w:execute_INSTRUCTION']
    commands += ['hierarchy -top check', 'proc', 'flatten',
                 'delete check/* check/w:bad %ci* %d', 'opt_clean -purge',
                 'check -assert', 'sat -verify -prove bad 0 -show-inputs -show-outputs check']
    with tempfile.TemporaryDirectory() as tmp:
        init = 'MuraxJtag.v_toplevel_system_cpu_RegFilePlugin_regFile.bin'
        (Path(tmp) / init).write_bytes((candidate.parent / init).read_bytes())
        (Path(tmp) / 'compare.v').write_text(src, encoding='utf8')
        subprocess.run([suite / 'bin/yosys.exe', '-p', '; '.join(commands)],
                       cwd=tmp, env=env, check=True)


if __name__ == '__main__':
    prove(Path(sys.argv[1]), Path(sys.argv[2]))
