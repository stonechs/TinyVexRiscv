"""Cross-check the same eliminations on J1, L1 and L without changing board parameters."""
from phase617_exact import *

def combine(base,dest,keys):
    if (RUN/dest).exists() or (TOP/dest).exists():
        raise FileExistsError(f'Use a fresh experiment name: {dest}')
    raw=(RUN/base/'F2.v').read_text().replace('__H__','/')
    trial=raw
    for key in keys:
        if key in ('mux35','mux36'):
            # Compare the two consumer refits separately on R.
            tap=CPU+'wideMux_'+key[3:]+'_I0'
            plan,=[p for p in json.loads((TOP/'P/plans.json').read_text()) if tap in p]
            trial=write_candidate(trial,Net(trial),{tap:plan[tap]})
            continue
        group,suffix=key.split(':',1)
        plans=json.loads((TOP/group/'plans.json').read_text())
        edits,=[plan for plan in plans if plan.get(CPU+suffix,False) is None]
        trial=write_candidate(trial,Net(trial),edits)
    print(dest,base,keys,flush=True)
    prove(expanded(REF/'audit')[0],Net(trial),TOP/dest)
    export(dest,trial)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    combine(sys.argv[1],sys.argv[2],sys.argv[3:])
