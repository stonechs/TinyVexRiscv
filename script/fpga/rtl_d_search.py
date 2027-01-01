"""D3 full control cut, D4 joint-care resubstitution. Keep the RF input pins."""
from rtl_d_model import *
from symbol_share import merge

def reduce_cut(m,net,key):
    if key=='d3':
        return search(m,net,-3,1,70)
    if key=='d4':
        alt=isolated(m,False)
        if len(alt)<len(net):net=alt
        net=search(m,net,-3,1,80)
        return merge(m,net,1,1,7)
    for direction,extra in [(3,1),(-2,2),(-3,2)]:
        net=search(m,net,direction,extra,100)
        net=merge(m,net,extra,-1,9)
    return net


def run(key,src=None):
    m=Cut('mapped','exact' if key.startswith('d3') else 'joint')
    net=json.loads(Path('build/'+src+'.json').read_text()) if src else m.net
    print('start',key,len(net)+34,flush=True)
    net=reduce_cut(m,net,key)
    v,d,y=m.evaluate(net)
    print('end',key,len(net)+34,'changed',m.check(y),'rf',max(d[f'o{i}'] for i in m.rf))
    store('build/'+key+'.json',net)

if __name__=='__main__':run(*sys.argv[1:])
