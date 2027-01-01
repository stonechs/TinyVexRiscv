"""Port-by-port local observability on the routed baseline, independently of RTL names."""
import csv
from collections import Counter, defaultdict
from pathlib import Path
import sys
from care_ports import cone


def release(table, pins, inputs, current):
    # A candidate is legal only if all combinations of changed pins and
    # arbitrary non-decode inputs keep the receiver's truth value identical.
    def index(pattern):
        return sum(((pattern>>b)&1)<<i for b,i in enumerate(inputs))
    fixed=index((1<<len(inputs))-1)
    def safe(mask):
        free=index(mask)
        for row in range(1<<len(pins)):
            if row&fixed!=index(current):
                continue
            for other in range(1<<len(pins)):
                if ((other^row)&~free)==0 and ((table>>row)^(table>>other))&1:
                    return False
        return True
    return max((m for m in range(1<<len(inputs)) if safe(m)),key=int.bit_count)


def audit(folder):
    v,pc,g,users=cone(folder)
    recv=defaultdict(list)
    for w,sinks in users.items():
        for pin in sinks:
            name,port=pin.rsplit('/',1)
            recv[name].append((port,w))
    counts=Counter()
    with (folder/'local.csv').open('w',newline='') as f:
        writer=csv.writer(f)
        writer.writerow(['consumer','port','source','care or released rows','key, low bit first'])
        for name,entries in sorted(recv.items()):
            prim,pp=v.cells[name]
            if prim=='SDPB':
                for port,w in entries:
                    idx=int(w.rsplit('[',1)[1][:-1])
                    k='rd' if port=='ADA' else ('ra' if idx<20 else 'rb')
                    assert (port=='ADA' and 7<=idx<=11) or (port=='ADB' and 15<=idx<=24)
                    writer.writerow([name,port,w,k,'RTL'])
                    counts['RF']+=1
                continue
            if prim=='MUX2_LUT5':
                assert len(entries)==1 and entries[0][0]=='I1'
                assert name.rsplit('_',1)[-1] in ('38','41','62')
                writer.writerow([name,*entries[0],'delta','RTL'])
                counts['PC']+=1
                continue
            assert prim.startswith('LUT')
            _,pins,func=v.logic[pp['F']]
            inputs=sorted(int(p[1:]) for p,w in entries)
            key=' '.join(f'I{i}' for i in inputs)
            free=[release(func,pins,inputs,r) for r in range(1<<len(inputs))]
            for b,i in enumerate(inputs):
                rows=[str(j) for j,mask in enumerate(free) if mask>>b&1]
                writer.writerow([name,f'I{i}',pins[i],' '.join(rows) or 'never',key])
                counts['conditional' if rows else 'retain']+=1
    assert sum(counts.values())==278
    print(len(recv),'receivers',dict(counts))


if __name__=='__main__':
    audit(Path(sys.argv[1]))
