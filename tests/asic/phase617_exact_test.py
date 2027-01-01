"""Check the bounded support solver and the saved V6.1.7 paired-search experiments."""
from pathlib import Path
from itertools import combinations
import hashlib
import json
import random
import re
import sys

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'script/asic'))
from phase617_exact import choose,Net,TOP,RUN,PNR,physical,write_candidate


def cover():
    rng=random.Random(12)
    for _ in range(240):
        n=rng.randrange(1,12)
        rows=[rng.randrange(1<<n) for j in range(rng.randrange(20))]
        fit=choose(rows,4)
        expected=any(all(c & sum(bits) for c in rows)
                     for bits in combinations([1<<j for j in range(n)],min(n,4)))
        assert (fit is not None)==expected,(fit,rows)
        if fit is not None:
            assert len(fit)<=4 and all(any(c>>j&1 for j in fit) for c in rows)
    print('240 hitting-set checks passed')


def digest(key):
    data=(RUN/key/'audit'/PNR/'MuraxV4.vo').read_bytes()
    return hashlib.sha256(re.sub(rb'^//Created Time:.*\n',b'',data,flags=re.M)).hexdigest()


def artifacts():
    for k in ('N','P','Q','QW','QB','R','S35','S36','T'):
        folder=RUN/k/'audit'
        ports=physical(folder)
        assert max(map(max,ports))<=8 and len(sum(ports,[]))==10
        assert 'SUCCESS!' in (folder/'sinks.log').read_text()
        text=(folder/PNR/'MuraxV4.tr').read_text()
        setup,hold=map(int,re.findall(r'Numbers of (?:Setup|Hold) Violated Endpoints>:(\d+)',text))
        assert not hold and (not setup or k=='Q')
    assert digest('N')==digest('L1')
    assert digest('T')==digest('R')
    raw=(RUN/'L1/F2.v').read_text().replace('__H__','/')
    plans=json.loads((TOP/'P/plans.json').read_text())
    assert len(plans)==2
    for i,edits in enumerate(plans):
        assert edits==json.loads((TOP/'P'/str(i)/'edits.json').read_text())
        assert sum(x is None for x in edits.values())==1
        for fit in edits.values():
            if fit:
                pins,init=fit
                assert 1<=len(pins)<=4 and 0<=init<1<<(1<<len(pins))
        raw=write_candidate(raw,Net(raw),edits)
    assert raw==(RUN/'P/F2.v').read_text().replace('__H__','/')
    print('9 post-route proofs, RF paths, timing records and P replay passed')


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    cover()
    if '--artifacts' in sys.argv:artifacts()
