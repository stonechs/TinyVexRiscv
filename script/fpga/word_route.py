"""Build the same complete Gowin primitive model before/after 73-output replacement."""
from pathlib import Path
import re
import shutil
import subprocess
import sys
from rvc_dc_route import PNR,SDC,GOWIN

def run(base,out,src,*,gowin=GOWIN,design="MuraxJtag.v"):
    out.mkdir(exist_ok=False,parents=True)
    shutil.copytree(base/'rtl',out/'rtl')
    for name in ['gw_jtag.v','build_gowin.tcl']:
        shutil.copy2(base/name,out/name)
    f='MuraxV4.8.44.gprj'
    doc=(base/f).read_text()
    doc=re.sub(r'^<File path="rtl/.*?\.v".*\n','',doc,flags=re.M)
    (out/f).write_text(doc.replace('path="MuraxJtag.v"', f'path="{design}"'))
    # Give the flattened primitive instances reversible Verilog identifiers.
    def flatten(m):
        return m[0].replace('/','__H__')
    text=re.sub(r'\\\S+',flatten,src.read_text())
    (out/design).write_text(text)
    for f in (out/SDC,out/SDC.with_suffix('.cst')):
        s=f.read_text()
        if f.suffix=='.cst':
            s=s.replace('murax/system_spRam/gowinSp16','murax__H__system_spRam__H__gowinSp16')
        else:
            def pin(m):
                obj,sep,key=m[0].rpartition('/')
                return obj.replace('/','__H__')+sep+key
            s=re.sub(r'murax/[^\s}]+',pin,s)
        f.write_text(s)
    with (out/'gowin.log').open('w') as log:
        subprocess.run([gowin,'build_gowin.tcl'],cwd=out,stdout=log,stderr=subprocess.STDOUT,check=True)
    assert (out/PNR/'MuraxV4.vo').is_file()

if __name__=='__main__':
    run(*map(Path,sys.argv[1:]))
