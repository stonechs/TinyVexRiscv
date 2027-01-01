"""Screen ABC SAT-window recipes, then audit exact full-board library mappings."""
import json
from ge_map import DEFAULT, ROOT, ABC, run, mapped, extract


def recipes():
    yield 'plain',DEFAULT
    for k in (4,6,5):
        for mode in ('area','depth'):
            for choice in ('light','full'):
                part=' -a' if mode=='area' else ''
                dch=' -f' if choice=='light' else ''
                yield f'k{k}_{mode}_{choice}',(
                    'strash; &get -n; &fraig -x; &put; dc2; '
                    f'if -K {k}{part}; mfs2 -W 4 -D 80 -M 900 -a -e -v; strash; '
                    f'&get -n; &dch{dch}; &nf -R 500 -C 32 -F 8 -A 8; &put')


def sweep(key,tech):
    work=extract(key,tech,True)
    folder=max(work.glob('_tmp_yosys-abc-*/abc.script'),key=lambda f:f.stat().st_mtime_ns)
    # Use the same cell exclusions as Yosys (including Sky130 probe cells).
    read=next(s for s in folder.read_text().splitlines() if s.startswith('read_lib '))
    scripts=dict(recipes())
    lines=[read]
    for name,seq in scripts.items():
        lines+=['read_blif cpu.blif',seq,'print_stats',f'write_blif {name}.blif']
    (work/'trial.abc').write_text('\n'.join(lines)+'\n')
    run(work,[ABC,'-s','-f','trial.abc'],'trial.log')
    import re
    log=(work/'trial.log').read_text()
    areas=[float(x) for x in re.findall(r'area\s*=\s*([\d.]+)',log)]
    assert len(areas)==len(lines[1:])//4==len(scripts),log[-500:]
    scores=dict(zip(scripts,areas))
    # Fixed elements (FFs and full adders) are identical within this sweep.
    name=min(scores,key=scores.get)
    print(tech,'best',name,'ranking',sorted(scores,key=scores.get),flush=True)
    audit=ROOT/'screen'/tech
    audit.mkdir(exist_ok=True,parents=True)
    (audit/'choices.json').write_text(json.dumps(dict(key=key,abc_comb_area=scores,
                                             recipes=scripts,choice=name),indent=2))
    return name,scripts[name]


if __name__=='__main__':
    import sys
    if not __debug__:
        raise RuntimeError('Enable assertions')
    key,tech=sys.argv[1:3]
    name,script=sweep(key,tech)
    mapped(key,tech,script,'F',True,True)
