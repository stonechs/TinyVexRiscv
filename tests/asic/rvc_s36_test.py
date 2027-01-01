"""Verify the S36 release boundary and detect a lost LH sign extension."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'script/asic'))
from package_rvc import BUILD
from phase617_sinks import prove
from rvc_dc_proof import yosys
from rvc_dc_route import cone
from rvc_s36 import digest
from state6_timing import CPU, Net, PNR


def check():
    work = BUILD.with_name(BUILD.name+'_work')
    src = (work/'e_guide/audit'/PNR/'MuraxV4.vo').read_text()
    seed = json.loads((Path(sys.path[0])/'rvc_s36_seed.json').read_text())
    assert digest(src) == seed['base']
    assert digest((BUILD/'F2.v').read_text().replace('__H__', '/')) == seed['target']
    assert len(seed['edits']) == 61 and list(seed['edits'].values()).count(None) == 14
    boundary = json.loads((BUILD/'intermediate/boundary.json').read_text())
    net, _, gates, users = cone(BUILD/'audit')
    assert len(gates) == 141 and len(users) == 55
    assert boundary['outputs'] == sorted(users) and boundary['consumers'] == users
    assert len(boundary['rf']) == 10
    pick = CPU+'memory_FazyDBus_pick'
    assert pick+'_4' not in net.logic
    name, pins, init = net.logic[pick]
    assert pins[1] == CPU+'gowinLut_7_F' and init == 0x5040

    # Remove the bit-15 contribution to the high half of a signed load.
    # The miter must be able to see the error on LH x1,0(x0) in MEM.
    net.logic[pick] = name, pins, 0x5000
    with tempfile.TemporaryDirectory(dir=BUILD.parent) as tmp:
        folder = Path(tmp)
        try:
            prove(Net(src), net, folder)
        except subprocess.CalledProcessError:
            assert 'proof did fail' in (folder/'sinks.log').read_text()
        else:
            raise AssertionError('Undetected signed load mutation')
        yosys(folder, 'read_verilog sinks.v; hierarchy -top compare; proc; flatten; opt; '
              'check -assert; sat -set banks 4227 -set half 0 -set phase 2 -set rsp 0 '
              '-set bad 1 -show neg_diff', 'lh.log')
        assert 'SAT solving finished - model found' in (folder/'lh.log').read_text()
    print('PASS S36 boundary, seed and LH sign-extension counterexample')


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    check()
