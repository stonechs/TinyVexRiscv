"""Verify the standalone RVC release, including a clean rebuild from the ZIP."""
import argparse
import hashlib
import json
import xml.etree.ElementTree as ET
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'script/fpga'))
from package_rvc import BUILD, DIST, PREFIX, ROOT, assets, checksums
from rvc_dc_route import GOWIN, PNR
from rvc_care import env


def normalized(vo):
    return re.sub(r'^//Created Time:.*$', '', vo.read_text(), flags=re.M)


def check(dist, gowin, prim):
    folders = assets(BUILD)
    archives = {key:dist/f'{PREFIX}-{key}.zip' for key in folders}
    decoder = dist/f'{PREFIX}-decoder.v'
    assert decoder.read_bytes() == folders['Verilog']['f2_decoder.v']
    assert checksums({p.name:p.read_bytes() for p in [*archives.values(), decoder]}) == (dist/'SHA256SUMS.txt').read_bytes()
    work = Path(tempfile.mkdtemp(prefix='test_f2_', dir=ROOT/'build'))
    print('Checking', work, flush=True)
    for key, files in folders.items():
        with ZipFile(archives[key]) as archive:
            assert sorted(archive.namelist()) == sorted([*files,'SHA256SUMS.txt'])
            assert archive.read('SHA256SUMS.txt') == checksums(files)
            for name,data in files.items():
                assert archive.read(name) == data, name
            archive.extractall(work/key)
    src,board = work/'Verilog',work/'Gowin'
    for name in ('F2.v','gw_jtag.v'):
        assert (board/name).read_bytes() == (src/name).read_bytes()
    project = ET.parse(board/'MuraxV4.8.44.gprj')
    assert sorted(f.get('path') for f in project.iter('File') if f.get('type') == 'file.verilog'
                  and f.get('enable', '1') == '1') == ['F2.v','gw_jtag.v']
    for path in (src, board):
        assert (path/'f2_decoder.v').read_bytes() == decoder.read_bytes()
        pair = path/'RV32C'
        assert (pair/'MuraxJtag_original.v').read_bytes() == (src/'C2/MuraxJtag.v').read_bytes()
        proof = json.loads((pair/'care.json').read_bytes())
        assert proof['consumer_sat'] and proof['bdd_sta'] and proof['independent_x'] == 0
        assert proof['sha256'] == hashlib.sha256((pair/'MuraxJtag.v').read_bytes()).hexdigest()
    designs = [src/name/'MuraxJtag.v' for name in ('C2','C4','d2')]
    designs += [board/'RV32C'/file for file in ('MuraxJtag_original.v','MuraxJtag.v')]
    for rtl in designs:
        # Initialization paths are relative to the RTL directory.
        for image in re.findall(r'\$readmem[bh]\("([^"]+)"',rtl.read_text()):
            assert (rtl.parent/image).is_file()
        subprocess.run(['iverilog','-g2012','-DSYNTHESIS','-s','rvc_wrap_tb','-o','test.vvp',
                        rtl,prim,ROOT/'tests/asic/rvc_wrap_tb.v'],cwd=rtl.parent,env=env(),check=True)
        sim = subprocess.check_output(['vvp','test.vvp'],cwd=rtl.parent,env=env(),text=True)
        assert 'PASS' in sim,sim
        print(rtl.parent.name,rtl.name,sim.splitlines()[0],flush=True)
    for path in src.rglob('*_decoder.v'):
        subprocess.run(['iverilog','-g2012','-tnull','-s','decoder',path],env=env(),check=True)
    with (board/'rebuild.log').open('w') as f:
        subprocess.run([gowin,'build_gowin.tcl'],cwd=board,stdout=f,stderr=subprocess.STDOUT,check=True)
    assert (board/PNR/'MuraxV4.fs').stat().st_size
    report = (board/PNR/'MuraxV4.tr').read_text()
    for kind in ('Setup', 'Hold'):
        assert int(re.search(rf'<Numbers of {kind} Violated Endpoints>:(\d+)',report)[1]) == 0
    target = json.loads((board/'manifest.json').read_bytes())['f2']['timing_mhz']
    assert re.search(r'sys_clk\s+' + re.escape(f'{target:.3f}(MHz)'), report)
    for line in (board/'rtl/murax_tangnano4k_jtag.sdc').read_text().splitlines():
        if line.startswith(('create_clock ', 'set_')):
            assert re.search(r'Actived\s+' + re.escape(line) + r'\s*$', report, re.M), line
    proof = subprocess.check_output(['z3', 'proof/joint.smt2'],cwd=board,env=env(),text=True)
    assert proof.strip() == 'unsat'
    vo = normalized(board/PNR/'MuraxV4.vo')
    assert vo == normalized(BUILD/PNR/'MuraxV4.vo')
    print('PASS release rebuild, normalized VO SHA256',hashlib.sha256(vo.encode()).hexdigest())


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Python assertions required')
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--dist', type=Path, default=DIST)
    p.add_argument('--gowin', type=Path, default=Path(GOWIN))
    args = p.parse_args()
    gw = args.gowin.resolve()
    check(args.dist,gw,gw.parents[1]/'simlib/gw1n/prim_sim.v')
