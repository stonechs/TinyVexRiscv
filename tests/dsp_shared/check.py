from pathlib import Path
import sys, re
root=Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root/'script'))
from release_v4820.test import run, env, suite, ide

def check(build):
    work=build/'sim/shared_dsp'
    work.mkdir(parents=True,exist_ok=True)
    sim=ide/'simlib/gw1n/prim_sim.v'
    for top,source,count in [('dual18_edges_tb','v4859/dual18_edges_tb.v',2048),
                             ('shared_result_tb','v4854/shared_result_tb.v',33792),
                             ('shared_alu_tb','dsp_shared/shared_alu_tb.v',16384)]:
        s=(root/'tests'/source).read_text()
        # Preserve every reference vector and expected result. Connect the
        # encoded DSP inputs at the new boundary, as driven by AreaAlu.
        if top=='dual18_edges_tb':
            s=s.replace(".logicData(a), .sum(32'b0)",".logicData(op==0 ? 32'b0 : a), .sum(a), .rhs(32'b0), .sub(1'b0)")
        if top=='shared_result_tb':
            s=s.replace('.logicData(logicData),.csrData(csrData),.sum(sum),.factor(factor)', '''
    .logicData(mul || shift ? ((mul && op==0) || (shift && left) ? 32'b0 : logicData) : logicData),
    .csrData(csrData),.sum(mul || shift ? logicData : 32'b0),
    .rhs(mul || shift ? 32'b0 : sum),.sub(1'b0),
    .factor(mul || shift ? factor : (useLogic ? 32'b0 : 32'b1))''')
        (work/(top+'.v')).write_text(s)
        run([suite/'bin/iverilog.exe','-g2012','-DSYNTHESIS','-s',top,'-o',top+'.vvp',
             build/'MuraxJtag.v',sim,top+'.v'],work,top+'_compile.log',env)
        run([suite/'bin/vvp.exe',top+'.vvp'],work,top+'.log',env)
        result=(work/(top+'.log')).read_text()
        if not re.search(r'PASS .*checks='+str(count)+r'\b', result):
            raise RuntimeError(result)
        print(result.splitlines()[0],flush=True)
if __name__=='__main__':
    check(Path(sys.argv[1]).resolve())
