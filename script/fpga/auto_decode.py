"""A: split the instruction-only cone from a Scala-generated PC13 CPU.
Only read pre-synthesis Verilog. Never use technology mapping or placement output.
"""
from collections import defaultdict
from copy import deepcopy
from pathlib import Path
import argparse, hashlib, json, re, shutil, subprocess

from rvc_care import env

TOP = 'VexRiscv'
DEC = 'AsicNanoDecode'
INST = 'iBus_rsp_payload_inst'
PREP = ('hierarchy -check -top VexRiscv; setattr -set keep 1 VexRiscv/w:execute_INSTRUCTION; proc; opt; memory_dff; memory_collect; '
        'opt_clean; simplemap t:$and t:$xor t:$or t:$not t:$mux; clean; check -assert; ')


def run(out, name, script):
    (out / (name+'.ys')).write_text(script.replace('; ', ';\n')+'\n')
    log = out / (name+'.log')
    with log.open('w') as stream:
        result = subprocess.run(['yosys', '-s', name+'.ys'], cwd=out, env=env(),
                                stdout=stream, stderr=subprocess.STDOUT)
    if result.returncode:
        raise RuntimeError(f'{name} failed, see {log}\n'+log.read_text(errors='replace')[-800:])


def dump(path, obj):
    path.write_text(json.dumps(obj, indent=2)+'\n', encoding='utf8')


def wires(cell, direction):
    for pin, role in cell['port_directions'].items():
        if role == direction:
            for pos, bit in enumerate(cell['connections'][pin]):
                yield pin, pos, bit


def port(m, key, direction, bits):
    if key in m['ports'] or key in m['netnames']:
        raise ValueError('Interface collision: '+key)
    m['ports'][key] = dict(direction=direction, bits=bits)
    m['netnames'][key] = dict(hide_name=0, bits=bits, attributes={})


def stateful(c):
    return 'dff' in c['type'] or c['type']=='$mem_v2'


def anchors(m):
    # PC13 RVC: PC[0] is tied low. The only falling-edge register
    # holds PC[12:1]. The only six-bit register holds the phase/count.
    regs = [c for c in m['cells'].values() if 'dff' in c['type']]
    if any(c['connections']['CLK']!=m['ports']['io_mainClk']['bits'] for c in regs):
        raise ValueError('Unrecognized CPU clock')
    pc, = [c['connections']['Q'] for c in regs if not int(c['parameters']['CLK_POLARITY'],2)]
    phase, = [c['connections']['Q'] for c in regs if len(c['connections']['Q'])==6]
    banks = m['ports'][INST]['bits']
    if len(pc)!=12 or len(banks)!=32 or 'areaInterrupt' in m['ports']:
        raise ValueError('Requires PC13, RVC, state6, IRQ off')
    return banks, pc[0], phase


def labels(m):
    names = defaultdict(list)
    for n,item in m['netnames'].items():
        for i,w in enumerate(item['bits']):
            names[w].append(n+(f'[{i}]' if len(item['bits'])>1 else ''))
    def rank(n):
        return (n.startswith('$'), n.startswith(('_','gowinLut','wideMux','addSubBit')),
                len(n), n)
    return {w:min(v,key=rank) for w,v in names.items()}


def discover(m):
    banks, half, _ = anchors(m)
    src = set(banks+[half])
    pure = src.copy()
    inside = set()
    cells = m['cells']
    # Scalarize vector MUX and bitwise cells in PREP. Group remaining
    # operators conservatively, including every input of a reduction.
    while True:
        old = len(inside)
        for key,c in cells.items():
            if key in inside or stateful(c):continue
            args = {b for _,_,b in wires(c,'input')}
            if args & pure and args <= pure | {'0','1'}:
                inside.add(key)
                pure.update(w for _,_,w in wires(c,'output') if isinstance(w,int))
        if len(inside)==old:break
    boundary = pure - src
    users = defaultdict(list)
    for key,c in cells.items():
        if key in inside:continue
        for p,j,w in wires(c,'input'):
            if w in boundary:users[w].append((key,p,j))
    for p,x in m['ports'].items():
        if x['direction']=='output':
            for j,w in enumerate(x['bits']):
                if w in boundary:users[w].append(('',p,j))
    if not users or not src <= {b for n in inside for _,_,b in wires(cells[n],'input')}:
        raise ValueError('Incomplete instruction or PC boundary')
    label = labels(m)
    roots = sorted(users, key=lambda w:(label.get(w,''),w))
    return inside, roots, users, label


def split(m, inside, roots):
    banks, half, _ = anchors(m)
    host = deepcopy(m)
    dec = dict(attributes={}, ports={}, netnames={}, cells={})
    for n in sorted(inside):
        dec['cells'][n] = host['cells'].pop(n)
    # Retain mixed and external aliases only when they remain driven.
    removed = {b for c in dec['cells'].values() for _,_,b in wires(c,'output')}-set(roots)
    # Existing RTL testbenches monitor the expanded instruction, including
    # bits without a datapath consumer. Export only those missing bits on a
    # separate, unused trace bus. Never include it in the optimization cut.
    trace = host['netnames'].get('execute_INSTRUCTION',{}).get('bits',[])
    taps = sorted(set(trace) & removed)
    if taps:
        port(dec,'trace','output',taps)
        removed.difference_update(taps)
    host['netnames'] = {n:v for n,v in host['netnames'].items() if removed.isdisjoint(v['bits'])}
    port(dec,'banks','input',banks)
    port(dec,'half','input',[half])
    port(dec,'decoded','output',roots)
    host['cells']['auto_decode'] = dict(hide_name=0,type=DEC,parameters={},attributes={},
        port_directions={p:x['direction'] for p,x in dec['ports'].items()},
        connections={p:x['bits'] for p,x in dec['ports'].items()})
    return {TOP:host, DEC:dec}


def prepare(src, out):
    if src.resolve().parent == out.resolve():
        raise ValueError('Use a separate build directory for generated artifacts')
    out.mkdir(parents=True, exist_ok=True)
    text = src.read_text()
    match, = re.finditer(r'(?ms)^module\s+VexRiscv\s*\(.*?^endmodule\b',text)
    (out/'original.v').write_text(match[0]+'\n')
    for image in src.parent.glob(src.name+'*.bin'):
        shutil.copy2(image,out/image.name)
    run(out,'prepare','read_verilog -lib +/gowin/cells_sim.v; read_verilog original.v; '+
        PREP+'select VexRiscv; write_json -selected graph.json')
    m = json.loads((out/'graph.json').read_text())['modules'][TOP]
    inside, roots, users, names = discover(m)
    dump(out/'split.json',{'modules':split(m,inside,roots)})
    run(out,'emit','read_verilog -lib +/gowin/cells_sim.v; read_json split.json; '
        'hierarchy -check -top VexRiscv; check -assert; write_verilog -noattr cpu.v')
    new = (out/'cpu.v').read_text()
    # Gowin rejects a sized decimal in ALU_MODE (EX0345). Restore the
    # unsized integer form emitted by Spinal before proof and simulation.
    new = re.sub(r"\.ALU_MODE\(32'd([0-9]+)\)", r".ALU_MODE(\1)", new)
    (out/'cpu.v').write_text(new)
    (out/'MuraxJtag.v').write_text(text[:match.start()]+new+text[match.end():])
    dump(out/'boundary.json',dict(source_sha256=hashlib.sha256(src.read_bytes()).hexdigest(),
        inputs=['banks[31:0]','half'],cells=len(inside),outputs=[
        dict(index=i,name=names.get(w,f'bit_{w}'),sinks=users[w]) for i,w in enumerate(roots)]))
    print('A',len(inside),'cells',len(roots),'outputs',sum(map(len,users.values())),'loads',flush=True)
    return m, inside, roots, users, names


def prove(out):
    script = ''
    for file,mod in [('original','gold'),('cpu','revised')]:
        script += ('read_verilog -defer +/gowin/cells_sim.v; read_verilog '+file+'.v; '
                   'hierarchy -top VexRiscv; proc; flatten; opt; memory; opt; async2sync; opt; '
                   'rename VexRiscv '+mod+'; design -stash '+mod+'; ')
    script += ('design -copy-from gold gold; design -copy-from revised revised; '
               'equiv_make gold revised equiv; hierarchy -top equiv; opt_clean; '
               'equiv_simple -short -seq 1; equiv_induct -seq 1; equiv_status -assert')
    run(out,'proof',script)

def build(src, out):
    from auto_functions import truth
    from auto_consumers import analyze
    if out.exists() and any(out.iterdir()):
        raise FileExistsError(f'Use a fresh output folder: {out}')
    result=prepare(src,out)
    truth(out)
    prove(out)
    print('CPU equivalence PASS',flush=True)
    analyze(out,*result)
    print('A/B complete:',out/'MuraxJtag.v')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source',type=Path)
    parser.add_argument('out',type=Path)
    args=parser.parse_args()
    build(args.source,args.out)
