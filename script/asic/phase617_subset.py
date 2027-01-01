"""K. Remove one rewrite at a time from H/J. No clock or placement changes."""
from phase617_cross import *

def variant(key):
    # 1..4: wideMux operand, upperFill, load selection, multiply index 0.
    paths=sorted((WORK/'cross').glob('*/edits.json'),key=lambda p:int(p.parent.name))
    assert len(paths)==4
    if key[0] in 'JL':
        tail=list((WORK/'probe/trial').glob('*/edits.json'))
        assert len(tail)==1
        paths+=tail
    if key[0]=='L':
        amount=sorted((WORK/'probe/amount').glob('*/edits.json'),key=lambda p:int(p.parent.name))
        assert len(amount)==4
        paths+=amount
    assert key[0] in 'HJL' and key[1] in '1234' and len(key)==2
    edits={}
    for i,path in enumerate(paths,1):
        if i!=int(key[1]):
            update=json.loads(path.read_text())
            assert not set(update).intersection(edits)
            edits.update(update)
    raw=(RUN/'G/F2.v').read_text().replace('__H__','/')
    raw=write_candidate(raw,Net(raw),edits)
    print('candidate',key,flush=True)
    try:prove(expanded(REF/'audit')[0],Net(raw),WORK/'subset'/key)
    except subprocess.CalledProcessError:
        if 'proof did fail' not in (WORK/'subset'/key/'sinks.log').read_text():raise
        print('incompatible',key,flush=True)
        return
    export(key,raw)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    for key in sys.argv[1:]:variant(key)
