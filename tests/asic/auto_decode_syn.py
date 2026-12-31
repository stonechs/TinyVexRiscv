"""Optional synthesis-only check after extraction. No constraints are optimized."""
import argparse
import re
import shutil
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]


def synth(build, key, gw):
    src=build/key
    dest=build/('syn_'+key)
    dest.mkdir()
    board=ROOT/'src/board/tangnano4k'
    scripts=ROOT/'script/release_v4844'
    for f in (src/'MuraxJtag.v',*src.glob('MuraxJtag.v*.bin'),
              board/'gw_jtag.v',scripts/'MuraxV4.8.44.gprj'):
        shutil.copy2(f,dest/f.name)
    shutil.copytree(board/'rtl',dest/'rtl')
    # Same no-IRQ board top as the main build.
    p=dest/'rtl/top.v'
    p.write_text(p.read_text().replace('    input wire irq_pin,\n','')
                 .replace('.io_gpioA_read(irq_pin)',".io_gpioA_read(1'b0)"))
    p=dest/'rtl/murax_tangnano4k_jtag.cst'
    p.write_text('\n'.join(x for x in p.read_text().splitlines() if 'irq_pin' not in x)+'\n')
    cmd=(scripts/'build_gowin.tcl').read_text().replace('run all','run syn')
    if re.findall(r'(?m)^\s*run\s+(\w+)',cmd)!=['syn']:
        raise ValueError('Expected a synthesis-only project')
    (dest/'syn.tcl').write_text(cmd)
    with (dest/'gowin.log').open('w') as log:
        subprocess.run([gw,'syn.tcl'],cwd=dest,stdout=log,stderr=subprocess.STDOUT,check=True)
    soc=ET.parse(dest/'impl/gwsynthesis/MuraxV4_syn_rsc.xml').getroot()
    cpu,=soc.findall(".//SubModule[@name='system_cpu']")
    for label,node in [('CPU',cpu),('SoC',soc)]:
        print(key,label,{k:int(node.attrib['T_'+k].split('(')[0])
                         for k in ('Lut','Register','Alu','Bsram')},flush=True)
    if (dest/'impl/pnr').exists():raise RuntimeError('Unexpected PNR directory')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('build',type=Path)
    parser.add_argument('--gowin',default='C:/Gowin/Gowin_V1.9.11.03_Education_x64/IDE/bin/gw_sh.exe')
    args=parser.parse_args()
    for key in ['raw','ab']:synth(args.build,key,args.gowin)
