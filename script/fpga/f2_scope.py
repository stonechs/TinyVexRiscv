"""Rebuild the V6.1.6 F2 bank cut and reproject its 57 logical outputs."""
from pathlib import Path
import hashlib
import json
import re
import subprocess
import sys

from auto_c_fields import unpack
from auto_d import validate_d2, prove_export
from bdd_lut import BankCut
from dc8_care import build, compute, WORK, REF, RUNS
from dc8_domain import domain, PROFILE
from dc8_search import rank, remove
from joint8 import save, physical
from rvc_care import env
from rtl_d_mapped import audit, verify
from phase_stats import HEADER, SDC
from word_route import run
from symbol_care import count

BASE = Path('build')
GUIDE = RUNS/'base'
ATTO = '4f255be24b2242ca30f9713e2133c941b3d09e97'
BDD = '02c4889eda6d07416a35bc6fdba828269e4e819a'


def seed():
    seed = json.loads(Path(__file__).with_name('rvc_f2_seed.json').read_text())
    assert hashlib.sha256((REF/'MuraxJtag.v').read_text().encode()).hexdigest() == seed['d2']
    m = BankCut('mapped','exact',ref=REF)
    net = seed['net']
    m.y = []
    m.y = m.evaluate(net)[2]
    assert len(m.y)==57 and rank(m,net)[:2] == (158,8)
    return m,net


def truth():
    root = BASE/'atto'
    for ref, f in [(ATTO,'docs/atto_rvc_dc/patterns.csv'),
                   (BDD,'script/rvc/analyze.py'),(BDD,'script/rvc/patterns.py')]:
        p = root/f
        p.parent.mkdir(parents=True,exist_ok=True)
        data = subprocess.check_output(['git','show',ref+':'+f])
        if not p.exists():
            p.write_bytes(data)
        assert p.read_bytes()==data
    sys.path.insert(0,str((root/'script/rvc').resolve()))
    from patterns import table
    from analyze import BDD as Tree, U
    normal = sum(table()[2].values())
    b = Tree()
    top = b.make(normal,U)
    assert b.evaluate([top]) == [normal]
    lines = []
    defs = ["1'b0","1'b1"]
    for n,(i,a,c) in enumerate(b.nodes[2:],2):
        lines.append(f'    wire atto{n}=h[{i}] ? {defs[c]} : {defs[a]};')
        defs.append(f'atto{n}')
    # Replace only the compressed qualification. Prove exact set subtraction
    # against the original F2 expression with the Verilog front end as well.
    condition = '\n'.join(lines)+f'\n    wire atto_normal = {defs[top]};\n'
    predicate = re.search(r'wire compressed_ok = [^;]+;',PROFILE)[0]
    check = 'module scope; reg [15:0] h; integer i; wire [4:0] k={h[1:0],h[15:13]};\n'
    check += predicate+'\n'+condition+"""
    initial for (i=0;i<65536;i=i+1) begin
      h=i; #1; $display("%b%b",compressed_ok,atto_normal);
    end
    endmodule
"""
    (root/'scope.v').write_text(check)
    subprocess.run(['iverilog','-g2012','-o','scope.vvp','scope.v'],cwd=root,env=env(),check=True)
    codes = subprocess.check_output(['vvp','scope.vvp'],cwd=root,env=env(),text=True).splitlines()
    assert len(codes)==65536 and set(codes)=={'00','11','10'}
    assert codes.count('11')==28460 and codes.count('10')==364
    assert all(int(x[1])==normal>>i&1 for i,x in enumerate(codes))
    removed = [i for i,c in enumerate(codes) if c=='10']
    assert 0 in removed and 0x9002 in removed
    (root/'removed.hex').write_text(''.join(f'{i:04x}\n' for i in removed))
    return PROFILE.replace('    wire supported = native_ok || compressed_ok;',
                           condition+'    wire supported = native_ok || atto_normal;')


def baseline():
    validate_d2(REF)
    m,net = seed()
    save(m,net,'base','D2')
    run(REF,GUIDE,RUNS/'base.v',design='F2.v')
    audit(GUIDE,REF)
    evidence = BASE/'base_proof'
    from phase_mapped import observe
    observe(REF,evidence,True,len(m.o),rf_effects=True)
    src = (evidence/'mapped.v').read_text().replace('wire ex=!rsp &&','wire ex=')
    (evidence/'proof.v').write_text(domain(src,'C',evidence))
    verify_run(m,net,'base',evidence/'proof.v')


def verify_run(m,net,name,model):
    dest = RUNS/name
    view = dest/'audit'
    for f in [SDC,SDC.with_suffix('.cst')]:
        assert (view/f).read_bytes()==(REF/f).read_bytes()
    assert (dest/'build_gowin.tcl').read_bytes()==(REF/'build_gowin.tcl').read_bytes()
    depths = physical(view)
    assert max(sum(depths,[]))<=8
    prove_export(m,net,view,RUNS/(name+'_decoder.v'))
    row = dict(zip(HEADER,verify(m,view,net,model,strict=False),strict=True))
    assert row['pure']==rank(m,net)[0] and row['pure_rf']==10
    assert row['audit']=='pass',row
    row.update(depths=depths)
    (dest/'result.json').write_text(json.dumps(row,indent=2))
    print(name,row,flush=True)


def care(tag):
    m,net = seed()
    profile = PROFILE if tag=='full' else truth()
    def policy(raw,out):
        return domain(raw,'C',out,profile=profile)
    build(tag,center=(m,net,GUIDE/'audit'),profile=policy)
    compute(tag)


def setup(tag):
    m,net = seed()
    obj = json.loads((WORK/tag/'joint.json').read_text())
    assert obj['names']==m.o
    m.care = unpack(m.b,obj,'care')
    m.dc = [m.b.lut(1,(x,)) for x in m.care]
    print(tag,'DC',sum(count(m.b,x) for x in m.dc),flush=True)
    return m,net


def measure(m,net,stage,tag='relax'):
    save(m,net,stage,'D2')
    dest = RUNS/stage
    run(REF,dest,RUNS/(stage+'.v'),design='F2.v')
    audit(dest,REF)
    verify_run(m,net,stage,WORK/tag/'proof.v')


def search(tag):
    m,net = setup(tag)
    out = remove(m,net)
    out = remove(m,out,-1,160)
    measure(m,out,'control' if tag=='full' else 'A',tag)


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Python assertions required')
    for name in sys.argv[1:]:
        if name=='base':
            baseline()
        elif name in ('full','relax'):
            care(name)
        elif name in ('control','A'):
            search('full' if name=='control' else 'relax')
        else:
            raise ValueError(name)
