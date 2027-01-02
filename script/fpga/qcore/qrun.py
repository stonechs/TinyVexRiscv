"""Run each standalone CPU under identical Gowin synthesis settings."""
from pathlib import Path
import hashlib, subprocess, shutil, os
import xml.etree.ElementTree as ET

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
BUILD=ROOT/'build/qcore618'
SOC=Path(os.getenv("SOC_BUILD",ROOT/'build/asic_v618_rvc_f2_soc')).resolve()
BASE=HERE/'fixture'
GOWIN=os.getenv('GOWIN',r'C:\Gowin\Gowin_V1.9.11.03_Education_x64\IDE\bin\gw_sh.exe')
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def run(stage,rtl):
    out=BUILD/stage
    out.mkdir(parents=True,exist_ok=True)
    for f in ['cpu.tcl','cpu.gprj','top.v','MuraxJtag.v_toplevel_system_cpu_RegFilePlugin_regFile.bin']:
        shutil.copyfile((SOC if f.endswith('.bin') else BASE)/f,out/f)
    shutil.copyfile(rtl,out/'MuraxJtag.v')
    with (out/'syn.log').open('wb') as log:
        subprocess.run([GOWIN,'cpu.tcl'],cwd=out,stdout=log,stderr=subprocess.STDOUT,check=True)
    p=out/'impl/gwsynthesis/cpu_syn_rsc.xml'
    assert p.stat().st_mtime>= (out/'MuraxJtag.v').stat().st_mtime - 1
    r=ET.parse(p).getroot()
    cpu=r.find("SubModule[@name='cpu']")
    print(stage,r.attrib,cpu.attrib,flush=True)
    assert int(r.get('Lut'))==32 and int(r.get('T_Lut').split('(')[0])==int(cpu.get('Lut'))+32
    assert (cpu.get('Register'),cpu.get('Alu'),cpu.get('Bsram'))==('50','32','2')
def check_source():
    assert sha(SOC/'MuraxJtag.v')=='1476c9ecb6a48a64bde8ba5cbd8a5e4897cf7d2db5cfb67eee31163583dd0577'
    assert sha(SOC/'intermediate/d2/MuraxJtag.v')=='959db502b87db9e31581fa3275dc32cec7825e72a322b29e52304c46b3a7d6de'

if __name__=='__main__':
    check_source()
    run('A',SOC/'MuraxJtag.v')
    run('B',SOC/'intermediate/d2/MuraxJtag.v')
