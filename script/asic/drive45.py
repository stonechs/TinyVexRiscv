"""Nangate45 post-map repair and SRAM-aware timing for both RF boundaries."""
import argparse
from collections import Counter, defaultdict
from pathlib import Path
import hashlib, json, re, shutil, subprocess, sys, os

here=Path(__file__).resolve().parent
lib=Path(os.environ['NANGATE45_LIB']).read_text()
slot=re.compile(r'^(\w+_X\d+) (\w+) \((.*)\);$')
pin=re.compile(r'\.(\w+)\(([^)]+)\)')
data=re.compile(r'^(?:RF_Q_\d+|IR_iBus_rsp_payload_inst_\d+|DR_dBus_rsp_data_\d+|(?:IR|DR)_\w+_DO_\d+)$')
area={}
caps={}
limits={}
functions={}
for entry in re.split(r'\n  cell \(',lib)[1:]:
    name=entry.split(')')[0]
    area[name]=float(re.search(r'\barea\s*:\s*([\d.]+)',entry)[1])
    for spec in re.split(r'\n\s+pin \(',entry)[1:]:
        k=(name,spec.split(')')[0])
        for group,term in [(caps,'capacitance'),(limits,'max_capacitance')]:
            hit=re.search(r'\b'+term+r'\s*:\s*([0-9.eE+-]+)',spec)
            if hit:group[k]=float(hit[1])
        hit=re.search(r'\bfunction\s*:\s*"([^"]+)"',spec)
        if hit:functions[k]=hit[1]
area['SRAM_DOUT']=0.0
limits['SRAM_DOUT','Z']=4096
caps['SRAM_DOUT','A']=0.0


class View:
    def __init__(self,folder,scope):
        self.parts={}
        self.head=[]
        self.tail=[]
        self.extra=[]
        self.scope=scope
        self.inputs=[]
        self.outputs=Counter()
        self.counts=Counter()
        self.serial=0
        lines=(folder/(scope+'.v')).read_text().splitlines()
        for line in lines:
            hit=slot.fullmatch(line)
            if hit:
                kind,name,ports=hit.groups()
                self.parts[name]=[kind,dict(pin.findall(ports))]
            elif line.startswith('assign '):
                port,wire=line[7:-1].split(' = ')
                if wire in self.inputs:
                    wire='ramout_'+wire
                self.tail.append(f'assign {port} = {wire};')
                if port.startswith(('IR_','DR_','RF_')):self.outputs[wire]+=1
            elif line.startswith(('module ','wire ','input ','output ')):
                self.head.append(line)
                if line.startswith('input ') and data.match(line[6:-1]):
                    self.inputs.append(line[6:-1])
            else:assert line in ('','endmodule'),line
        self.macro=any(x.startswith('RF_Q_') for x in self.inputs)
        assert sum(x.startswith('RF_Q_') for x in self.inputs)==(64 if self.macro else 0)
        assert sum(not x.startswith('RF_Q_') for x in self.inputs) in (62,64)
        for kind,con in self.parts.values():
            for k,w in con.items():
                if w in self.inputs:con[k]='ramout_'+w
        for port in self.inputs:
            self.add('SRAM_DOUT', 'MEM_'+port, {'A':port,'Z':'ramout_'+port},'Z')
        self.original={n:(k,dict(c)) for n,(k,c) in self.parts.items()}
        self.original_area=self.total()
        self.netlist()

    def total(self):
        return sum(area[k] for k,_ in self.parts.values())

    def add(self,k,n,c,out):
        assert n not in self.parts
        self.extra.append('wire '+c[out]+';')
        self.parts[n]=[k,c]

    def netlist(self):
        self.src={}
        self.use=defaultdict(list)
        for n,(k,c) in self.parts.items():
            for p,w in c.items():
                if (k,p) in caps:self.use[w].append((n,p))
                elif p in ('Q','QN','Z','ZN','CO','S') or (k,p) in functions:
                    assert w not in self.src
                    self.src[w]=(n,p)
                else:raise ValueError((n,k,p))

    def clone(self,net,loads):
        name,p=self.src[net]
        kind,con=self.parts[name]
        assert kind.startswith(('AND','NAND','NOR','OR','OAI','AOI','INV','XOR','XNOR','MUX'))
        wire='copy_'+name
        self.add(kind,'dup_'+name,{**con,p:wire},p)
        for n,i in loads:self.parts[n][1][i]=wire
        self.counts['clone']+=1

    def buf(self,source,loads,strength):
        self.serial+=1
        name=f'tree{self.serial}'
        self.add('BUF_X'+str(strength),name,{'A':source,'Z':'w_'+name},'Z')
        for n,p in loads:
            assert self.parts[n][1][p]==source
            self.parts[n][1][p]='w_'+name
        self.counts['buffer']+=1
        return name,'A'

    def protected(self):
        """Clock and asynchronous reset trees are outside data repair."""
        protected=set()
        def mark(w):
            if w in protected:return
            protected.add(w)
            if w not in self.src:return
            name,_=self.src[w]
            k,c=self.parts[name]
            if not k.startswith('DFF'):
                for p,x in c.items():
                    if (k,p) in caps:mark(x)
        for k,c in self.parts.values():
            if k.startswith('DFF'):
                for p in ('CK','RN','SN'):
                    if p in c:mark(c[p])
        return protected

    def load(self,loads):
        # Conservative bound for 5K_hvratio_1_1: slope 5 x 0.1774 fF.
        return sum(caps[self.parts[n][0],p]+0.887 for n,p in loads)

    def audit(self):
        excluded=self.protected()
        over=[]
        for w,(n,p) in self.src.items():
            kind=self.parts[n][0]
            if (kind,p) not in limits:continue
            cap=self.load(self.use[w])+5.887*self.outputs[w]
            if cap>limits[kind,p]:
                over.append(dict(name=n,pin=p,load=round(cap,4),limit=limits[kind,p],
                                 protected=w in excluded))
        return over

    def automatic(self):
        # Process fanout at the mapped cell boundary. Replicate the rare
        # non-array consumer of shared RF selects, without naming any cell.
        excluded=self.protected()
        memory={w for n,(k,c) in self.parts.items() if 'RegFilePlugin_regFile' in n
                and k.startswith('DFF') for p,w in c.items() if p in ('Q','QN')}
        if not self.macro and len(memory)<1024:raise ValueError('RF mapping not recognized')
        for net,(name,p) in list(self.src.items()):
            if self.macro or net in excluded or len(self.use[net])<128:continue
            kind=self.parts[name][0]
            if not kind.startswith(('AND','NAND','NOR','OR','OAI','AOI','INV','XOR','XNOR')):continue
            side=[(n,i) for n,i in self.use[net] if memory.isdisjoint(self.parts[n][1].values())]
            if 0<len(side)<=2:self.clone(net,side)
        self.netlist()
        # Upsizing sinks increases the load on their drivers. Rebuild fanout
        # after each pass and apply only monotonic size increases.
        for iteration in range(10):
            changes=0
            for net,(n,p) in list(self.src.items()):
                if net in excluded:continue
                k=self.parts[n][0]
                if (k,p) not in limits:continue
                leaves=list(self.use[net])
                fixed=5.887*self.outputs[net]
                # Limit the SRAM output to about 40 fF so that even the
                # weaker falling edge is inside the library slew bound.
                bound=40 if k=='SRAM_DOUT' else 0.78*limits[k,p]
                total=self.load(leaves)+fixed
                if total<=bound and len(leaves)<=32:continue
                if (k!='SRAM_DOUT' and not k.startswith(('DFF','FA_','HA_','BUF_'))
                        and len(leaves)<=32):
                    sizes=[k.split('_X')[0]+'_X'+str(i) for i in (2,4,8,16)]
                    larger=next((s for s in sizes if (s,p) in limits and
                                 total<=0.78*limits[s,p] and area[s]-area[k]<=area['BUF_X2']),None)
                    if larger:
                        self.parts[n][0]=larger
                        self.counts['resize']+=1
                        changes+=1
                        continue
                if fixed >= bound:
                    # External loads cannot be split without changing port aliases.
                    if total > limits[k,p]:
                        raise ValueError(('External load exceeds driver limit',n,net))
                    continue
                while self.load(leaves)+fixed>bound or len(leaves)>32:
                    previous=self.load(leaves)
                    branches=[]
                    for i in range(0,len(leaves),32):
                        chunk=leaves[i:i+32]
                        strength=next(b for b in (1,2,4,8,16,32)
                                      if self.load(chunk)<=0.68*limits[f'BUF_X{b}','Z'])
                        branches.append(self.buf(net,chunk,strength))
                    leaves=branches
                    if self.load(leaves)>=previous and self.load(leaves)+fixed>bound:
                        raise ValueError(('Unrepairable output load',n,net))
                changes+=1
            self.netlist()
            if not changes:return
        raise RuntimeError('Buffer repair did not converge')

    def verify(self):
        # Remove every added buffer and duplicate, and normalize sizes.
        # Every pin of every original instance must then match exactly.
        alias={}
        for name,(k,c) in self.parts.items():
            if name in self.original:continue
            if name.startswith('tree'):
                assert functions[k,'Z'].strip('() ')=='A'
                alias[c['Z']]=c['A']
            elif name.startswith('dup_'):
                old=self.original[name[4:]]
                out,=[p for p in c if (k,p) in functions]
                alias[c[out]]=old[1][out]
            else:raise ValueError(name)
        def source(w):
            seen=set()
            while w in alias:
                assert w not in seen
                seen.add(w)
                w=alias[w]
            return w
        assert self.original.keys()<=self.parts.keys()
        for name,(k,c) in self.parts.items():
            if name.startswith('tree'):continue
            orig=name.removeprefix('dup_')
            k0,c0=self.original[orig]
            if k!=k0:
                assert k.split('_X')[0]==k0.split('_X')[0]
                check={p:v for (kind,p),v in functions.items() if kind==k}
                assert check and check=={p:v for (kind,p),v in functions.items() if kind==k0}
            assert {p:source(w) for p,w in c.items()}==c0,name

    def write(self,path):
        self.verify()
        lines=self.head+self.extra
        for name,(k,c) in self.parts.items():
            lines.append(k+' '+name+' ('+', '.join('.'+p+'('+w+')' for p,w in c.items())+');')
        path.write_text('\n'.join(lines+self.tail+['endmodule','']))


def critical(text):
    block, = [block for block in text.split('Startpoint:')[1:] if 'Path Group: sys\n' in block]
    slack = float(re.search(r'([-0-9.]+) +slack \(', block)[1])
    return slack, block.split()[0], re.search(r'Endpoint: (\S+)', block)[1]


def read_sta(log, scope, models):
    text = log.read_bytes().decode().replace('\r','')
    if 'Error:' in text or text.count('status 0') != 2 or 'FINISHED 0' not in text:
        raise ValueError('Incomplete OpenSTA run: '+str(log))
    body = text.split('BEGIN '+scope+'\n')[1].split('DONE '+scope)[0]
    rem = re.findall(r'([-0-9.]+) +\(VIOLATED\)',body.split('REMOVAL')[1].split('SETUP ')[0])
    unc = re.search(r'There (?:is|are) (\d+) unconstrained endpoint', body)
    data = {}
    for name, delays in models.items():
        paths, end = body.split('SETUP '+name+'\n')[1].split('LIMIT '+name+' ',1)
        setup, hold = paths.split('HOLD '+name+'\n')
        s, start, stop = critical(setup)
        h, _, _ = critical(hold)
        period = float(end.split()[0])
        pts = [(float(p),float(v)) for p,v in re.findall(r'BRACKET \S+ (\S+) (\S+)',paths)]
        low, high = pts[-2:]
        assert pts[0] == (40.0,s) and low[1] < 0 < high[1]
        assert abs(low[0]-period+0.005)<1e-6 and abs(high[0]-period-0.005)<1e-6
        data[name] = dict(read_ns=delays, mhz=round(1000/period,3),
                          setup25_ns=s, hold25_ns=h, start=start, end=stop)
    rf_checks = {}
    if "RF_END" in body:
        for a,b in (("READ","ADDR"),("ADDR","WRITE"),("WRITE","END")):
            sl, first, last = critical(body.split("RF_"+a+"\n")[1].split("RF_"+b+"\n")[0])
            rf_checks[a.lower()] = dict(slack25_ns=sl, start=first, end=last)
    return dict(models=data, rf_checks=rf_checks, removal=len(rem), worst_removal_ns=min(map(float,rem),default=None),
                unconstrained=int(unc[1]) if unc else 0,
                slew_pins=body.split('SLEW\n')[1].count('(VIOLATED)'))


def models_for(sweep):
    values = json.loads((here/'sram45_array.json').read_bytes())
    # IR, DR, RF. Keep the existing conservative 0.50 ns pre-driver
    # assumption as the default. The optional sweep varies only data launches.
    models = {'default':[0.5]*3}
    if sweep:
        for k in ('0.05','0.1','0.2'):
            models['wire'+str(round(float(k)*1000))] = [values[k][p]['read_ns'] for p in ('IR','DR','RF')]
        models['slow'] = [0.75]*3
    return models


def run_sta(folder, macro, models):
    pairs = ' '.join(k+' {'+' '.join(map(str,v))+'}' for k,v in models.items())
    (folder/'models.tcl').write_text(f'set macro {int(macro)}\nset models [dict create {pairs}]\n')
    shutil.copyfile(here/'drive45.tcl',folder/'drive.tcl')
    shutil.copyfile(here/'sram45_dout.lib',folder/'dout.lib')
    shutil.copyfile(os.environ['NANGATE45_LIB'],folder/'cells.lib')
    if os.environ.get('STA_NATIVE'):
        with (folder/'drive.log').open('wb') as out:
            for top in ('cpu','soc'):
                subprocess.run([os.environ['STA_NATIVE'],'-no_init','-exit','drive.tcl'],
                               cwd=folder,env=dict(os.environ, TOP=top),stdout=out,
                               stderr=subprocess.STDOUT,check=True)
                out.write(b'\nstatus 0\n')
                out.flush()
            out.write(b'FINISHED 0\n')
    else:
        subprocess.run([sys.executable,'-B',here/'sta_vm.py','drive','cells.lib','dout.lib',
                        'cpu.v','soc.v','models.tcl','cuts.tcl'], cwd=folder,check=True)


def process(folder, mode, raw, repair, sta, sweep):
    folder.mkdir(parents=True, exist_ok=True)
    net = folder.parent.parent/(mode+'_netlist.json')
    shutil.copyfile(net,folder/'mapped.json')
    subprocess.run([sys.executable,'-B',here/'sta_view.py',folder],check=True)
    macro = mode=='logic'
    results = {}
    for scope in ('cpu','soc'):
        view = View(folder,scope)
        before = raw[mode][scope]
        assert view.macro == macro and abs(before['area_um2']-view.total())<1e-5
        over = len(view.audit())
        if repair:
            view.automatic()
        view.write(folder/(scope+'.v'))
        cells = sum(k!='SRAM_DOUT' for k,_ in view.parts.values())
        total = view.total()
        delta = (total - view.original_area)/area['NAND2_X1']
        results[scope] = dict(cells=cells, counts=view.counts, added_ge=round(delta,5),
                              total_ge=round(total/area['NAND2_X1'],2), area_um2=round(total,3),
                              cap_over_before=over, cap_over=len(view.audit()), data_pins=len(view.inputs),
                              sha256=hashlib.sha256((folder/(scope+'.v')).read_bytes()).hexdigest())
        print(mode,scope,results[scope],flush=True)
    if sta:
        (folder/'area.json').write_text(json.dumps(raw))
        subprocess.run([sys.executable,'-B',here/'sta_phase.py',folder],check=True)
        proof = json.loads((folder/'proof.json').read_bytes())
        assert proof['netlist_sha256']==hashlib.sha256(net.read_bytes()).hexdigest()
        models = models_for(sweep)
        run_sta(folder,macro,models)
        for scope in results:
            results[scope]['timing'] = read_sta(folder/'drive.log',scope,models)
            print(mode,scope,results[scope]['timing'],flush=True)
    return results


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Assertions required for mapping checks')
    p = argparse.ArgumentParser()
    p.add_argument('folder',type=Path)
    p.add_argument('--no-repair',action='store_true')
    p.add_argument('--sta',action='store_true')
    p.add_argument('--sweep',action='store_true')
    args = p.parse_args()
    raw = json.loads((args.folder/'raw_area.json').read_bytes())
    assert raw['liberty_sha256']==hashlib.sha256(Path(os.environ['NANGATE45_LIB']).read_bytes()).hexdigest()
    results = {key:process(args.folder/'drive'/key,key,raw,not args.no_repair,args.sta,args.sweep)
               for key in ('logic','with_rf')}
    (args.folder/'drive/summary.json').write_text(json.dumps(results,indent=2)+'\n')
