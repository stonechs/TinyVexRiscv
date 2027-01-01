"""Replay the two keep choices on fresh Gowin builds, including depth rejection."""
import json
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'script/fpga'))
from c4_keep import Sweep
from joint8 import ROOT, U, context, metrics, save
from joint8_choices import combine, index
from joint8_search import repair, fold


def test_joint8():
    m, net, _ = context('D2')
    assert metrics(m, net)['depth'] == 9
    try:
        save(m, net, 'invalid', 'D2')
    except ValueError as exc:
        assert 'exceeds eight' in str(exc)
    else:
        raise AssertionError('D6 is not depth-safe')
    guard = repair(m, net)
    base = fold(m, guard)
    assert metrics(m, guard)['luts'] == 171
    assert metrics(m, base)['luts'] == 169
    assert m.evaluate(guard)[2] == m.evaluate(base)[2]
    runs = ROOT/'D2/runs'
    fast = json.loads((runs/'fast.json').read_text())
    with TemporaryDirectory(dir=ROOT) as tmp:
        work = Path(tmp)
        for name in ['D2', 'Bool']:
            shutil.copytree(U/name, work/'unified'/name)
        shutil.copytree(ROOT/'raw', work/'raw')
        s = Sweep(work)
        for source, key, start in [('E25', 'c20', base), ('E09', 'c14', fast)]:
            keep = json.loads((U/source/'keep.json').read_text())
            s.run(source, set(keep['kept']))
            trial, steps = combine(m, start, index(m, work/'unified'/source))
            assert m.evaluate(start)[2] == m.evaluate(trial)[2]
            assert json.loads(json.dumps(trial)) == json.loads((runs/(key+'.json')).read_text())
            assert steps == json.loads((runs/(key+'_score.json')).read_text())['detail']['steps']
            assert metrics(m, trial)['depth'] == 8
            print('PASS', source, key, flush=True)


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Enable assertions')
    test_joint8()
