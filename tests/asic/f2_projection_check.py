"""Check all 57 compressed projections with the pinned Atto bitset implementation."""
import ast
from functools import lru_cache
from pathlib import Path
import subprocess
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'script/asic'))
from f2_project import Projection, read_a
from f2_scope import BDD, BASE


def check():
    sys.path.insert(0,str((BASE/'atto/script/rvc').resolve()))
    from analyze import U, X
    # Avoid the unrelated Gowin/PLA and benchmark imports of inputs.py.
    source=subprocess.check_output(['git','show',BDD+':script/rvc/inputs.py'])
    tree=ast.parse(source)
    tree.body=[n for n in tree.body if isinstance(n,ast.FunctionDef)
               and n.name in ('cols','project','compact','supports')]
    atto={'ALL':65535,'X':X}
    exec(compile(tree,'inputs.py','exec'),atto)
    m,net=read_a()
    b=m.b
    p=Projection(b)

    @lru_cache(None)
    def bits(r):
        if r<2:
            return U if r else 0
        i,l,h=b.nodes[r]
        assert i<16
        return (X[i]&bits(h)) | (~X[i]&bits(l))

    for i,y in enumerate(m.evaluate(net)[2]):
        c=b.lut(8,(m.care[i],m.ct))
        on,off=b.lut(8,(c,y)),b.lut(2,(c,y))
        choices=p.supports(on,off)
        for j in range(16,32):
            on,off=p.drop(on,j),p.drop(off,j)
        a,z=bits(on),bits(off)
        assert not a&z
        masks=atto['supports'](a,z)
        assert masks==sorted(sum(1<<j for j in use) for use,_,_ in choices),i
        for use,x,y0 in choices:
            mask=sum(1<<j for j in use)
            for projected,original in [(x,a),(y0,z)]:
                compact=atto['compact'](original,mask)
                for j in range(16):
                    if not mask>>j&1:
                        compact|=compact<<(1<<j)
                assert compact==bits(projected),i
    print('Atto bitset support and projection cross-check PASS',len(m.outputs))


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Python assertions required')
    check()
