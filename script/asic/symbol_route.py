"""Restore the fixed 73 output wires and run unchanged Gowin placement + STA."""
from pathlib import Path
import sys
from symbol_fit import Symbolic,parse
from word_audit import compose,run,audit,verify,check
from word_proof import prove

def build(base,ref,table,src,folder):
    m=Symbolic(ref,table)
    dest=folder.with_suffix('.v')
    count=compose(m,ref,parse(src),1,dest)
    run(base,folder,dest)
    stats=audit(folder,base)
    out=folder/'audit'
    changed=verify(m,out,count,1)
    print('RF25 slack',stats[-3],flush=True)
    if stats[-3]>=0:
        check(out,16,'rvc',True)
    else:
        print('RF25 failed',flush=True)
    return changed

if __name__=='__main__':
    base,ref,table,src,folder=map(Path,sys.argv[1:6])
    changed=build(base,ref,table,src,folder)
    if len(sys.argv)>6:
        prove(ref,Path(sys.argv[6]),folder/'audit','symbolic' if changed else 'strict')
