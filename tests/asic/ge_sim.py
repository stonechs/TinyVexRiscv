"""Exercise the ASIC input boards with the existing FPGA shell testbenches."""
from pathlib import Path
import re
import shutil
import subprocess
import sys
from ge_decode import assemble,setup


def stage(key):
    out=Path('build/ge/runs')/key
    src=Path('build')/key
    # Only the wrapper's escaped instance names differ from the testbench.
    board=(src/'D6.v').read_text()
    if key=='C':
        # Exercise the determined Yosys form, never drive X into the simulator.
        m,_=setup('E')
        board=assemble(m,(src/'concrete.v').read_text())
    board=board.replace('AsicDecode murax__H__','AsicDecode \\murax__H__')
    board=re.sub(r'\\\S+',lambda q:q[0].replace('__H__','/'),board)
    folder=out/'audit/impl/pnr'
    folder.mkdir(exist_ok=True,parents=True)
    (folder/'MuraxV4.vo').write_text(board)
    shutil.copyfile(src/'gw_jtag.v',out/'gw_jtag.v')


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Enable assertions')
    for k in sys.argv[1:]:
        stage(k)
        cmd=[sys.executable,'-B','tests/asic/unified_sim.py','--mapped','--stages','ge_'+k,
             '--out','build/sim_'+k]
        if k=='E':
            cmd+=['--fast','build/prim_fast.v','--bench-all']
        subprocess.run(cmd,check=True)
