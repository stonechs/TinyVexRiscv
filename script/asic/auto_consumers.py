"""B: derive capture predicates and the Boolean difference of each decode bit.

The only phase assumptions are the state6 encoding and the CPU bus contract.
Keep the physical captures even when later instructions might overwrite them.
"""
import csv, subprocess
from auto_decode import DEC, anchors, dump, port, run, stateful, wires, env
from copy import deepcopy

EVENTS = ('ID','EX','ITER','MEM','REDIRECT','BOOT')
# The two halves of a MEM/ID cycle see different RAM values.
EDGE = ('rise','rise','rise','fall','fall','fall')


def probe(out, m, inside, roots, users, names, *, serial=None, branch=None):
    banks, half, phase = anchors(m)
    ports = m['ports']
    inputs = {k:x['bits'] for k,x in ports.items() if x['direction']=='input'}
    rsp = inputs['iBus_rsp_valid']
    comb = dict(attributes={},ports={},netnames={},cells={})
    # Cut every register and synchronous RAM. The two copies share Q and
    # environmental inputs. Export capture pins, not internal instance names.
    ext = {b for bits in inputs.values() for b in bits}
    sinks, raw = [], []
    def tap(bits):
        start=len(raw)
        raw.extend(bits)
        return f'@[{len(raw)-1}:{start}]' if len(bits)>1 else f'@[{start}]'
    def observe(name, edge, value, guard="1'b1"):
        sinks.append(dict(index=len(sinks),name=name,edge=edge,value=value,enable=guard))
    def active(c,pin):
        return ('' if int(c['parameters'][pin+'_POLARITY'],2) else '!')+tap(c['connections'][pin])
    for n,c in m['cells'].items():
        if n in inside:continue
        if not stateful(c):
            comb['cells'][n] = deepcopy(c)
            continue
        v,t=c['connections'],c['type']
        ext.update(w for _,_,w in wires(c,'output') if isinstance(w,int))
        if t=='$mem_v2':
            param=c['parameters']
            num=lambda k:int(param[k],2)
            rd,wr,width,ab=map(num,['RD_PORTS','WR_PORTS','WIDTH','ABITS'])
            if (num('RD_CLK_ENABLE')!=(1<<rd)-1 or num('WR_CLK_ENABLE')!=(1<<wr)-1 or
                set(v['RD_SRST']+v['RD_ARST'])!={'0'} or
                set(v['RD_CLK']+v['WR_CLK'])!=set(inputs['io_mainClk'])):
                raise ValueError('Unsupported RAM clock/reset')
            mem=param['MEMID'].lstrip('\\')
            for i in range(rd):
                edge='rise' if num('RD_CLK_POLARITY')>>i&1 else 'fall'
                observe(f'{mem}.read{i}',edge,tap(v['RD_ADDR'][i*ab:(i+1)*ab]),tap([v['RD_EN'][i]]))
            for i in range(wr):
                edge='rise' if num('WR_CLK_POLARITY')>>i&1 else 'fall'
                mask=v['WR_EN'][i*width:(i+1)*width]
                for j,e in enumerate(dict.fromkeys(mask)):
                    data=[b for b,k in zip(v['WR_DATA'][i*width:(i+1)*width],mask) if k==e]
                    observe(f'{mem}.write{i}.{j}',edge,tap(v['WR_ADDR'][i*ab:(i+1)*ab]+data),tap([e]))
            continue
        if t not in ('$dff','$dffe','$adff','$adffe','$sdff','$sdffe','$sdffce'):
            raise ValueError(t)
        edge='rise' if int(c['parameters']['CLK_POLARITY'],2) else 'fall'
        en=active(c,'EN') if 'EN' in v else "1'b1"
        d=tap(v['D'])
        for pin in ['ARST','SRST']:
            if pin not in v:continue
            reset=active(c,pin)
            val=c['parameters'][pin+'_VALUE']
            d=f"({reset} ? {len(val)}'b{val} : {d})"
            if t!='$sdffce':en=f'({reset} || {en})'
        observe('FF.'+names.get(v['Q'][0],n),edge,d,en)
    # The interface defines which pins constitute a transaction. Unknown
    # external outputs remain observable, never silently treated as don't-care.
    for k,x in ports.items():
        if x['direction']!='output':continue
        edge='fall' if k.startswith('iBus_cmd_') else 'rise'
        guard="1'b1"
        if k.startswith('iBus_cmd_payload_'):
            guard=tap(ports['iBus_cmd_valid']['bits'])
        if k.startswith('dBus_cmd_payload_') or k=='storeSource':
            guard=tap(ports['dBus_cmd_valid']['bits'])
            if k in ('dBus_cmd_payload_data','storeSource'):
                guard+=' && '+tap(ports['dBus_cmd_payload_wr']['bits'])
        observe('port.'+k,edge,tap(x['bits']),guard)
    # No scalar bit is introduced twice, even if it is an alias in the RTL.
    special=banks+[half]+phase+rsp
    if len(set(special))!=len(special) or not set(special)<=ext:
        raise ValueError('Overlapping phase/PC/instruction ports')
    other=sorted(ext-set(special))
    for k,bits in [('banks',banks),('half',[half]),('phase',phase),('rsp',rsp),
                   ('other',other),('decoded',roots)]:
        port(comb,k,'input',bits)
    # Optional invariants always refer to the unperturbed copy. The reference
    # instruction remains stable from EX through iteration and redirect.
    iter_guard = ' && a'+tap(serial)[1:] if serial else ''
    redirect_guard = ' && (|a'+tap(branch)[1:]+')' if branch else ''
    port(comb,'pins','output',raw)
    dump(out/'consumer.json',{'modules':{'Consumer':comb}})
    dump(out/'consumers.json',dict(observations=sinks,other=[names.get(w,str(w)) for w in other],
        pins=[names.get(w,str(w)) if isinstance(w,int) else w for w in raw]))
    # Inputs that are fixed by the board when running. Keep both data-bus
    # response values and all operand, accumulator and other register values.
    fixed={'resetCtrl_systemReset':0,'resetCtrl_mainClkReset':0,'debug_bus_cmd_valid':0,
           'iBus_rsp_payload_error':0,'dBus_rsp_error':0,
           'iBus_cmd_ready':1,'dBus_cmd_ready':1}
    live=' && '.join(f"(other[{other.index(b)}]==1'b{val})"
                      for k,val in fixed.items() for b in inputs[k])
    n=len(roots)
    text=f"""module check(input [31:0] banks,input half,rsp,input [5:0] phase,
 input [{len(other)-1}:0] other,input [{n-1}:0] flips,output [{n-1}:0] values,
 output [5:0] events,output [{len(sinks)-1}:0] changed,output bad);
 wire [{len(raw)-1}:0] a,b;
 {DEC} decoder(.banks(banks),.half(half),.decoded(values));
 Consumer ref0(.banks(banks),.half(half),.rsp(rsp),.phase(phase),.other(other),.decoded(values),.pins(a));
 Consumer trial(.banks(banks),.half(half),.rsp(rsp),.phase(phase),.other(other),.decoded(values^flips),.pins(b));
 wire operating={live};
 wire id=rsp && (phase==0 || phase==2 || phase==3);
 wire ex=phase==4;
 wire iter=phase[5]{iter_guard};
 wire mem=!rsp && phase==2;
 wire redirect=!rsp && phase==3{redirect_guard};
 wire boot=!rsp && phase==0;
 assign events={{boot,redirect,mem,iter,ex,id}} & {{6{{operating}}}};
 wire rise=|events[2:0];
 wire fall=|events[5:3];
"""
    for s in sinks:
        a,b=(s['enable'].replace('@',z) for z in 'ab')
        v,w=(s['value'].replace('@',z) for z in 'ab')
        text+=f" assign changed[{s['index']}]={s['edge']} && ((({a})!=({b})) || (({a}) && ({v}!={w})));\n"
    text+=" assign bad=|changed;\nendmodule\n"
    (out/'check.v').write_text(text)
    run(out,'consumer','read_verilog -lib +/gowin/cells_sim.v; read_json consumer.json; '
        'hierarchy -check -top Consumer; check -assert; write_verilog -noattr consumer.v')
    run(out,'model','read_verilog -defer +/gowin/cells_sim.v; read_verilog cpu.v consumer.v check.v; '
        'hierarchy -check -top check; proc; flatten; opt; check -assert; write_smt2 -stbv model.smt2')
    return sinks


class Solver:
    def __init__(self,out):
        self.p=subprocess.Popen(['z3','-in'],env=env(),stdin=subprocess.PIPE,
                                stdout=subprocess.PIPE,text=True)
        self.send('(set-logic QF_BV)')
        self.send((out/'model.smt2').read_text())
        self.send('(declare-fun s () |check_s|)(assert (|check_h| s))')

    def send(self,s):
        self.p.stdin.write(s+'\n')

    def test(self,cond):
        self.send('(push 1)(assert '+cond+')(check-sat)')
        self.p.stdin.flush()
        r=self.p.stdout.readline().strip()
        if r not in ('sat','unsat'):raise RuntimeError(r)
        self.send('(pop 1)')
        return r=='sat'

    def close(self):
        self.send('(exit)')
        self.p.stdin.close()
        if self.p.wait():raise RuntimeError('Z3 failed')


def analyze(out,m,inside,roots,users,names):
    sinks=probe(out,m,inside,roots,users,names)
    z=Solver(out)
    n=len(roots)
    def bit(k,i):
        return f'(= ((_ extract {i} {i}) (|check_n {k}| s)) #b1)'
    def allowed(mask):
        return f'(= (bvand (|check_n flips| s) (_ bv{(1<<n)-1-mask} {n})) (_ bv0 {n}))'
    def flip(i):
        return f'(= (|check_n flips| s) (_ bv{1<<i} {n}))'
    bad='(|check_n bad| s)'
    matrix=[dict(index=i,name=names.get(w,f'bit_{w}'),loads=len(users[w])) for i,w in enumerate(roots)]
    pairs=[]
    try:
        if z.test(f'(and {allowed(0)} {bad})'):raise ValueError('Unmodified miter differs')
        for j,stage in enumerate(EVENTS):
            z.send(f"(push 1)(assert {bit('events',j)})")
            if not z.test('true'):raise ValueError('Unreachable '+stage)
            z.send(f'(assert {bad})')
            free=0
            for i,row in enumerate(matrix):
                if i%16==0:print(stage,'checking',i,flush=True)
                z.send(f'(push 1)(assert {flip(i)})')
                if z.test('true'):
                    matches=[s['index'] for s in sinks if s['edge']==EDGE[j] and z.test(bit('changed',s['index']))]
                    if not matches:raise ValueError('Unclassified difference')
                    pairs.extend((stage,i,k,sinks[k]['name']) for k in matches)
                    row[stage]='used'
                else:
                    free|=1<<i
                    row[stage]='X'
                z.send('(pop 1)')
            if z.test(allowed(free)):
                mask=0
                for i,row in enumerate(matrix):
                    if not free>>i&1:continue
                    if z.test(allowed(mask|1<<i)):row[stage]='retain'
                    else:mask|=1<<i
                free=mask
            if z.test(allowed(free)):raise ValueError('Unsafe phase mask '+stage)
            print(stage,'used',sum(row[stage]=='used' for row in matrix),
                  'joint X',free.bit_count(),'UNSAT',flush=True)
            z.send('(pop 1)')
    finally:z.close()
    with (out/'stages.csv').open('w',newline='') as f:
        wr=csv.DictWriter(f,fieldnames=list(matrix[0]),lineterminator='\n')
        wr.writeheader()
        wr.writerows(matrix)
    with (out/'effects.csv').open('w',newline='') as f:
        wr=csv.writer(f,lineterminator='\n')
        wr.writerow(['stage','output','endpoint','consumer'])
        wr.writerows(pairs)
    return matrix
