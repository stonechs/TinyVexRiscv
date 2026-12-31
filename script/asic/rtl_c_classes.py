"""C2: subdivide the original RTL EX observation, including all other opcodes."""
from rtl_ab import Solver,prepare,extract,inject,observer,MIXED,Path,sys,csv,json

def analyze(base,out):
    prepare(base,out)
    doc=json.loads((out/'raw.json').read_text())
    m=doc['modules']['raw']
    us,_,label,_,pure=extract(m,False)
    us=dict(sorted(us.items(),key=lambda r:label(r[0])))
    assert len(us)==72
    inject(doc,us,pure,out,MIXED)
    observer(out,len(us),MIXED)
    s=Solver(out)
    ids=list(csv.DictReader(Path('docs/asic_reports/asic_v6.1.2_rtl_ab/instruction/outputs.csv').open()))
    s.send('(assert (= (|check_n events| s) (_ bv2 6)))')
    s.send('(define-fun op () (_ BitVec 7) ((_ extract 6 0) (|check_n inst| s)))')
    s.send('(define-fun f () (_ BitVec 3) ((_ extract 14 12) (|check_n inst| s)))')
    def eq(*codes):return '(or '+' '.join(f'(= op (_ bv{v} 7))' for v in codes)+')'
    def bit(i):return f'(= ((_ extract {i} {i}) (|check_n values| s)) #b1)'
    conds={'mul':bit(49),'shift':bit(25),'load':eq(3),'store':eq(35),
           'branch':eq(99),'jump':eq(103,111),'upper':eq(23,55),
           'logic':'(and '+eq(19,51)+' (or (= f #b100) (= f #b110) (= f #b111)))',
           'alu':eq(19,51),'other':'true'}
    seen='false'
    with (out/'classes.csv').open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(['group','positions','functions',*[r['bit'] for r in ids],*MIXED])
        for key,expr in conds.items():
            s.send(f'(push 1)(assert (and {expr} (not {seen})))')
            seen=f'(or {seen} {expr})'
            assert s.test('true')
            s.send('(assert (|check_n bad| s))')
            assert not s.test('(= (|check_n flips| s) (_ bv0 96))')
            row=[]
            for i in range(96):
                if i<72 and ids[i]['EX']=='X':
                    row.append('X')
                    continue
                s.send(f'(push 1)(assert (= (|check_n flips| s) (_ bv{1<<i} 96)))')
                row.append(('0' if s.test('(not '+bit(i)+')') else '')+('1' if s.test(bit(i)) else '') or 'X')
                s.send('(pop 1)')
            # Only mark a bit X after checking the entire released set.
            def clash(mask):
                return s.test(f'(= (bvand (|check_n flips| s) (_ bv{(1<<96)-1-mask} 96)) (_ bv0 96))')
            if clash(sum(1<<i for i,r in enumerate(row) if r=='X')):
                released=0
                for i in sorted(range(96),key=lambda j:j>=72 or ids[j]['EX']!='X'):
                    if row[i]!='X':continue
                    if clash(released|(1<<i)):row[i]='R'
                    else:released|=1<<i
                assert not clash(released)
            count=sum(r!='X' for r in row[:72])
            unique=len({v['function'] for v,t in zip(ids,row) if t!='X'})
            print(key,count,unique,flush=True)
            w.writerow([key,count,unique,*row])
            f.flush()
            s.send('(pop 1)')
    s.stop()

if __name__=='__main__':
    analyze(*map(Path,sys.argv[1:]))
