"""Re-enable the F2 checks for each removed encoding on routed decoders."""
import csv
import subprocess
import sys
from f2_scope import BASE, RUNS, env
from rtl_d_care import yosys


def audit(stage):
    src=(RUNS/stage/'audit/compare.v').read_text()
    out=BASE/('excluded_'+stage)
    out.mkdir(exist_ok=True)
    assert src.count('wire supported = native_ok || atto_normal;')==1
    src=src.replace('wire supported = native_ok || atto_normal;',
                    'wire supported = native_ok || compressed_ok;')
    (out/'orig.v').write_text(src)
    yosys(out,'read_verilog orig.v; hierarchy -top compare; proc; flatten; opt; '
          'check -assert; write_smt2 -wires -stbv orig.smt2','orig.log')
    codes=(BASE/'atto/removed.hex').read_text().splitlines()
    assert len(set(codes))==len(codes)==364
    query=['(set-logic QF_BV)',(out/'orig.smt2').read_text(),
           '(declare-fun s () |compare_s|)(assert (|compare_h| s))(assert (|compare_n fail| s))',
           '(define-fun h () (_ BitVec 16) (ite (|compare_n half| s) '
           '((_ extract 31 16) (|compare_n banks| s)) ((_ extract 15 0) (|compare_n banks| s))))']
    events={'id':['read','state'],'ex':['acc','state','io'],'mem':['write'],'fetch':['pc']}
    checks={'difference':'true'}
    for phase,names in events.items():
        for name in names:
            checks[phase+'_'+name]=f'(and (|compare_n c.{phase}| s) (|compare_n c.{name}_diff| s))'
    for h in codes:
        query.append(f'(push)(assert (= h #x{h}))(check-sat)')
        for cond in list(checks.values())[1:]:
            query.append(f'(push)(assert {cond})(check-sat)(pop)')
        query.append('(pop)')
    p=subprocess.run(['z3','-in'],input='\n'.join(query)+'\n',text=True,env=env(),
                     stdout=subprocess.PIPE,check=True)
    data=p.stdout.splitlines()
    assert len(data)==len(checks)*364 and set(data)<={'sat','unsat'}
    rows=[data[j:j+len(checks)] for j in range(0,len(data),len(checks))]
    assert all((row[0]=='sat')==('sat' in row[1:]) for row in rows)
    answers=[row[0] for row in rows]
    with (out/'result.csv').open('w',newline='') as f:
        w=csv.writer(f)
        w.writerow(['encoding',*checks])
        w.writerows([code,*row] for code,row in zip(codes,rows,strict=True))
    print(stage,'SAT',answers.count('sat'),'UNSAT',answers.count('unsat'),
          {h:answers[codes.index(h)] for h in ['0000','9002']},flush=True)


if __name__=='__main__':
    for name in sys.argv[1:]:
        audit(name)
