"""Minimize total support and then per-field support unions and row edits."""
from relation_inputs import *
from pysat.formula import IDPool
from pysat.examples.rc2 import RC2Stratified

def choose(groups,rows):
    s = Sat()
    a,p,u,ca,left = side(s,groups,rows)
    b,q,v,cb,right = side(s,groups,rows)
    diff = [s.xor(x,y) for x,y in zip(p,q)]
    f = WCNF()
    var = IDPool().id
    active = sorted({i for r in rows for t in r['D'] for i in t})
    print(names(active),flush=True)
    # A single selector per alternative, all false selects the ABC reference.
    toggles = {i:{} for i in active}
    for k,r in enumerate(rows):
        choices0 = [var(('row',k,j)) for j in range(len(r['D']))]
        for x,y in itertools.combinations(choices0,2):
            f.append([-x,-y])
        for i in active:
            choices1 = [x for x,t in zip(choices0,r['D']) if i in t]
            if choices1:
                z = toggles[i][k] = var(('toggle',k,i))
                f.append([-z]+choices1)
                for x in choices1:
                    f.append([-x,z])
    support = {i:[var(('use',i,j)) for j in range(33)] for i in active}
    # Charge each input once per field, then break ties by number of edited rows.
    unit = len(rows)+1
    primary = (33*len(active)+1)*unit
    for k,r in enumerate(rows):
        for j in range(len(r['D'])):
            f.append([-var(('row',k,j))],weight=1)
    for j in range(33):
        used = set()
        for i in active:
            use = var(('any',labels[i].split('[')[0],j))
            if use not in used:
                f.append([-use],weight=unit)
                used.add(use)
            x = support[i][j]
            f.append([-x,use])
            f.append([-x],weight=primary)
    mode = 'C+R+R00'
    compare = {i:(left(mode,i),right(mode,i),s.xor(u[i],v[i])) for i in active}
    count = 0
    while True:
        with RC2Stratified(f) as rc:
            chosen = set(rc.compute())
            bound = rc.cost
        count += 1
        if count%10==1:print(count,bound,len(f.hard),flush=True)
        done = True
        for i in active:
            def flip(keys):
                return -s.join(-keys[k] for k,x in toggles[i].items() if x in chosen)
            l,r,neq = compare[i]
            bad = s.join([l,r,s.xor(neq,s.xor(flip(ca),flip(cb)))])
            # Collect several necessary inequalities for this one candidate.
            keep = {j for j,x in enumerate(support[i]) if x in chosen}
            def fails(drop):
                return s.sat(bad,*[-x for j,x in enumerate(diff) if j not in drop])
            while fails(set(range(33))-keep):
                done = False
                witness = s.selected(diff)
                for j in sorted(witness):
                    if j in witness and fails(witness-{j}):
                        witness = s.selected(diff)
                assert witness and fails(witness)
                model = set(s.db.get_model())
                changes = [support[i][j] for j in sorted(witness)]
                for keys in (ca,cb):
                    for k,x in toggles[i].items():
                        if keys[k] in model:
                            changes.append(-x if x in chosen else x)
                f.append(changes)
                keep.update(witness)
        if done:
            break
    for k,r in enumerate(rows):
        r['E'] = next((t for j,t in enumerate(r['D']) if var(('row',k,j)) in chosen),[])
    print('optimum',(bound//primary,(bound%primary)//unit),sum(bool(r['E']) for r in rows),flush=True)
    (out/'new_e.json').write_text(json.dumps(rows))
    (out/'new_use.json').write_text(json.dumps({i:[j for j,x in enumerate(support[i]) if x in chosen] for i in active}))
    measure(groups,rows,'new_final')

if __name__=='__main__':
    choose(groups_all(),json.loads((out/'d.json').read_text()))
