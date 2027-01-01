"""Minimum supporting input coordinates of a two-copy SAT comparison."""
def project(s,bad,delta):
    def conflict(ignored):
        return s.sat(bad,*[-d for j,d in enumerate(delta) if j not in ignored])
    assert not conflict(set())
    if not s.sat(bad):return set(range(len(delta))),set(range(len(delta))),[]
    singles={i for i in range(len(delta)) if not conflict({i})}
    from functools import lru_cache
    examples=[]
    constraints=[]
    while True:
        # A difference forces at least one retained coordinate. Solve this
        # lower bound exactly, then try to refute it with a fresh SAT pair.
        @lru_cache(None)
        def cover(todo):
            if not todo:return ()
            e=min(todo,key=lambda j:len(constraints[j]))
            return min((tuple(sorted((i,)+cover(tuple(k for k in todo if i not in constraints[k]))))
                        for i in sorted(constraints[e])),key=lambda t:(len(t),t))
        drop=singles-set(cover(tuple(range(len(constraints)))))
        if not conflict(drop):break
        witness=s.selected(delta)
        for i in sorted(witness):
            if i in witness and conflict(witness-{i}):witness=s.selected(delta)
        assert len(witness)>1 and witness<=drop
        constraints.append(witness)
        examples.append('+'.join(str(i) for i in sorted(witness)))
    return singles,drop,examples
def fmt(free,n):
    return ''.join('X' if i in free else 'K' for i in reversed(range(n)))
