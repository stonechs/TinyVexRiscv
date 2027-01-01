"""Regression for the V6.1.2 automatic C profile, including independent SAT."""
import csv
import hashlib
import json
import sys
import re
import shutil
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'script/fpga'))
from auto_decode import prepare, run
from auto_c_fields import inputs, extract, bind, declare_first, unpack, Diagram
from rtl_c_lut import emit
from rtl_c import change, solve
from auto_c_care import check_progress, instrument, NAMES
from care_ports import line
from symbol_care import count


def certify(care, key, b):
    obj=json.loads((care/(key+'.json')).read_text())
    rows=list(csv.DictReader((care/(key+'.csv')).open()))
    assert obj['names']==NAMES==[r['name'] for r in rows]
    bits=unpack(b,obj,'care')
    assert [2**32-count(b,k) for k in bits]==[int(r['dc_words']) for r in rows]
    # Reconstruct the care BDD in Verilog. Prove the entire allowed mask
    # in Yosys, independently of Z3, without the projection's setundef.
    code=f""" wire [31:0] word=half ? {{banks[15:0],banks[31:16]}} : banks;
 wire [{len(obj['nodes'])-1}:0] node;
 assign node[1:0]=2'b10;
"""
    for k,(i,l,h) in enumerate(obj['nodes'][2:],2):
        code+=f' assign node[{k}]=word[{i}] ? node[{h}] : node[{l}];\n'
    code+=' wire [36:0] care={'+','.join(f'node[{k}]' for k in obj['care'][::-1])+'};\n'
    one=" && !(|(flips & (flips - 37'd1)))" if key=='single' else ''
    code+=f' assign bad=(|changed) && !(|(flips & care)){one};'
    text=(care/'check.v').read_text()
    assert text.count('assign bad=|changed;')==1
    (care/(key+'.v')).write_text(text.replace('assign bad=|changed;',code))
    run(care,'verify_'+key,f'read_verilog -defer +/gowin/cells_sim.v; read_verilog cpu.v consumer.v {key}.v; '
        'hierarchy -check -top check; proc; flatten; opt; check -assert; sat -verify -prove bad 0')
    print(key,'independent SAT PASS',flush=True)
    return bits


def test(root, out):
    work=Path(tempfile.mkdtemp(prefix='regression_',dir=out))
    raw=root/'raw'
    gold=(raw/'MuraxJtag.v').read_text()
    manifest=json.loads((out/'manifest.json').read_text())
    assert list(manifest)==['plain','c4','d1','d2']
    # Spinal emits LF while Python on Windows emits CRLF.
    assert (out/'plain/MuraxJtag.v').read_text()==gold
    assert manifest['d1']==manifest['d2'] and manifest['d1']['changed']==['inst[5]']
    for key,row in manifest.items():
        file=out/key/'MuraxJtag.v'
        assert hashlib.sha256(file.read_bytes()).hexdigest()==row['sha256']
        rtl=file.read_text()
        for signal in ('FazyPipeline_oddOp','FazyPipeline_unsupported','FazyPipeline_mul'):
            assert line(rtl,signal)==line(gold,signal),signal
        declared=set()
        for match in re.finditer(r'\b(wire )?(c4_\w+)\b',rtl):
            if match[1]:
                declared.add(match[2])
            assert match[2] in declared, match[2]
        assert 'no model found: SUCCESS' in (out/key/'phase.log').read_text()
        check_progress(out/key/'proof')
        # Independent architectural observer from the previous C experiment.
        (work/key).mkdir(exist_ok=True)
        solve(gold,file.read_text(),work/key)
        print(key,'progress and architectural proof PASS',flush=True)
    care=out/'care'
    check_progress(care)
    b=Diagram()
    single=certify(care,'single',b)
    joint=certify(care,'joint',b)
    assert all(b.lut(2,pair)==0 for pair in zip(single,joint,strict=True))
    # The consumer miter may switch only the three field assignments.
    # Even a logically redundant change to multiplier control must fail.
    signal='FazyPipeline_oddOp'
    try:
        instrument(work/'outside',change(gold,signal,'('+line(gold,signal)+')'),raw,gold)
    except ValueError as exc:
        assert 'outside the C-stage cut' in str(exc)
    else:
        raise AssertionError('Multiplier rewrite accepted')
    print('PASS multiplier control is outside the optimization boundary')
    # Reject a live instruction bit fault.
    rtl=(out/'d2/MuraxJtag.v').read_text()
    fault=change(rtl,'execute_FazySrc_lowImm',line(rtl,'execute_FazySrc_lowImm')+" ^ 5'b00001")
    try:
        instrument(work/'negative',fault,raw,gold)
    except RuntimeError:
        assert 'proof did fail' in (work/'negative/compare.log').read_text()
    else:
        raise AssertionError('Corrupt immediate accepted')
    print('PASS rejected corrupt immediate',flush=True)
    # No reliance on Spinal temporary numbering or primitive names.
    def rename(t):
        for i,k in enumerate(['_zz_execute_NATIVE_6','_zz_FazyFetch_iBusRsp_output_payload_rsp_inst',
                              'when_FazyDatapath_l422','wideMux_','gowinLut_']):
            t=t.replace(k,f'private_{i}_')
        return t
    for img in raw.glob('MuraxJtag.v*.bin'):
        shutil.copy2(img,work/img.name)
    src=work/'MuraxJtag.v'
    src.write_text(rename(gold))
    prepare(src,work/'ab')
    m,fields=extract(work/'ab',work/'fields')
    net,roots=bind(work/'fields',fields)
    variant=emit(rename(gold),net,roots,change,*inputs(rename(gold),m))
    variant=declare_first(variant)
    assert variant==rename((out/'c4/MuraxJtag.v').read_text())
    instrument(work/'rename',variant,work,rename(gold))
    print('PASS regenerated C4 after temporary and instance renaming')
    if (out/'routed.csv').exists():
        with (out/'routed.csv').open() as f:
            rows={r['name']:r for r in csv.DictReader(f)}
        assert set(rows)==set(manifest)
        assert all(r['audit']=='pass' and int(r['pure_rf'])==10 for r in rows.values())
        assert int(rows['d2']['pure'])<=181<int(rows['plain']['pure'])
        print('PASS area and timing audit')


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    test(Path(sys.argv[1]),Path(sys.argv[2]))
