"""Publish native refinements or check the published table with Glucose."""
from split_dc import *
from fine_tables import run_projection
from fine_verify import check


def load_groups():
    raw = json.loads((work/'native-dc.json').read_text())
    groups = [(j,[(tuple(p),v,inv) for p,v,inv in c],n,set(m)) for j,c,n,m in raw]
    delta = []
    k = 0
    for j,c,n,old in refined():
        remaining = n
        while remaining:
            i,conds,count,mask = groups[k]
            assert i==j and conds[:len(c)]==c and old<=mask and 0<count<=remaining
            if old!=mask:
                assert j>=42
                delta.append([pins[j]['组'],pins[j]['指令'],describe(c),describe(conds[len(c):]),
                              names(mask-old),count,count*len(mask-old)])
            remaining -= count
            k += 1
    assert k==len(groups)
    print('changed words / extra X',sum(r[-2] for r in delta),sum(r[-1] for r in delta))
    return groups,delta


if __name__=='__main__':
    groups,delta = load_groups()
    if sys.argv[1:]==['--check']:
        check(groups,'native')
        assert [list(r.values()) for r in readcsv('native_delta')]==[list(map(str,r)) for r in delta]
    elif not sys.argv[1:]:
        run_projection(groups,'native','fine_support')
        save('native_delta','组 指令 上轮条件 本轮追加条件 本轮新增X 编码数 新增位置数'.split(),delta)
    else:
        raise SystemExit('usage: native_tables.py [--check]')
