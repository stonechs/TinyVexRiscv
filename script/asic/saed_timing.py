"""Pre-layout SAED32 comparison using compact CCS at a fixed 64 ps slew.

This is a lumped-load estimate, not signoff STA. Preserve both clock edges.
All external memories (including the separate RF) have assumed timing.
"""
from collections import defaultdict
from functools import lru_cache
from bisect import bisect_right
import hashlib
import json
import math
from pathlib import Path
import re

from nangate45 import LIBRARIES, CPU, TOP

SLEW = 0.064
VDD = 0.75
READ = 0.50
SETUP = 0.20
LOAD = 5.0
PERIOD = 40.0


def table(group, key):
    data = re.search(r'\b'+key+r'\s*\((.*?)\)\s*;', group, re.S)[1]
    return [float(v) for v in re.findall(r'[-+]?\d*\.?\d+(?:[eE][-+]?\d+)?', data)]


def interpolate(axis, values, x):
    if len(axis) != len(values):
        raise ValueError('Bad Liberty table size')
    if len(axis)==1:
        return values[0]
    i = min(len(axis)-2, max(0, bisect_right(axis,x)-1))
    f = (x-axis[i])/(axis[i+1]-axis[i])
    return values[i]+f*(values[i+1]-values[i])


def lookup(group, x, y):
    xs, vals = table(group,'index_1'), table(group,'values')
    if 'index_2' in group:
        ys = table(group,'index_2')
        vals = [interpolate(ys, vals[i:i+len(ys)], y) for i in range(0,len(vals),len(ys))]
    return interpolate(xs, vals, x)


def crossing(params, curves, load, rise):
    """Integrate C dV/I from the current peak to the 50% voltage crossing.

    Use positive voltage travel for either output polarity. Each normalized
    half-curve runs from the peak outward. fF * V / microampere gives ns.
    """
    initial, peak, voltage, time, left, right = params
    start = voltage if rise else VDD-voltage
    forward = start < VDD/2
    span = VDD-start if forward else start
    stop = abs(VDD/2-start)/span
    end = 0.0 if forward else abs(initial)
    high = abs(peak)
    profile = curves[int(right if forward else left)]
    current = [high]+[end+(high-end)*v for v in profile]+[end]
    dt = 0.0
    for i,(a,b) in enumerate(zip(current,current[1:])):
        part = min(1.0,stop*10-i)
        if part <= 0:
            break
        b = a+(b-a)*part
        if min(a,b)<=0:
            raise ValueError('Invalid CCS current')
        inv = math.log(b/a)/(b-a) if abs(b-a)>1e-10 else 1/a
        dt += load*span*part*inv/10
    return time+dt if forward else time-dt


def blocks(text, name):
    # This reader is intentionally scoped to the SHA-pinned SAED32 revision.
    pattern = (r'^(?P<indent>[ \t]*)'+name+r'\s*\(([^)]*)\)\s*\{'
               r'(.*?)^(?P=indent)\}')
    for m in re.finditer(pattern,text,re.M|re.S):
        yield m[2].strip(' "'),m[3]


def read_lib(lib, used):
    raw = lib.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=LIBRARIES['saed32']['sha256']:
        raise ValueError('Unexpected SAED32 Liberty revision')
    text = raw.decode('latin1').replace('\r','')
    curves = {int(i):[float(x) for x in data.split(',')] for i,data in
              re.findall(r'curve_y\((\d+),\s*\\?\s*"([^"]+)"\)',text)}
    templates = {n:(table(t,'index_1'),table(t,'index_2'))
                 for n,t in blocks(text[:text.index('\n \tcell (')],'compact_lut_template') if n.startswith('c_ccs_drv_')}
    cells = {}
    for name in sorted(used):
        token = '\n \tcell ('+name+') {'
        i = text.index(token)+len(token)
        body = text[i:text.index('\n}',i)]
        caps = defaultdict(list)
        arcs = defaultdict(list)
        checks = defaultdict(list)
        for pin,p in blocks(body,'pin'):
            if 'direction : "input"' in p:
                caps[pin]
            for _,rx in blocks(p,'receiver_capacitance'):
                for _,g in blocks(rx,r'receiver_capacitance[12]_(?:rise|fall)'):
                    caps[pin].append(lookup(g,SLEW,1.0))
            for _,t in blocks(p,'timing'):
                src = re.search(r'related_pin\s*:\s*"([^"]+)"',t)
                if not src:
                    continue
                related = src[1]
                typ = re.search(r'timing_type\s*:\s*"([^"]+)"',t)
                kind = typ[1] if typ else 'combinational'
                if kind.startswith(('setup_','hold_')):
                    for _,g in blocks(t,r'(?:rise|fall)_constraint'):
                        checks[kind.split('_')[0]].append(lookup(g,SLEW,SLEW))
                    continue
                if kind not in ('combinational','rising_edge','falling_edge'):
                    continue
                for _,g in blocks(t,r'receiver_capacitance[12]_(?:rise|fall)'):
                    caps[related].append(lookup(g,SLEW,1.0))
                for edge in ('rise','fall'):
                    for template,g in blocks(t,'compact_ccs_'+edge):
                        xs,ys = templates[template]
                        data = table(g,'values')
                        if len(data)!=6*len(xs)*len(ys):
                            raise ValueError((name,pin,template))
                        i = xs.index(SLEW)*len(ys)*6
                        times = [crossing(data[i+6*j:i+6*j+6],curves,y,edge=='rise')
                                 for j,y in enumerate(ys)]
                        arcs[pin].append((related,ys,times))
        if not arcs or any(not v for k,v in caps.items() if k not in ('SETB','RSTB','CLK')):
            raise ValueError((name, list(arcs), [k for k,v in caps.items() if not v]))
        cells[name] = ({k:sum(v)/len(v) for k,v in caps.items() if v}, dict(arcs),
                       {k:max(v) for k,v in checks.items()})
    if set(cells)!=used:
        raise ValueError('Missing SAED32 cells: '+str(used-set(cells)))
    return cells


def estimate(modules, lib, soc):
    """Analyze setup and hold between synchronous interfaces, with no exceptions."""
    cpu, board = modules[CPU], modules[TOP]
    cells = []
    loads = defaultdict(float)
    launch, sinks, drivers = {}, [], {}
    outside = set()
    external = set()
    if soc:
        inst, = [c for c in board['cells'].values() if c['type']==CPU]
        ports,aliases = {},{}
        for pin,p in cpu['ports'].items():
            for x,y in zip(p['bits'],inst['connections'][pin],strict=True):
                if isinstance(x,int):
                    if x in ports and ports[x]!=y:
                        aliases[y] = ports[x]
                    else:
                        ports[x] = y
                elif p['direction']=='output' and isinstance(y,int):
                    aliases[y] = x
        ports = {x:aliases.get(y,y) for x,y in ports.items()}
        for n,c in board['cells'].items():
            if c['type']!=CPU:
                cells.append((n,c['type'],{pin:[aliases.get(x,x) for x in ws]
                                           for pin,ws in c['connections'].items()}))
    else:
        ports = {}
    for n,c in cpu['cells'].items():
        def local(w):
            return ports.get(w,('cpu',w)) if isinstance(w,int) else w
        cells.append(('cpu/'+n,c['type'],{p:list(map(local,v)) for p,v in c['connections'].items()}))
    clk = local(cpu['ports']['io_mainClk']['bits'][0])

    def start(w, edge, delay, pin):
        if not isinstance(w,str):
            launch[w] = (edge, delay, pin)

    def capture(ws, edge, pin, setup=SETUP, hold=0.0, load=LOAD):
        for i,w in enumerate(ws):
            if not isinstance(w,str):
                sinks.append((w,edge,setup,hold,f'{pin}[{i}]'))
                loads[w] += load

    if not soc:
        for pin,p in cpu['ports'].items():
            if pin.startswith(('iBus_','dBus_','storeSource')):
                if p['direction']=='input':
                    for i,w in enumerate(p['bits']):
                        start(local(w),'F' if pin.startswith('iBus_rsp') else 'R',READ,f'{pin}[{i}]')
                else:
                    capture(list(map(local,p['bits'])),'F' if pin.startswith('iBus_') else 'R',pin)

    inv = {c['Y'][0] for _,k,c in cells if k.startswith('INV') and c['A']==[clk]}
    for n,k,c in cells:
        if k=='$scopeinfo':
            continue
        if k=='$mem_v2':
            if set(c['RD_CLK']+c['WR_CLK'])!={clk}:
                raise ValueError('Unexpected RF clock')
            for i,w in enumerate(c['RD_DATA']):
                start(w,'R',READ,f'RF.Q[{i}]')
            for pin in ('RD_ADDR','RD_EN','WR_ADDR','WR_DATA','WR_EN'):
                capture(list(dict.fromkeys(c[pin])), 'R' if pin.startswith('RD') else 'F','RF.'+pin)
        elif k=='SP':
            clock, = c['CLK']
            if clock!=clk and clock not in inv:
                raise ValueError('Unexpected SP clock')
            edge = 'F' if clock in inv else 'R'
            for i,w in enumerate(c['DO']):
                start(w,edge,READ,f'{n}.Q[{i}]')
            for pin in ('AD','CE','WRE','DI'):
                capture(c[pin],edge,n+'.'+pin)
        elif k in ('PLLVR','GW_JTAG'):
            continue
        else:
            caps,outputs,checks=lib[k]
            for pin,cap in caps.items():
                if pin in c:
                    loads[c[pin][0]] += cap
            if checks:
                if c['CLK']!=[clk]:
                    raise ValueError('Unexpected FF clock')
                edge = 'F' if k.startswith('DFFN') else 'R'
                capture(c['D'],edge,n+'.D',checks['setup'],checks['hold'],0)
            for pin,arcs in outputs.items():
                if pin in c:
                    drivers[c[pin][0]] = (n,k,c,arcs,edge if checks else None)

    @lru_cache(None)
    def trace(w):
        if w in launch:
            edge,t,p = launch[w]
            return {edge:((t,[p]),(t,[p]))}
        if w not in drivers:
            if not isinstance(w,str):
                external.add(w)
            return {}
        n,k,c,arcs,ff = drivers[w]
        delay = defaultdict(list)
        for pin,x,y in arcs:
            if loads[w]>x[-1] or loads[w]<x[0]:
                outside.add(w)
            delay[pin].append(interpolate(x,y,loads[w]))
        found = {}
        for pin,delays in delay.items():
            src = {ff:((0,[]),(0,[]))} if ff else trace(c[pin][0])
            for e,pair in src.items():
                low,high = pair
                mark = n+':'+k+'/'+pin
                a = low[0]+min(delays),low[1]+[mark]
                b = high[0]+max(delays),high[1]+[mark]
                if e in found:
                    a = min(a,found[e][0])
                    b = max(b,found[e][1])
                found[e] = a,b
        return found

    setup,hold = {},{}
    counted = 0
    for w,edge,s,h,pin in sinks:
        times = trace(w)
        counted += bool(times)
        for e,(early,late) in times.items():
            key = e+edge
            half = edge!=e
            need = late[0]+s
            margin = early[0]-h+(PERIOD/2 if half else 0)
            if key not in setup or need>setup[key]['required_ns']:
                setup[key] = dict(required_ns=need,period_ns=need*(2 if half else 1),
                                  slack_ns=PERIOD/(2 if half else 1)-need,path=late[1]+[pin])
            if key not in hold or margin<hold[key]['slack_ns']:
                hold[key] = dict(slack_ns=margin,path=early[1]+[pin])
    if set(setup)!={'RR','RF','FR','FF'}:
        raise ValueError('Missing clock edge groups')
    worst = max(setup,key=lambda k:setup[k]['period_ns'])
    return dict(critical=worst,setup=setup,hold=hold,setup_mhz=1000/setup[worst]['period_ns'],
                min_hold_ns=min(r['slack_ns'] for r in hold.values()),extrapolated=len(outside),
                endpoints=counted,untraced_inputs=len(external))


def timing(netlist, lib):
    modules = json.loads(netlist.read_bytes())['modules']
    rf, = [c['parameters'] for c in modules[CPU]['cells'].values() if c['type']=='$mem_v2']
    if (rf['RD_CLK_ENABLE'],rf['RD_CLK_POLARITY'],rf['WR_CLK_ENABLE'],rf['WR_CLK_POLARITY'])!=('11','11','1','0'):
        raise ValueError('Unexpected register file polarity')
    used = {c['type'] for n in (CPU,TOP) for c in modules[n]['cells'].values()
            if c['type'].endswith('_RVT')}
    cells = read_lib(lib, used)
    return dict(model='SAED32 compact CCS fixed-slew estimate, logic only',
                netlist_sha256=hashlib.sha256(netlist.read_bytes()).hexdigest(),
                slew_ns=SLEW, period_ns=PERIOD, memory_read_ns=READ,
                memory_setup_ns=SETUP, macro_load_ff=LOAD,
                cpu=estimate(modules,cells,False),soc=estimate(modules,cells,True))
