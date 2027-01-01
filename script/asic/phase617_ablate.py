"""Independent logical groups within C, with fixed board settings and full sink proof."""
from phase617_check import check
from phase617_opt import PhaseCut,emit
from phase617 import *

def partial(key):
    m=PhaseCut()
    net=json.loads((RUN/'C/net.json').read_text())
    groups={
        'I':['execute_FazySrc_im','execute_FazySrc_im_4'],
        'W':['wideMux_35_I1_5','wideMux_36_I1_6','wideMux_35_I1_7'],
        'S':['n8687_12','n8687_17','execute_FazySrc_rs_10','execute_FazySrc_rs_12']}
    changed=set()
    for group,names in groups.items():
        for suffix in names:
            w=CPU+suffix
            q=m.names.get(w,w)
            if q not in net or list(m.net[q])!=net[q]:changed.add(q)
            if group not in key:net[q]=m.net[q]
    assert all(k in changed or list(v)==list(net[k]) for k,v in m.net.items())
    m.evaluate(net)
    emit(m,net,key)
    route(key)
    check(key)

if __name__=='__main__':
    for key in sys.argv[1:]:
        assert key in ('IW','IS','WS','I','W','S')
        partial(key)
