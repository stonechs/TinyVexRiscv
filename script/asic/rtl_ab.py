"""Extract the instruction-only boundary before technology mapping (PC13, IRQ off)."""
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path
import csv
import json
import re
import subprocess
import sys

from rvc_care import env
from word_net import Diagram
from mux_space import read_gold
from rvc_dc_proof import yosys

# Use the RTL control expressions at the actual capture points. Keep raw data
# separate from its strobe; masking in the observer must not create a cut.
OBS = {
    'read': (1,'decode_arbitration_isFiring'), 'ra': (5,'_zz_execute_RS1'),
    'rb': (5,'_zz_execute_RS2'), 'write': (1,'lastStageRegFileWrite_valid'),
    'rd': (5,'lastStageRegFileWrite_payload_address'),
    'wb': (32,'lastStageRegFileWrite_payload_data'),
    'fetch': (1,'iBus_cmd_fire'), 'addr': (13,'iBus_cmd_payload_pc[12:0]'),
    'result': (32,'FazyPipeline_result'), 'advance': (1,'FazyPipeline_advance'),
    'issue': (1,'dBus_cmd_valid'), 'store': (1,'dBus_cmd_payload_wr'),
    'size': (2,'dBus_cmd_payload_size'), 'bus': (32,'dBus_cmd_payload_address'),
    'data': (32,'dBus_cmd_payload_data'), 'source': (32,'storeSource'),
    'state': (6,'newstate')
}
INPUTS={'banks':32,'pc':13,'phase':6,'rsp':1,'opA':32,'opB':32,'acc':32,'loadData':32,'pending':1}
def declarations(signals,role):
    return ','.join(f'{role} [{w-1}:0] {name}' for name,w in signals.items())

def module(gold):
    body=gold.split('module VexRiscv (',1)[1].split('endmodule',1)[0]
    # Retain the actual next-state priority chain, excluding reset.
    start=body.index('      if(when_FazyDatapath_l422) begin')
    end=body.index('\n    end\n  end\n',start)
    seq=body[start:end].replace('execute_FazyShift_state <=','newstate =')
    assert seq.count('newstate =')==4
    body=re.sub(r'^  always @\((?:pos|neg)edge.*?^  end\n','',body,flags=re.M|re.S)
    for signal,source in [('execute_FazyShift_state','phase'),('FazyFetch_base','pc'),
                          ('FazyPipeline_upper','acc[31:2]'),('FazyPipeline_lane','acc[1:0]')]:
        body,n=re.subn(r'^  reg +(\[\d+:0\]) +'+signal+r';',r'  wire \1 '+signal+' = '+source+';',body,flags=re.M)
        assert n==1
    for i,key in enumerate(['opA','opB']):
        old=f'= RegFilePlugin_regFile_spinal_port{i};'
        assert body.count(old)==1
        body=body.replace(old,'= '+key+';')
    # Inline the CPU with the normal system inputs, no debug or loader.
    body=body.split(');',1)[1]
    body=re.sub(r'^  initial begin.*?^  end\n','',body,flags=re.M|re.S)
    for reg in ['DebugPlugin_haltIt','DebugPlugin_stepIt','decode_to_execute_DO_EBREAK']:
        body,n=re.subn(r'^  reg +'+reg+r';','  wire '+reg+" = 1'b0;",body,flags=re.M)
        assert n==1
    ins="""wire iBus_cmd_ready=1, iBus_rsp_valid=rsp, iBus_rsp_payload_error=0;
    wire [31:0] iBus_rsp_payload_inst=banks, dBus_rsp_data=loadData;
    wire dBus_cmd_ready=1, dBus_rsp_ready=pending, dBus_rsp_error=0;
    wire resetCtrl_systemReset=0, debug_bus_cmd_valid=0,debug_bus_cmd_payload_wr=0;
    wire [7:0] debug_bus_cmd_payload_address=0;
    wire [31:0] debug_bus_cmd_payload_data=0;
    """
    ports=gold.split('module VexRiscv (',1)[1].split(');',1)[0]
    for decl in ports.split(','):
        if 'output ' in decl:ins+=decl.strip().replace('output ','')+';\n'
    src='module raw('+declarations(INPUTS,'input')+','+declarations({'out_'+k:w for k,(w,t) in OBS.items()},'output')+');\n'
    src+=ins+body+'\nreg [5:0] newstate; always @* begin\n newstate = phase;\n'+seq+'\nend\n'
    return src+''.join(f'assign out_{k}={t};\n' for k,(w,t) in OBS.items())+'endmodule\n'

def prepare(base,out):
    out.mkdir(parents=True,exist_ok=True)
    gold=read_gold(base)
    (out/'raw.v').write_text(module(gold))
    yosys(out,'read_verilog raw.v; hierarchy -top raw; proc; opt_expr; opt_clean; check -assert; write_json raw.json','read.log')

def extract(m,staged):
    ports,cells=m['ports'],m['cells']
    labels=defaultdict(list)
    def names(k,bits):
        for j,b in enumerate(bits):
            if isinstance(b,int):labels[b].append(k+(f'[{j}]' if len(bits)>1 else ''))
    for k,n in m['netnames'].items():names(k,n['bits'])
    def rank(n):
        return (n.startswith(('$','_zz','out_','gowin','addSub','wideMux')),
                not n.startswith(('execute_INSTRUCTION','execute_SHORT_INST','execute_IS_MUL','execute_BRANCH_CTRL','execute_SHIFT_CTRL',
                                  'execute_SRC','execute_MEMORY','memory_LOAD_DATA','execute_REGFILE_WRITE_VALID','execute_PC_OFFSET')),
                len(n),n)
    def label(b):
        return min(labels[b],key=rank)
    src=set(ports['banks']['bits']+[ports['pc']['bits'][1]])
    if staged:src.update(ports['phase']['bits']+ports['rsp']['bits'])
    driver={}
    for n,c in cells.items():
        for p,d in c['port_directions'].items():
            if d=='output':
                for k,b in enumerate(c['connections'][p]):
                    driver[b]=(n,k)
    def incoming(c,k):
        for p,d in c['port_directions'].items():
            if d=='output':continue
            ins=c['connections'][p]
            for j,w in enumerate(ins):
                if c['type'] in ('$mux','$and','$or','$not','$xor') and p!='S':
                    assert len(ins)==len(c['connections']['Y'])
                    if j!=k:continue
                yield p,j,w
    @lru_cache(None)
    def pure(b):
        if not isinstance(b,int):return b in ('0','1')
        if b in src:return True
        if b not in driver:return False
        n,k=driver[b]
        return all(pure(w) for p,j,w in incoming(cells[n],k))
    users=defaultdict(set)
    @lru_cache(None)
    def visit(b):
        if b not in driver:return
        n,k=driver[b]
        for p,j,w in incoming(cells[n],k):
            if isinstance(w,int) and pure(w):
                users[w].add((n,p,j))
            else:visit(w)
    for n,p in ports.items():
        if p['direction']=='output':
            for j,w in enumerate(p['bits']):
                if isinstance(w,int) and pure(w):users[w].add(('',n,j))
                else:visit(w)
    for w in src:users.pop(w,None)  # Direct data and state wires are not decoder outputs.
    return dict(sorted(users.items(),key=lambda r:label(r[0]))),driver,label,labels,pure

def functions(m,driver,users,pure):
    b=Diagram()
    banks=m['ports']['banks']['bits']
    inputs={w:b.node(i,0,1) for i,w in enumerate(banks)}
    inputs[m['ports']['pc']['bits'][1]]=0  # Canonical bank order. Both orders checked by SMT.
    for j,w in enumerate(m['ports']['phase']['bits']+m['ports']['rsp']['bits']):
        inputs[w]=b.node(32+j,0,1)
    inputs.update({'0':0,'1':1})
    def gate(t,*args):return b.lut(t,tuple(args))
    def reduce(t,vs):
        q=vs[0]
        for r in vs[1:]:q=gate(t,q,r)
        return q
    @lru_cache(None)
    def fn(w):
        if w in inputs:return inputs[w]
        assert pure(w)
        n,j=driver[w]
        c=m['cells'][n]
        t=c['type']
        v=c['connections']
        def arg(p):return [fn(i) for i in v[p]]
        a=arg('A')
        if t=='$mux':return gate(0xca,a[j],arg('B')[j],arg('S')[0])
        if t=='$logic_not':return gate(1,reduce(14,a))
        if t in ('$logic_or','$logic_and'):
            assert len(a)==1 and len(v.get('B',[0]))==1
        if t=='$not':return gate(1,a[j])
        if t.startswith('$reduce'):
            return reduce({'$reduce_or':14,'$reduce_bool':14,'$reduce_and':8,'$reduce_xor':6}[t],a)
        z=arg('B')
        assert len(a)==len(z)
        if t=='$sub':
            assert z==[1,0,0,0,0]
            return gate(6,a[j],gate(1,reduce(14,a[:j])) if j else 1)
        if t in ('$eq','$ne'):
            d=reduce(14,[gate(6,i,k) for i,k in zip(a,z)])
            return d if t=='$ne' else gate(1,d)
        return gate({'$and':8,'$or':14,'$logic_and':8,'$logic_or':14,'$xor':6}[t],a[j],z[j])
    roots=[fn(k) for k in users]
    return b,roots

# Probe compound controls separately. They are downstream of the pure boundary.
MIXED = [prefix+k for prefix,keys in [
    ('execute_FazySrc_', 'jalr pcAdd rs pc im fill pick upperFill useA left sub invert zeroTerm'),
    ('execute_FazyShift_', 'reverse right drain more step continue'),
    ('execute_FazyBranch_', 'compare taken'),
    ('memory_FazyDBus_', 'pick selectUpper sign'),
] for k in keys.split()]

def inject(doc,users,pure,out,mixed):
    m=doc['modules']['raw']
    cells,ports,names=m['cells'],m['ports'],m['netnames']
    def port(k,d,bits):
        assert k not in names
        ports[k]=dict(direction=d,bits=bits)
        names[k]=dict(hide_name=0,bits=bits,attributes={})
    port('decoded','output',[*users])
    port('serial','output',names['execute_FazyShift_step']['bits'][:])
    port('branch','output',names['execute_BRANCH_CTRL']['bits'][:])
    port('instruction','output',names['execute_INSTRUCTION']['bits'][:])
    extra={}
    for key in mixed:
        b,=names[key]['bits']
        assert not pure(b) and b not in extra
        extra[b]=set()
    for n,c in cells.items():
        for p,d in c['port_directions'].items():
            if d=='input':
                for j,w in enumerate(c['connections'][p]):
                    if w in extra:extra[w].add((n,p,j))
    for p,(width,_) in OBS.items():
        for j,w in enumerate(ports['out_'+p]['bits']):
            if w in extra:extra[w].add(('', 'out_'+p,j))
    assert all(extra.values())
    port('control','output',list(extra))
    points={**users,**extra}
    width=len(points)
    first=1+max(i for p in names.values() for i in p['bits'] if isinstance(i,int))
    mask=list(range(first,first+width))
    new=list(range(first+width,first+width*2))
    port('flips','input',mask)
    for idx,(b,uses) in enumerate(points.items()):
        for n,p,j in uses:
            bits=cells[n]['connections'][p] if n else ports[p]['bits']
            assert bits[j]==b
            bits[j]=new[idx]
            if not n:names[p]['bits'][j]=new[idx]
        cells['observe_xor_'+str(idx)]=dict(hide_name=0,type='$xor',
            parameters={k:format(v,'032b') for k,v in [('A_WIDTH',1),('B_WIDTH',1),
                    ('Y_WIDTH',1),('A_SIGNED',0),('B_SIGNED',0)]},
            port_directions={'A':'input','B':'input','Y':'output'},
            connections={'A':[b],'B':[mask[idx]],'Y':[new[idx]]},attributes={})
    (out/'probe.json').write_text(json.dumps(doc))
    return extra

def observer(out,count,mixed):
    width=count+len(mixed)
    top='module check('+declarations(INPUTS,'input')+f',input [{width-1}:0] flips, output [{width-1}:0] values, output [5:0] events,output [5:0] error,output bad, output [31:0] inst);\n'
    for i in (0,1):
        ins=[f'.{k}({k})' for k in INPUTS]
        for k,(w,_) in OBS.items():
            top+=f'wire [{w-1}:0] {k}{i};\n'
            ins.append(f'.out_{k}({k}{i})')
        if not i:
            top+='wire serial; wire [1:0] branch;\n'
            ins += [f".flips({width}'b0)",'.serial(serial)','.branch(branch)',
                    f'.decoded(values[{count-1}:0])',f'.control(values[{width-1}:{count}])','.instruction(inst)']
        else:ins.append('.flips(flips)')
        top+=f'raw u{i}('+','.join(ins)+');\n'
    top+="""
    wire id=rsp && (phase==0 || phase==2 || phase==3);
    wire ex=!rsp && phase==4;
    wire iter=!rsp && phase[5] && serial;
    wire mem=!rsp && phase==2;
    wire target=!rsp && phase==3 && |branch;
    wire boot=!rsp && phase==0;
    assign events={boot,target,mem,iter,ex,id};
    wire run=ex||iter;
    wire commit=mem||target;
    assign error[0]=id && (read0!=read1 || (read0 && (ra0!=ra1 || rb0!=rb1)));
    assign error[1]=(id||run) && state0!=state1;
    assign error[2]=run && (advance0!=advance1 || result0[31:2]!=result1[31:2] ||
                              (advance0 && result0[1:0]!=result1[1:0]));
    assign error[3]=run && (issue0!=issue1 || (issue0 && (store0!=store1 || bus0!=bus1 ||
           size0!=size1 || (store0 && (data0!=data1 || source0!=source1)))));
    assign error[4]=commit && (write0!=write1 || (write0 && (rd0!=rd1 || wb0!=wb1)));
    assign error[5]=(commit||boot) && (fetch0!=fetch1 || (fetch0 && addr0!=addr1));
    assign bad=|error;
    endmodule
    """
    (out/'observe.v').write_text(top)
    cmd=('read_json probe.json; read_verilog observe.v; hierarchy -top check; '
         'proc; flatten; opt; clean; check -assert; write_smt2 -stbv model.smt2')
    with (out/'check.log').open('w') as f:
        subprocess.run(['yosys','-p',cmd],cwd=out,env=env(),stdout=f,stderr=subprocess.STDOUT,check=True)

EVENTS=['ID','EX','ITER','MEM','REDIRECT','BOOT']

class Solver:
    def __init__(self,out):
        self.p=subprocess.Popen(['z3','-in'],env=env(),stdin=subprocess.PIPE,
                                stdout=subprocess.PIPE,text=True)
        self.send('(set-logic QF_BV)')
        self.send((out/'model.smt2').read_text())
        self.send('(declare-fun s () |check_s|)(assert (|check_h| s))')
    def send(self,t):
        self.p.stdin.write(t+'\n')
    def test(self,t):
        self.send('(push 1)(assert '+t+')(check-sat)')
        self.p.stdin.flush()
        v=self.p.stdout.readline().strip()
        if v not in ('sat','unsat'):raise ValueError(v)
        self.send('(pop 1)')
        return v=='sat'
    def stop(self):
        self.send('(exit)')
        self.p.stdin.close()
        assert self.p.wait()==0

def verify(s,b,y):
    # Independently compare every BDD against the unmodified side of the RTL.
    s.send('(define-fun word () (_ BitVec 32) (ite (= ((_ extract 1 1) (|check_n pc| s)) #b0) '
           '(|check_n banks| s) (concat ((_ extract 15 0) (|check_n banks| s)) '
           '((_ extract 31 16) (|check_n banks| s)))))')
    s.send('(define-fun domain () (_ BitVec 39) (concat (ite (|check_n rsp| s) #b1 #b0) (|check_n phase| s) word))')
    seen={0:'false',1:'true'}
    def expr(n):
        if n not in seen:
            i,l,h=b.nodes[n]
            s.send(f'(define-fun d{n} () Bool (ite (= ((_ extract {i} {i}) domain) #b1) {expr(h)} {expr(l)}))')
            seen[n]=f'd{n}'
        return seen[n]
    tests=[f'(xor {expr(r)} (= ((_ extract {i} {i}) (|check_n values| s)) #b1))' for i,r in enumerate(y)]
    assert not s.test('(or '+' '.join(tests)+')')
    print('all bits both halfword orientations: PASS',flush=True)

def phases(out,b,y,mulroot,mixed):
    n=len(y)+len(mixed)
    s=Solver(out)
    verify(s,b,y)
    rows=[]
    bad='(|check_n bad| s)'
    def flip(mask):return f'(= (|check_n flips| s) (_ bv{mask} {n}))'
    def area(mask):return f'(= (bvand (|check_n flips| s) (_ bv{(1<<n)-1-mask} {n})) (_ bv0 {n}))'
    assert not s.test(f'(and {bad} {flip(0)})')
    def bit(k,i):return f'(= ((_ extract {i} {i}) (|check_n {k}| s)) #b1)'
    def sample(name,cond):
        s.send('(push 1)(assert '+cond+')')
        assert s.test('true'),name
        s.send('(assert '+bad+')')
        row=[]
        for i in range(n):
            s.send('(push 1)(assert '+flip(1<<i)+')')
            var=bit('values',i)
            row.append(('0' if s.test('(not '+var+')') else '')+('1' if s.test(var) else '') or 'X')
            s.send('(pop 1)')
        # Check arbitrary simultaneous changes, not only one-bit perturbations.
        inactive=sum(1<<i for i in range(n) if row[i]=='X')
        if s.test(area(inactive)):
            # Release bits greedily in fixed order, never treat
            # independent insensitivity as a simultaneous guarantee.
            released=0
            for i in range(n):
                if row[i]!='X':continue
                if s.test(area(released | (1<<i))):
                    row[i]='R'
                    print(name,'retain',i,'for joint safety',flush=True)
                else:released|=1<<i
            inactive=released
        assert not s.test(area(inactive)),name
        print(name,sum(r!='X' for r in row[:len(y)]),sum(r!='X' for r in row[len(y):]),'joint PASS',flush=True)
        s.send('(pop 1)')
        return row
    for j,name in enumerate(EVENTS):
        rows.append(sample(name,bit('events',j)))
    mul=bit('values',y.index(mulroot))
    for what,kind in [('SHIFT','(not '+mul+')'),('MUL',mul)]:
        for ending in [False,True]:
            more=bit('values',len(y)+mixed.index('execute_FazyShift_continue'))
            cond='(and '+bit('events',2)+' '+kind+' '+(('(not '+more+')') if ending else more)+')'
            rows.append(sample(what+('_LAST' if ending else '_MORE'),cond))
    for i,key in enumerate(rows[2]):
        assert set(key)-{'X','R'}==set(''.join(t[i] for t in rows[6:]))-{'X','R'}
    if len(y)==72:
        # MUL x1,x2,x3. The PC increment selector and the short bit feed
        # an AND in wideMux_35_I0. Keeping either low suppresses the effect.
        for phase in (34,32):
            s.send('(push 1)(assert (not (|check_n rsp| s)))')
            for k,w,v in [('banks',32,0x023100b3),('phase',6,phase),('pc',13,0),
                          ('opA',32,0),('opB',32,0),('acc',32,0)]:
                s.send(f'(assert (= (|check_n {k}| s) (_ bv{v} {w})))')
            for mask in [1<<11,1<<65,(1<<11)|(1<<65)]:
                assert s.test(f'(and {bad} {flip(mask)})')==(mask.bit_count()==2)
            s.send('(pop 1)')
        print('MUL individual vs simultaneous counterexample: PASS')
    s.stop()
    return rows

DETAIL=['SHIFT_MORE','SHIFT_LAST','MUL_MORE','MUL_LAST']

def emit(folder,name,header,items):
    with (folder/(name+'.csv')).open('w',encoding='utf-8',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(header.split())
        w.writerows(items)

def pack(sets):
    # A lane may serve two functions only when their phase sets are disjoint.
    # If this matches the largest population, it also attains a lower bound
    # for this fixed set of functions and this phase-only sharing rule.
    counters=Counter(j for mask in sets.values() for j in mask)
    peak=max(counters,key=counters.get)
    lanes=[[k] for k,v in sets.items() if peak in v]
    remaining=[k for k,v in sets.items() if peak not in v and v]
    for k in sorted(remaining,key=lambda k:-len(sets[k])):
        legal=[lane for lane in lanes if all(sets[r].isdisjoint(sets[k]) for r in lane)]
        assert legal,k
        min(legal,key=lambda lane:(len(lane),-sum(len(sets[r]) for r in lane))).append(k)
    assert len(lanes)==max(counters.values())
    return lanes

def report(out,m,us,extra,driver,label,labels,b,y,rows,mixed):
    dest=out/'report'
    dest.mkdir(exist_ok=True)
    # Preserve both source expressions and aliases. A bit of an immediate can
    # also feed a register address or be consumed as a PC displacement.
    lines=(out/'raw.v').read_text().splitlines()
    def expression(q):
        key=label(q)
        if not key.startswith('$'):return key
        n,_=driver[q]
        src=m['cells'][n]['attributes']['src']
        lo,a,hi,z=map(int,re.fullmatch(r'raw.v:(\d+)\.(\d+)-(\d+)\.(\d+)',src).groups())
        assert lo==hi
        return lines[lo-1][a-1:z-1]
    def groups(invert):
        g={}
        for i,r in enumerate(y):
            inv=b.lut(1,(r,))
            if invert and inv in g:g[inv].append(i)
            else:g.setdefault(r,[]).append(i)
        return g
    exact,comp=groups(False),groups(True)
    def index(g,prefix):
        return {i:f'{prefix}{k:02}' for k,ii in enumerate(g.values()) for i in ii}
    fids,pids=index(exact,'F'),index(comp,'P')
    def tid(i):return f'D{i:02}' if i<len(us) else f'C{i-len(us):02}'
    def polarity(i):
        return '+' if y[i] in comp else '-'
    def kind(i):
        deps=b.deps(y[i])
        if min(deps)>=32:return 'state'
        return 'instruction' if max(deps)<32 else 'combined'
    fields=' '.join(EVENTS+DETAIL)
    outputs=[]
    for i,q in enumerate(us):
        aliases=sorted(a for a in labels[q] if a.startswith(('execute_INSTRUCTION[','FazyRegFile_','lastStageRegFileWrite_payload_address','execute_PC_OFFSET[','execute_LOW_IMM[','dBus_cmd_payload_size[')))
        outputs.append([tid(i),fids[i],pids[i],polarity(i),kind(i),expression(q),' '.join(aliases),
                        len(us[q]),' '.join(map(str,sorted(b.deps(y[i])))),*[r[i] for r in rows]])
    emit(dest,'outputs','bit function pair polarity kind expression aliases pins depends_on '+fields,outputs)
    emit(dest,'controls','bit control pins '+fields,
         [[tid(i),k,len(extra[q]),*[r[i] for r in rows]] for i,(k,q) in enumerate(zip(mixed,extra,strict=True),len(us))])
    sinks=[]
    for i,q in enumerate(us):
        for n,p,k in sorted(us[q]):
            if n:
                cell=m['cells'][n]
                dests=[label(w) for t,d in cell['port_directions'].items() if d=='output'
                       for w in cell['connections'][t] if isinstance(w,int)]
                src=cell['attributes'].get('src','')
            else:dests=[p];src='capture'
            sinks.append([tid(i),n or 'observation',p,k,src,' '.join(dests)])
    emit(dest,'consumers','bit cell pin offset source output',sinks)
    phase_counts=[];lanes=[]
    for g,ids,mode in [(exact,fids,'exact'),(comp,pids,'with_inversion')]:
        sets={ids[ii[0]]:{j for j,r in enumerate(rows[:len(EVENTS)]) if any(r[i]!='X' for i in ii)}
              for ii in g.values()}
        designs={'all':sets}
        with_instr={ids[ii[0]] for ii in g.values() if kind(ii[0])!='state'}
        if len(with_instr)<len(sets):
            designs['without_state_only']={a:s for a,s in sets.items() if a in with_instr}
        for scope,plan in designs.items():
            assignment=pack(plan)
            for k,lane in enumerate(assignment):
                lanes.append([scope,mode,k,*[next((u for u in lane if t in sets[u]),'') for t in range(len(EVENTS))]])
            print(scope,mode,len(plan),'distinct,',len(assignment),'phase slots')
    emit(dest,'slots','scope mode slot '+' '.join(EVENTS),lanes)
    for name,r in zip(EVENTS+DETAIL,rows,strict=True):
        active=[i for i in range(len(y)) if r[i]!='X']
        rec=[name,len(active),len({fids[i] for i in active}),len({pids[i] for i in active}),
             *[len({fids[i] for i in active if kind(i)==category}) for category in ('instruction','combined','state')],
             sum(r[i]=='01' for i in active),sum(r[i]!='X' for i in range(len(y),len(r)))]
        phase_counts.append(rec)
        print(*rec)
    emit(dest,'phases','stage live distinct with_inversion instruction combined state both_values downstream',phase_counts)
    # Keep only BDD nodes reachable from the exported roots.
    nodes=[None,None]
    lookup={0:0,1:1}
    def intern(q):
        if q not in lookup:
            k,l,h=b.nodes[q]
            node=[k,intern(l),intern(h)]
            lookup[q]=len(nodes)
            nodes.append(node)
        return lookup[q]
    roots={tid(i):intern(r) for i,r in enumerate(y)}
    (dest/'functions.json').write_text(json.dumps({'roots':roots,'nodes':nodes},separators=(',',':'))+'\n')

def run(base,out,staged):
    prepare(base,out)
    doc=json.loads((out/'raw.json').read_text())
    m=doc['modules']['raw']
    us,driver,label,labels,pure=extract(m,staged)
    b,y=functions(m,driver,us,pure)
    assert not set(y).intersection({0,1})
    short=b.lut(7,(b.node(0,0,1),b.node(1,0,1)))
    assert all(not set(range(16,32)).intersection(b.deps(b.lut(8,(r,short)))) for r in y)
    mixed=[k for k in MIXED if not pure(m['netnames'][k]['bits'][0])]
    print(out,'boundary, unique',len(us),len(set(y)),flush=True)
    extra=inject(doc,us,pure,out,mixed)
    observer(out,len(us),mixed)
    rows=phases(out,b,y,y[list(us).index(m['netnames']['execute_IS_MUL']['bits'][0])],mixed)
    (out/'rows.json').write_text(json.dumps(rows))
    report(out,m,us,extra,driver,label,labels,b,y,rows,mixed)

if __name__=='__main__':
    if len(sys.argv) not in (3,4) or len(sys.argv)==4 and sys.argv[3]!='--stage':
        sys.exit('usage: rtl_ab.py RTL_DIR OUTPUT_DIR [--stage]')
    base,out=map(Path,sys.argv[1:3])
    run(base,out,len(sys.argv)>3 and sys.argv[3]=='--stage')
