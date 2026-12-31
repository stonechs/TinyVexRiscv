"""D3 full control cut, D4 joint-care resubstitution. Keep the RF input pins."""
from rtl_d_model import *
from symbol_share import merge

def run(key,src=None):
    m=Cut('mapped','exact' if key.startswith('d3') else 'joint')
    net=json.loads(Path('build/'+src+'.json').read_text()) if src else m.net
    print('start',key,len(net)+34,flush=True)
    if key=='d3':
        net=search(m,net,-3,1,70)
    elif key=='d4':
        net=isolated(m,False)
        if src and len(net)>=len(json.loads(Path('build/'+src+'.json').read_text())):
            net=json.loads(Path('build/'+src+'.json').read_text())
        net=search(m,net,-3,1,80)
        net=merge(m,net,1,1,7)
    else:
        for direction,extra in [(3,1),(-2,2),(-3,2)]:
            net=search(m,net,direction,extra,100)
            net=merge(m,net,extra,-1,9)
    v,d,y=m.evaluate(net)
    print('end',key,len(net)+34,'changed',m.check(y),'rf',max(d[f'o{i}'] for i in m.rf))
    store('build/'+key+'.json',net)

if __name__=='__main__':run(*sys.argv[1:])
