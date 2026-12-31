"""Exercise the automatic boundary on new RTL, including failing controls."""
import csv
import json
import re
import shutil
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'script/asic'))
from auto_decode import prepare, run
from auto_functions import truth
from auto_consumers import probe, Solver, EVENTS


def fixture(root, src, name, change):
    folder=root/name
    folder.mkdir()
    for img in src.parent.glob(src.name+'*.bin'):
        shutil.copy2(img,folder/img.name)
    copy=folder/src.name
    text=change(src.read_text())
    assert text!=src.read_text()
    copy.write_text(text)
    out=folder/'ab'
    view=prepare(copy,out)
    truth(out)
    probe(out,*view)
    return out,view


def signatures(path):
    return json.loads((path/'functions.json').read_text())['signatures']


def smoke(root):
    src=root/'raw/MuraxJtag.v'
    ref=root/'ab'
    work=root/'regression'
    work.mkdir()
    # Exercise different RTL names, line numbers and internal instance labels.
    def rename(text):
        for i,name in enumerate(['FazyFetch_base','execute_FazyShift_state','FazyPipeline_di',
                                 'when_FazyDatapath_l422','execute_INSTRUCTION','FazyPipeline_upper',
                                 'RegFilePlugin_regFile_spinal_port0','gowinLut_','wideMux_']):
            text=text.replace(name,f'new_name_{i}_')
        return text.replace('module VexRiscv (','module VexRiscv (\n\n')
    out,view=fixture(work,src,'renamed',rename)
    assert Counter(signatures(ref))==Counter(signatures(out))
    assert sum(map(len,view[3].values()))==sum(len(w['sinks']) for w in
        json.loads((ref/'boundary.json').read_text())['outputs'])
    print('PASS renamed internals and removed optional trace name')
    # A new instruction-only expression with an additional live CPU consumer
    # must be found without editing the extractor or a list of field names.
    def extra(text):
        return text.replace('assign dBus_cmd_payload_wr = execute_MEMORY_STORE;',
            'assign dBus_cmd_payload_wr = execute_MEMORY_STORE ^ (dBus_rsp_ready && (^execute_INSTRUCTION[13:7]));')
    out,view=fixture(work,src,'extra',extra)
    sig=signatures(out)
    new=Counter(sig)-Counter(signatures(ref))
    assert len(sig)==len(signatures(ref))+1 and sum(new.values())==1
    bit=sig.index(next(iter(new)))
    obs=json.loads((out/'consumers.json').read_text())['observations']
    pin,=[s['index'] for s in obs if s['name']=='port.dBus_cmd_payload_wr']
    solver=Solver(out)
    try:
        solver.send(f'(assert (= (|check_n flips| s) (_ bv{1<<bit} {len(sig)})))')
        cond=f'(= ((_ extract {pin} {pin}) (|check_n changed| s)) #b1)'
        def hit(stage):
            i=EVENTS.index(stage)
            return solver.test(f'(and (= ((_ extract {i} {i}) (|check_n events| s)) #b1) {cond})')
        assert hit('EX') and not hit('MEM')
    finally:solver.close()
    print('PASS new output and downstream bus condition')
    # Break the first extracted truth function, ensure the SAT guard rejects it.
    fn=out/'functions.v'
    faulty,count=re.subn(r'assign bad=actual!=', 'assign bad=(actual ^ 1) !=',fn.read_text())
    assert count==1
    (out/'fault.v').write_text(faulty)
    try:
        run(out,'negative','read_verilog -defer +/gowin/cells_sim.v; read_verilog cpu.v fault.v; '
            'hierarchy -check -top compare; proc; flatten; opt; check -assert; sat -verify -prove bad 0')
    except RuntimeError:
        assert 'proof did fail' in (out/'negative.log').read_text()
    else:raise AssertionError('Faulty truth function was accepted')
    print('PASS SAT rejects a flipped output')


def certify(root):
    out=root/'ab'
    # The Verilog backend emits a parallel_case directive for the mask mux.
    # Check one-hot-or-zero for every parallel mux, even when unobserved.
    run(out,'parallel','read_verilog -defer +/gowin/cells_sim.v; read_verilog cpu.v; '
        'hierarchy -check -top AsicNanoDecode; proc; flatten; assertpmux -always; '
        'chformal -lower; opt; sat -verify -prove-asserts')
    with (out/'stages.csv').open() as f:rows=list(csv.DictReader(f))
    with (out/'effects.csv').open() as f:pairs=list(csv.DictReader(f))
    n=len(rows)
    assert n==len(signatures(out))
    checks=[]
    for j,phase in enumerate(EVENTS):
        used={int(r['output']) for r in pairs if r['stage']==phase}
        assert used=={i for i,r in enumerate(rows) if r[phase]=='used'}
        free=sum(1<<i for i,r in enumerate(rows) if r[phase]=='X')
        checks.append(f"(events[{j}] && !(|(flips & {n}'h{((1<<n)-1)^free:x})))")
    # Check all six joint masks with Yosys SAT, independent of Z3's classification.
    text=(out/'check.v').read_text().replace('assign bad=|changed;',
        'assign bad=(|changed) && ('+' || '.join(checks)+');')
    (out/'joint.v').write_text(text)
    run(out,'joint','read_verilog -defer +/gowin/cells_sim.v; read_verilog cpu.v consumer.v joint.v; '
        'hierarchy -check -top check; proc; flatten; opt; check -assert; sat -verify -prove bad 0')
    print('PASS independent six-phase joint SAT')


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Run regression with Python assertions enabled')
    root=Path(sys.argv[1])
    if '--certify-only' not in sys.argv:smoke(root)
    if '--smoke-only' not in sys.argv:certify(root)
