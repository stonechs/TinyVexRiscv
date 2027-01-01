"""Multi-output covers over verified RF25 semantic masks. No placement operations."""
from collections import defaultdict
import csv
from pathlib import Path
from functools import lru_cache
import json
import sys
from care_joint import span, module, yosys
from care_ports import rewrite, PORTS, FIELDS, line
from rvc_dc import Z, pred, common, classify

WIDTHS={k:w for k,w,_ in span()}
INDEX={k:int(s[1:-1].split(':')[-1]) for k,w,s in span()}
NATIVE = {'ra':15, 'rb':20, 'rd':7, 'shamt':20, 'branch':12, 'size':12, 'mulfn':12,
          'store':5, 'right':14, 'arith':30, 'shiftSign':14, 'fillDir':14, 'fillArith':30,
          'loadSign':14,'loadHalf':12,'loadByte':12,'loadWord':13,'immSign':31,
          'byReg':5,'fillMul':12,'useMul':12}
NATIVE.update({k:int(k[1:]) for k in PORTS if k.startswith('u') and k[1:].isdigit()})
NATIVE.update({k:int(k[2:]) for k in PORTS if k.startswith('im') and k[2:].isdigit() and int(k[2:])>=25})
GROUPS={'a':['ra'],'b':['rb'],'r':['rd'],'l':['low'],'j':['branch','delta','delta2'],
        'd':['loadSign','loadHalf','loadByte','loadWord','size','store'],
        'f':['shiftSign','fillArith','fillDir','byReg','right','arith','shamt'],
        'm':['mulfn','signedmul','fillMul','useMul'],'s':['shift'],'v':['src','reg','sub','zeroB','lessU'],
        'c':['ctrl','memory','load','write','slt','lo','hi'],
        'u':['u'+str(i) for i in range(12,20)],
        'p':['u'+str(i) for i in range(20,25)]+['im'+str(i) for i in range(20,25)],
        't':['u'+str(i) for i in range(25,32)]+['im'+str(i) for i in range(25,31)]+['immSign']}


def vectors(table,stage):
    # Integer bitsets index every short pattern, including zero expansions.
    with table.open() as f:
        rows=[(r['class'],int(r['input'],16),int(r[stage],16),int(r['value'],16)) for r in csv.DictReader(f)]
    assert len(rows)==49152 and all(classify(i)==op for op,i,m,v in rows)
    ops=defaultdict(int)
    for j,(op,i,m,v) in enumerate(rows):
        ops[op]|=1<<j
    def bits(col,bit):
        return int(''.join('1' if r[col]>>bit&1 else '0' for r in reversed(rows)),2)
    allrows=(1<<len(rows))-1
    wires={f'z[{i}]':bits(1,i) for i in range(2,16)}
    values={}
    for k,w,s in span():
        for i in range(w):
            b=INDEX[k]+i
            values[k,i]=(bits(2,b),bits(3,b))
    return allrows,ops,wires,values


class Cover:
    def __init__(self,table,stage='C'):
        allrows,ops,wires,self.values=vectors(table,stage)
        self.allrows=allrows
        gates={v:ops[k] for k,v in pred.items()}
        for names,sig in common:
            gates[sig]=sum(ops[k] for k in names.split())
        for n,names in [(32,'spn lw'),(34,'addi li sp lui sll lwsp mv add'),
                        (40,'spn lwsp swsp'),(42,'lw sw sub xor or and andi srl sra beq bne'),
                        (44,'addi sp sll jr jalr brk add'),(47,'addi li andi'),
                        (53,'lw sw'),(60,'sw sub xor or and'),(62,'swsp sll srl sra mv add')]:
            gates['z_'+str(n)]=sum(ops[k] for k in names.split())
        gates['execute_SHORT_INST']=allrows
        gates['(!z_31 && execute_SHORT_INST)']=ops['invalid']
        self.terms=[]
        for g,mask in gates.items():
            self.terms.append((g,'',mask))
            for s,bits in wires.items():
                if mask&bits:
                    self.terms.append((g,s,mask&bits))
        self.reused=set()

    def minimize(self,pins,share):
        ones=zeros=0
        for pin in pins:
            mask,val=self.values[pin]
            ones|=mask&val
            zeros|=mask&~val
        if ones&zeros:
            raise ValueError(('incompatible output data',pins))
        candidates=[(g,s,bits) for g,s,bits in self.terms if bits&ones and not bits&zeros]
        pending=ones
        groups=defaultdict(list)
        while pending:
            def score(t):
                g,s,b=t
                price=10+3*bool(s)+4*('&&' in g)
                if share and (g,s) in self.reused:
                    price-=6
                return ((b&pending).bit_count()/price,-len(g))
            g,s,b=max(candidates,key=score,default=('','',0))
            if not pending&b:
                return None
            pending &= ~b
            groups[s].append(g)
            self.reused.add((g,s))
        def fmt(s,gates):
            gate='('+' | '.join(sorted(gates))+')'
            return f'({gate} & {s})' if s else gate
        return ' | '.join(fmt(s,g) for s,g in sorted(groups.items())) or "1'b0"

    def render(self,rtl,profile):
        self.ports={}
        if profile.startswith('pin_'):
            text,self.ports=aliases(rtl,profile[4:])
            return text
        if profile=='base':
            return rtl
        self.reused.clear()
        mode,flags=profile.split('_')
        if not set(flags)<=GROUPS.keys():
            raise ValueError(profile)
        outputs=list(dict.fromkeys(k for f in flags for k in GROUPS[f]))
        bundles={(k,i):[(k,i)] for k in outputs for i in range(WIDTHS[k])}
        if 'g' in mode:
            for i in range(5):
                for k,j in [('ra','u'+str(15+i)),('rb','shamt'),('low','u'+str(20+i)),('low','im'+str(20+i))]:
                    if k in outputs and j in outputs:
                        bundles[k,i].append((j,i if j=='shamt' else 0))
            for i in range(25,32):
                j='im'+str(i) if i<31 else 'immSign'
                if j in outputs and 'u'+str(i) in outputs:
                    bundles['u'+str(i),0].append((j,0))
        expr={}
        for key,group in bundles.items():
            if key in expr:
                continue
            v=self.minimize(group,'q' in mode)
            if v is not None:
                for p in group:
                    expr[p]=v.replace('z',Z)
        changes={}
        for k in outputs:
            w=WIDTHS[k]
            if any((k,i) not in expr for i in range(w)):
                continue
            short='{'+','.join(expr[k,i] for i in reversed(range(w)))+'}'
            sig=PORTS[k][1]
            old=line(rtl,sig) if k in FIELDS else sig
            if k in NATIVE:
                b=NATIVE[k]
                native=f'_zz_execute_NATIVE_6[{b+w-1}:{b}]'
            elif k=='low' or k.startswith('im'):
                native='((_zz_execute_NATIVE_6[5] && !_zz_execute_NATIVE_6[2]) ? _zz_execute_NATIVE_6[11:7] : _zz_execute_NATIVE_6[24:20])'
                if k!='low':
                    b=int(k[2:])-20
                    native=f'((_zz_execute_NATIVE_6[5] && !_zz_execute_NATIVE_6[2]) ? _zz_execute_NATIVE_6[{7+b}] : _zz_execute_NATIVE_6[{20+b}])'
            else:
                native=f"(execute_SHORT_INST ? {w}'b0 : ({old}))"
            changes[k]=f'({native} | {short})'
        self.ports=changes
        return rewrite(rtl,changes)


def map_semantic(rtl,out,ports):
    # Freeze phase=MEM to keep step observable, vary the full instruction window.
    body=module(rtl,'fields')
    original=','.join(PORTS[key][1] for key,w,_ in reversed(list(span())))
    actual=','.join(ports.get(key,PORTS[key][1]) for key,w,_ in reversed(list(span())))
    body=body.replace('assign values={'+original+'};','assign values={'+actual+'};')
    body=body.replace('execute_FazyShift_state = phase;', "execute_FazyShift_state = 6'd2;")
    (out/'fields.v').write_text(body)
    yosys(out,'read_verilog fields.v; hierarchy -top fields; proc; flatten; '
          'delete -output fields/o:* fields/o:values %d; opt; clean; check -assert; '
          'synth -top fields -lut 4; write_json fields.json','fields.log')
    cells=json.loads((out/'fields.json').read_text())['modules']['fields']['cells']
    assert all(c['type'] in ('$lut','$scopeinfo') for c in cells.values())
    return sum(c['type']=='$lut' for c in cells.values())

# Alias a consumer to a bus already present in the CPU. Native and RVC
# are verified together, including opcodes with a nonstandard encoding.
def aliases(rtl,flags):
    n='_zz_execute_NATIVE_6'
    x='execute_INSTRUCTION'
    s='execute_SHORT_INST'
    z=Z
    candidate={
        'M':{'signedmul':f'({z}[13:12]==1)','useMul':z+'[13:12]','fillMul':z+'[13:12]'},
        'F':{'mulfn':'{'+z+'[13],('+z+'[12] | '+s+')}'},
        'L':{'loadSign':z+'[14]','loadHalf':z+'[12]'},
        'W':{'loadWord':f'({z}[13] | {s})','loadByte':'{('+z+'[13] | '+s+'),'+z+'[12]}'},
        'B':{'branch':'{'+n+'[14:13],('+n+'[12] | ('+s+' & '+z+'[13]))}'},
        'O':{'store':f'({n}[5] | {z}_27)'},
        'U':{'lessU':f'({z}[4] ? {z}[12] : {z}[13])'},
        'I':{'lessU':f'({n}[4] ? {n}[12] : {n}[13])'},
        'D':{'right':f'({z}[0] & (~{z}[1] | {z}[14]))'},
        'R':{'byReg':n+'[5]'},
        'S':{'shift':"{1'b0,(FazyPipeline_shiftOp && (execute_INSTRUCTION[14] || FazyPipeline_fn30 || !execute_INSTRUCTION[25]))}"},
        'H':{'fillDir':f'({z}[0] & (~{z}[1] | {z}[14]))','shiftSign':f'({z}[0] & (~{z}[1] | {z}[14]))'},
        'E':{'signedmul':f'({z}[13:12]==1)'},
        'G':{'fillMul':z+'[13:12]'},
        'K':{'useMul':z+'[13:12]'},
        'N':{'fillMul':n+'[13:12]','useMul':n+'[13:12]','signedmul':f'({n}[13:12]==1)'},
        'A':{'arith':f'({n}[30] | ({s} & {z}[10]))'},
        'V':{'sub':f'({s} ? ({z}_19 || ({z}_16 && !{z}[6] && !{z}[5])) : FazyPipeline_sub)'},
    }
    changes={}
    for flag in flags:
        if flag in 'PQTX':
            continue
        changes.update(candidate[flag])
    text=rewrite(rtl,changes)
    def setline(signal,value):
        nonlocal text
        old=line(text,signal)
        text=text.replace('  assign '+signal+' = '+old+';', '  assign '+signal+' = '+value+';')
    if 'P' in flags:
        setline('FazyPipeline_unsupported','((|execute_INSTRUCTION[31 : 26]) || execute_INSTRUCTION[14])')
    if 'Q' in flags:
        setline('FazyPipeline_major','FazyPipeline_op')
        setline('FazyPipeline_oddOp',"((FazyPipeline_major == 4'b0101) && execute_INSTRUCTION[25])")
    if 'T' in flags:
        setline('FazyPipeline_major','{{{'+z+'[6],'+z+'[4]},'+z+'[2]},('+z+'[5] ^ '+z+'[3])}')
    if 'X' in flags:
        setline('FazyPipeline_unsupported','((FazyFetch_base[1] ? (|iBus_rsp_payload_inst[15:10]) : (|iBus_rsp_payload_inst[31:26])) || '+z+'[14])')
    return text,changes
