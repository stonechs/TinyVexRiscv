"""Prove setup-only fetch phase cuts on the actual standard-cell mapping.

Yosys reads the pinned Liberty functions. A three-rail (possible 0, possible 1, fetch influence)
SAT model overapproximates arbitrary transitions and reconvergent glitches
while the positive-edge EX state is fixed. No opcode assumptions.
"""
from pathlib import Path
import argparse, hashlib, json, os, shutil, subprocess
from functools import lru_cache
from nangate45 import CPU, TOP, LOCAL, LIBRARIES


def prove(folder):
    area = json.loads((folder/'area.json').read_bytes())
    tech, = [k for k,v in LIBRARIES.items() if v['sha256']==area['liberty_sha256']]
    ng = tech=='nangate45'
    assert ng or tech=='saed32'
    path = folder/'mapped.json'
    modules = json.loads(path.read_bytes())['modules']
    mod,board = modules[CPU],modules[TOP]
    cells, nets = mod['cells'], mod['netnames']
    lib = Path(os.getenv(tech.upper()+'_LIB', LOCAL/'Vex'/tech/LIBRARIES[tech]['file']))
    assert hashlib.sha256(lib.read_bytes()).hexdigest()==area['liberty_sha256']
    script = ('read_liberty -ignore_miss_func -ignore_miss_dir -ignore_miss_data_latch '
              f'"{lib.resolve().as_posix()}"; write_json functions.json')
    subprocess.run(['yosys','-Q','-q','-p',script],cwd=folder,check=True)
    funcs=json.loads((folder/'functions.json').read_bytes())['modules']
    clk, = mod['ports']['io_mainClk']['bits']
    pc = set(nets['FazyFetch_base']['bits'])-{'0','1'}
    inst = set(mod['ports']['iBus_rsp_payload_inst']['bits'])
    valid, = mod['ports']['iBus_cmd_valid']['bits']
    if 'execute_FazyShift_state' in nets:
        state=nets['execute_FazyShift_state']['bits']
        ex=[state[2], state[5]]
    else:
        ex=nets['execute_arbitration_isValid']['bits']
    ff, drivers, qn, down, up = {}, {}, {}, {}, {}
    invert={c['connections']['ZN'][0] for c in cells.values()
            if c['type']=='INV_X1' and c['connections']['A']==[clk]}
    for name,c in cells.items():
        kind,con=c['type'],c['connections']
        if kind.startswith('DFF'):
            q,=con['Q']
            ff[q]=name
            for b in con.get('QN',[]): qn[b]=q
            ck,=con['CK' if ng else 'CLK']
            assert ck==clk or (ng and ck in invert)
            fall = ck in invert if ng else kind.startswith('DFFN')
            (down if fall else up)[q]=con['D'][0]
        elif kind not in ('$mem_v2','$scopeinfo'):
            for pin,p in funcs[kind]['ports'].items():
                if p['direction']=='output' and con.get(pin):
                    drivers[con[pin][0]]=(kind,con,pin)
    assert pc and pc<=down.keys() and set(ex)<=up.keys()
    # Board D pins get a separate SAT namespace. Let every CPU output vary
    # except command valid, whose stable zero is separately proven below.
    offset=1+max(w for v in nets.values() for w in v['bits'] if isinstance(w,int))
    def shifted(bits):
        return [w+offset if isinstance(w,int) else w for w in bits]
    inst_cpu,=[c['connections'] for c in board['cells'].values() if c['type']==CPU]
    main,=shifted(inst_cpu['io_mainClk'])
    board_valid,=shifted(inst_cpu['dBus_cmd_valid'])
    board_var={w for k,p in mod['ports'].items() if p['direction']=='output'
               for w in shifted(inst_cpu[k]) if isinstance(w,int)}-{board_valid}
    ram_pins={}
    board_targets={}
    board_q={}
    concurrent=set(down)-pc
    concurrent.update(mod['ports']['iBus_rsp_valid']['bits'])
    for name,c in board['cells'].items():
        kind=c['type']
        con={k:shifted(v) for k,v in c['connections'].items()}
        if kind=='SP' and 'instructionRam' not in name:
            # Active control inputs only. Never assume an inactive SRAM
            # masks addresses or write data.
            for k in ('CE','WRE'):
                ram_pins[name+'.'+k+'[0]']=con[k][0]
        if kind=='SP' and 'instructionRam' in name:
            board_var.update(w for w in con['DO'] if isinstance(w,int))
        if kind in (CPU,'SP','PLLVR','GW_JTAG','$scopeinfo'):continue
        if kind.startswith('DFF'):
            q,=con['Q']
            for b in con.get('QN',[]): qn[b]=q
            if con['CK' if ng else 'CLK']==[main] and not kind.startswith('DFFN'):
                board_targets[q]=con['D'][0]
                board_q[q]='soc/'+name
            else:
                concurrent.add(q)
        else:
            for pin,p in funcs[kind]['ports'].items():
                if p['direction']=='output' and con.get(pin):
                    drivers[con[pin][0]]=(kind,con,pin)
    # All primary inputs are free in the launch test. During fetch, allow
    # arbitrary bus feedback, PC and instruction data. The registered response
    # valid may switch concurrently. Its own launch paths are never cut.
    bus={b for k,p in mod['ports'].items() if p['direction']=='input'
         and k.startswith('dBus_') for b in p['bits']}
    def binary(op,a,b):
        if op=='and':
            if 'false' in (a,b):return 'false'
            if 'true' in (a,b):return b if a=='true' else a
        if op=='or':
            if 'true' in (a,b):return 'true'
            if 'false' in (a,b):return b if a=='false' else a
        return f'({op} {a} {b})'
    def inverted(a):
        return a[1],a[0],a[2]

    def gate(op,a,b):
        # Attribute changes to the fetch sources only. A concurrently
        # switching valid may enable either side, but is not a fetch source.
        if op=='$_NOT_':return inverted(a)
        if op=='$_ANDNOT_':op,b='$_AND_',inverted(b)
        if op in ('$_AND_','$_OR_'):
            on=int(op=='$_AND_')
            tag=binary('or',binary('and',a[2],b[on]),binary('and',b[2],a[on]))
            lo=binary('or' if on else 'and',a[0],b[0])
            hi=binary('and' if on else 'or',a[1],b[1])
            return lo,hi,tag
        assert op=='$_XOR_',op
        both=tuple(binary('or', binary('and',a[0],b[i]),binary('and',a[1],b[1-i])) for i in (0,1))
        return both+(binary('or',a[2],b[2]),)
    lines=['(set-logic QF_UF)']
    names=[]
    def check(label, expr):
        names.append(label)
        lines.extend(['(push)',f'(assert {expr})','(check-sat)','(pop)'])
    @lru_cache(None)
    def value(w,phase):
        if w in ('0','1'):return ('true','false','false') if w=='0' else ('false','true','false')
        if w in qn:return inverted(value(qn[w],phase))
        assert isinstance(w,int),w
        if phase=='id' and w==board_valid:return ('true','false','false')
        if phase=='id' and w in pc|inst|bus|board_var:return ('true','true','true')
        if phase=='id' and w in concurrent:return ('true','true','false')
        if phase=='id' and w in ex:return ('true','false','false')
        key=phase+str(w)
        if w not in drivers:
            lines.append(f'(declare-const {key} Bool)')
            return f'(not {key})',key,'false'
        kind,con,pin=drivers[w]
        f=funcs[kind]
        inputs={p['bits'][0]:con[k][0] for k,p in f['ports'].items()
                if p['direction']=='input' and con.get(k)}
        logic={c['connections']['Y'][0]:c for c in f['cells'].values()}
        @lru_cache(None)
        def bit(x):
            if x in inputs:return value(inputs[x],phase)
            c=logic[x]
            args=c['connections']
            return gate(c['type'],bit(args['A'][0]),bit(args['B'][0]) if 'B' in args else None)
        rails=bit(f['ports'][pin]['bits'][0])
        keys=(key+'l',key+'h',key+'t')
        for k,v in zip(keys,rails):
            lines.extend([f'(declare-const {k} Bool)',f'(assert (= {k} {v}))'])
        return keys
    en='(or '+' '.join(value(q,'pre')[1] for q in ex)+')'
    changed=['(xor '+value(q,'pre')[1]+' '+value(down[q],'pre')[1]+')' for q in sorted(pc)]
    cmd=value(valid,'pre')[1]
    check('EX reachable', en)
    check('fetch possible', cmd)
    check('EX fetch or PC change',f'(and {en} (or {cmd} {" ".join(changed)}))')
    data_cmd,=mod['ports']['dBus_cmd_valid']['bits']
    check('data command during ID', value(data_cmd,'id')[1])
    @lru_cache(None)
    def related(w):
        if w in qn:return related(qn[w])
        if w in pc|inst|board_var:return True
        if w not in drivers:return False
        kind,con,pin=drivers[w]
        return any(related(con[k][0]) for k,p in funcs[kind]['ports'].items()
                   if p['direction']=='input' and con.get(k))
    targets=[]
    for q,d in up.items():
        if not related(d):continue
        lo,hi,tag=value(d,'id')
        targets.append(ff[q])
        check(ff[q],tag)
    for q,d in board_targets.items():
        if not related(d):continue
        lo,hi,tag=value(d,'id')
        targets.append(board_q[q])
        check(board_q[q],tag)
    for label,w in ram_pins.items():
        if not related(w):continue
        lo,hi,tag=value(w,'id')
        targets.append('ram/'+label)
        check('ram/'+label,tag)
    # Positive control for the response launch: the ready/valid path
    # can change an ID state bit even with fetch data completely stable.
    if 'execute_FazyShift_state' in nets:
        valid_d=up[state[2]]
        lo,hi,_=value(valid_d,'id')
        check('ID state can change',f'(and {lo} {hi})')
    (folder/'phase.smt2').write_text('\n'.join(lines)+'\n')
    result=subprocess.check_output(['z3','phase.smt2'],cwd=folder,text=True).splitlines()
    assert len(result)==len(names) and result[:4]==['sat','sat','unsat','unsat'],result[:4]
    assert set(result)=={'sat','unsat'}
    if 'execute_FazyShift_state' in nets:assert result[-1]=='sat'
    safe=[n for n,v in zip(targets,result[4:]) if v=='unsat']
    ram_safe=[n[4:] for n in safe if n.startswith('ram/')]
    safe=[n for n in safe if not n.startswith('ram/')]
    board_safe=[n[4:] for n in safe if n.startswith('soc/')]
    safe=[n for n in safe if not n.startswith('soc/')]
    src=[ff[q] for q in sorted(pc)]
    report=dict(netlist_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                results=dict(zip(names,result)),pc=src,cut=safe,board_cut=board_safe,ram_cut=ram_safe)
    (folder/'proof.json').write_text(json.dumps(report,indent=2)+'\n')
    print(folder,len(src),'PC registers,',len(targets),'candidate D pins,',len(safe),'CPU and',len(board_safe),'board pins blocked')
    if ng:
        ids=json.loads((folder/'cpu_cells.json').read_bytes())
        launches=" ".join(ids[n]+'/CK' for n in src)
        ends=" ".join(ids[n]+'/D' for n in safe)
        board_ids=json.loads((folder/'soc_cells.json').read_bytes())
        board_ends=' '.join(board_ids[n]+'/D' for n in board_safe)
        print(ends[:240],board_ends[:100])
        tcl=[
            'set pc [get_pins {'+launches+'}]',
            'set dst [get_pins {'+ends+'}]',
            'if {$top eq "cpu"} {set ir [get_ports IR_iBus_rsp_payload_inst_*]} else {set ir [get_ports IR_*_DO_*]}',
            'puts "CUTS [llength $pc] [llength $ir] [llength $dst]"',
            'if {[llength $pc] != '+str(len(src))+' || [llength $dst] != '+str(len(safe))+' || ![llength $ir]} {error "cut selector mismatch"}',
            'set_false_path -setup -from $pc -to $dst',
            'set_false_path -setup -from $ir -to $dst']
        if board_ends:
            tcl += ['if {$top eq "soc"} {',
                    'set bd [get_pins {'+board_ends+'}]',
                    'if {[llength $bd] != '+str(len(board_safe))+'} {error "board cut mismatch"}',
                    'puts "BOARD [llength $bd]"',
                    'set_false_path -setup -from $pc -to $bd',
                    'set_false_path -setup -from $ir -to $bd','}']
        if ram_safe:
            ram=' '.join('DR_'+name.split('.')[-2]+'_'+name.split('.')[-1][:-3] for name in ram_safe)
            print('RAM controls:',ram)
            tcl += ['if {$top eq "soc"} {',
                    'set ram [get_ports {'+ram+'}]',
                    'if {[llength $ram] != '+str(len(ram_safe))+'} {error "RAM cut mismatch"}',
                    'puts "RAM [llength $ram]"',
                    'set_false_path -setup -from $pc -to $ram',
                    'set_false_path -setup -from $ir -to $ram','}']
        (folder/'cuts.tcl').write_text(('\n'.join(tcl) if safe else 'puts "NO CUTS"')+'\n')
    return report


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Python assertions required')
    p=argparse.ArgumentParser()
    p.add_argument('folder',type=Path)
    prove(p.parse_args().folder)
