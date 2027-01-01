"""Archive proofs and recheck the independent/free masks with a second SAT engine."""
from sat_io import *
from tables import normal,ctrl
import json,collections
def audit():
    s=Sat()
    s.db.delete()
    s.db=Solver(name='glucose42',bootstrap_with=[[1]])
    bad=s.load('audit')['bad']
    f=[s.ports[f'flip[{i}]'] for i in bits]
    w=[s.ports[f'w[{i}]'] for i in range(32)]
    pins=readcsv('pins')
    keys=domain(s,w,normal)
    result=[];cases=[];singles=[]
    freq=collections.Counter()
    for j,(r,key) in enumerate(zip(pins,keys)):
        row=[r[k] for k in ['组','指令','追加条件']]
        data=json.loads((work/f'row{j}.json').read_text())
        seed=set(data['seed'])
        kept=set(data['keep'])
        one=set(map(int,data['single']))
        free=set(bits)-one
        assert seed<=kept<=free
        assert s.sat(key) and not s.sat(key,bad,*[-v for v in f])
        # Block all known forbidden subsets. Any remaining mismatch refutes completeness.
        guard=s.new()
        known=[]
        for i,model in data['single'].items():known.append(([int(i)],model))
        for indices,model in known+data['conflicts']:
            chosen=set(indices)
            trial=[v if i in chosen else -v for i,v in enumerate(f)]
            witness=[]
            for k,n,x in zip(['w','ra','rb','rc','rd','pc'],[32,32,32,32,32,12],model[:-1],strict=True):
                witness.extend(s.ports[f'{k}[{i}]']*(1 if int(x,16)>>i&1 else -1) for i in range(n))
            witness.append(s.ports['carry']*(1 if model[-1] else -1))
            assert s.sat(key,bad,*trial,*witness)
            s.db.add_clause([-guard]+[-f[i] for i in chosen])
            if len(chosen)>1:
                assert chosen<=free and not chosen<=kept
                for i in chosen:
                    assert not s.sat(key,bad,*[-f[b] for b in bits if b not in chosen-{i}])
                cases.append(row+[len(chosen),names(chosen),names(chosen-kept),*model])
            else:singles.append(row+[names(chosen),*model])
        assert not s.sat(key,bad,guard)
        s.db.add_clause([-guard])
        for mask in (seed,kept):
            assert not s.sat(key,bad,*[-f[i] for i in bits if i not in mask])
        add=(kept-seed)&set(range(54))
        freq.update(labels[i] for i in add)
        result.append(row+[r['W取值数'],len(seed),len(seed)+len(add),names(add),
            textmask(free).replace('.','K'),textmask(kept).replace('.','K'),
            ''.join('X' if i in kept else c for i,c in zip(range(85,53,-1),r['Y'])),
            len(data['conflicts'])])
    save('joint','组 指令 追加条件 W取值数 原控制X 联合控制X 新增控制位 单独86 联合86 分离后Y 冲突数'.split(),result)
    witness='W ra rb rc rd pc12_1 carry'.split()
    save('conflicts','组 指令 追加条件 阶数 最小冲突 集内锁定位'.split()+witness,cases)
    save('sensitive','组 指令 追加条件 单翻敏感位'.split()+witness,singles)
    print('Glucose PASS',len(result),len(singles),len(cases),freq)
if __name__=='__main__':audit()
