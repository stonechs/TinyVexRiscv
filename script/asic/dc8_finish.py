"""Re-fit internal nodes on the best ordered care experiment and factor LUT windows."""
import json

from dc8_search import setup, rank, remove, compatible
from dc8_care import RUNS
from joint8 import save
from joint8_search import faster
from rtl_d_windows import optimize


def finish():
    m, _ = setup('E')
    net = json.loads((RUNS/'dcE.json').read_text())
    print('E',rank(m,net),flush=True)
    # D6 SAT cascade factoring on 3/4/5-node windows. Compare each output
    # after composition, since individual internal freedoms are not additive.
    trial = optimize(m, net, True)
    result = compatible(m,trial,rank(m,net))
    if result:
        net = result[1]
    print('windows',rank(m,net),flush=True)
    save(m,net,'dcWin','D2',mask='E')
    net = remove(m,net,-1,160)
    save(m,net,'dcF','D2',mask='E')
    short = faster(m, net)
    if compatible(m,short,rank(m,net)):
        save(m,short,'dcShort','D2',mask='E')


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Enable assertions')
    finish()
