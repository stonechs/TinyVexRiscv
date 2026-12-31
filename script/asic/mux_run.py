"""Build only whitelisted selector RHS edits. Check architecture before standard Gowin PNR."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
import json
from pathlib import Path
import shutil
import subprocess
from threading import Lock

from care_run import validate
from care_max import NAMES
from mux_space import IDS,SCALAR,NATIVE,Z,signal,locations,read_gold,edit,yosys
from mux_cover import convert,presets
from mux_truth import ORDER
from rvc_dc_proof import module
from rvc_dc_route import build,RF25,SDC,GOWIN


def patch_for(name,covers):
    if name=='base':
        return {}
    stage,_,details=name.partition('_')
    if stage=='sel':
        return presets(details)
    if stage not in ('B','C','D','exact'):
        raise ValueError(stage)
    with covers.open() as f:
        formulas={(int(r['id']),int(r['rank'])):r['expr'] for r in csv.DictReader(f) if r['stage']==stage}
    changes={}
    for part in details.split('-'):
        if part=='all':
            changes.update({i:convert(formulas[i,0]) for i in ORDER})
        elif part.isalpha():
            changes.update(presets(part))
        else:
            key,_,rank=part.partition('r')
            i=int(key)
            changes[i]=convert(formulas[i,int(rank or 0)])
    return changes


def normalized(rtl):
    # Replacing all RHS spans by the same sequence must give a byte-for-byte
    # match. This also checks every original mask bit is still driven together.
    return edit(rtl,{i:'CHECK' for i in [*ORDER,*NATIVE]})


def ctrl_module(out,name):
    sigs=[signal(i) if i in SCALAR else signal(i)+'[0]' for i in IDS]
    sigs+=['execute_FazySrc_split','_zz_execute_NATIVE','_zz_execute_NATIVE_1','_zz_execute_NATIVE_4']
    text=module(out,name).replace('input half,','input half, output [27:0] selects, output [4:0] low,')
    return text.replace('    endmodule','    assign selects={'+','.join(reversed(sigs))+
                        '};\n    assign low=execute_LOW_IMM;\n    endmodule')


def logic(base,out):
    # Fixed selector boundary, no individual data outputs or placement guides.
    src=ctrl_module(out,'controls')
    (out/'ctrl.v').write_text(src)
    yosys(out,'read_verilog ctrl.v; hierarchy -top controls; proc; flatten; '
          'delete -output controls/o:* controls/o:selects %d; opt; clean; check -assert; '
          'synth -top controls -lut 4; write_json ctrl.json','ctrl.log')
    cells=json.loads((out/'ctrl.json').read_text())['modules']['controls']['cells'].values()
    assert all(c['type'] in ('$scopeinfo','$lut') for c in cells)
    return sum(c['type']=='$lut' for c in cells)


def check_fields(base,out,cert):
    # Report strict equivalence separately from masked equivalence.
    from care_max import classify
    with cert.open() as f:
        info={r['class']:(int(r['free_inst'],16),int(r['free_split'])) for r in csv.DictReader(f)}
    mask=''.join(f"classid=={i} ? 33'h{(info[n][1]<<32)|info[n][0]:x} : " for i,n in enumerate(NAMES))
    top=ctrl_module(base,'gold')+ctrl_module(out,'candidate')+"""
    module check(input [31:0] banks,input [12:0] pc,output bad,output diff);
      wire [31:0] a,b; wire [4:0] l,r; wire [27:0] sa,sb;
      wire [5:0] classid;
      gold ref0(.half(pc[1]),.iBus_rsp_payload_inst(banks),.inst(a),.low(l),.selects(sa));
      candidate dut(.half(pc[1]),.iBus_rsp_payload_inst(banks),.inst(b),.low(r),.selects(sb));
      """+classify()+"""
      wire [32:0] released="""+mask+"""33'd0;
      // When split changes due solely to equal lanes, the selected low
      // immediate must match the original, even with other simultaneous edits.
      assign bad=|((a^b)&~released[31:0]) || ((sa[24]!=sb[24]) && !released[32] && l!=r)
                 || sa[27:25]!=sb[27:25];
      assign diff=(a!=b)||(l!=r);
    endmodule
    """
    (out/'check.v').write_text(top)
    yosys(out,'read_verilog check.v; hierarchy -top check; proc; flatten; opt; check -assert; '
          'sat -verify -prove bad 0 -show-ports; sat -prove diff 0 -show-ports','check.log')
    log=(out/'check.log').read_text()
    assert log.count('SAT proof finished')==2 and 'no model found: SUCCESS' in log
    return 'strict' if log.count('no model found: SUCCESS')==2 else 'masked'


def run(base,truth,cert,root,names,jobs=2,route=False,gw=GOWIN):
    text=read_gold(base)
    reference=normalized(text)
    assert (base/SDC).read_text().count(RF25)==1
    assert 'INS_LOC "murax/system_cpu/' not in (base/SDC.with_suffix('.cst')).read_text()
    lock=Lock()
    def job(name):
        out=root/name
        out.mkdir(parents=True,exist_ok=False)
        patch=patch_for(name,truth/'covers.csv')
        test=edit(text,patch)
        assert normalized(test)==reference
        shutil.copytree(base/'rtl',out/'rtl')
        for x in ['build_gowin.tcl','MuraxV4.8.44.gprj','gw_jtag.v',*[z.name for z in base.glob('MuraxJtag.v*.bin')]]:
            shutil.copy2(base/x,out/x)
        (out/'MuraxJtag.v').write_text(test)
        (out/'diff.json').write_text(json.dumps({i:v.replace(Z,'z') for i,v in patch.items()},indent=2))
        measured=eq=sat='-'
        try:
            with lock:
                measured=logic(base,out)
            eq=check_fields(base,out,cert/'free.csv')
            validate(text,test,out,[0]*len(NAMES))
            sat='pass'
            if route:
                build(out,gw)
            status='pass'
        except (ValueError,subprocess.CalledProcessError,AssertionError) as err:
            status=type(err).__name__+' '+str(err)[:100]
        row=[name,measured,eq,sat,status]
        with (out/'steps.csv').open('w',newline='') as f:
            csv.writer(f).writerow(row)
        print(row,flush=True)
        return status=='pass'
    with ThreadPoolExecutor(jobs) as pool:
        return all(list(pool.map(job,names)))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for opt in ('base','truth','cert','root'):
        p.add_argument(opt,type=Path)
    p.add_argument('names',nargs='+')
    p.add_argument('--route',action='store_true')
    p.add_argument('--jobs',type=int,default=2)
    p.add_argument('--gw',default=GOWIN)
    if not run(**vars(p.parse_args())):
        raise SystemExit(1)
