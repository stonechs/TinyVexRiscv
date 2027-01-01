"""Compare projection-first, alternating and joint search on the relaxed F2 cut."""
import json
import sys
from f2_scope import BASE, RUNS, setup, measure, rank, remove
from f2_project import analyze, project_fit


def load(m,name):
    net=json.loads((RUNS/(name+'.json')).read_text())
    assert rank(m,net)[1]<=8
    return net


def project_then_remove(m,net,name):
    out=BASE/'cde'/name
    out.mkdir(parents=True)
    last=rank(m,net)
    net=project_fit(m,net,analyze(m,net,out),out)
    print(name,'projected',last,rank(m,net),flush=True)
    net=remove(m,net)
    net=remove(m,net,-1,160)
    print(name,'deleted',rank(m,net),flush=True)
    (out/'net.json').write_text(json.dumps(net))
    return net


def alternating(m,net):
    i=1
    while True:
        old=rank(m,net)
        net=project_then_remove(m,net,'D'+str(i))
        if rank(m,net)==old:
            return net
        assert rank(m,net)<old
        i+=1


def main(name):
    m,base=setup('relax')
    if name=='C':
        net=project_then_remove(m,base,'C')
    elif name=='D':
        net=alternating(m,load(m,'C'))
    elif name=='E':
        from f2_joint import joint
        net=joint(m,load(m,'D'))
    else:
        raise ValueError(name)
    print(name,'final',rank(m,net),flush=True)
    measure(m,net,name)


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Python assertions required')
    for stage in sys.argv[1:]:
        main(stage)
