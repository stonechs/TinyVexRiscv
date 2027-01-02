"""Bind the published CPU primitives to qcore, restoring every bus output."""
from net import *
from qrun import check_source
def adapt(stage):
    v=ref(stage)
    ports={w:f'iBus_rsp_payload_inst[{i}]' for i,w in enumerate(BANKS)}
    ports.update({f'murax/system_readWord[{i}]':f'dBus_rsp_data[{i}]' for i in range(32)})
    ports.update({'murax/system_instructionRspValid':'iBus_rsp_valid','sys_clk':'io_mainClk',
                  'murax/resetCtrl_systemReset':'resetCtrl_systemReset','loader_status[4]':"1'b0",
                  'GND':"1'b0",'VCC':"1'b1"})
    # Reuse the single standalone read bus. Replace the SoC's inverted peripheral
    # mux and byte-lane selector together by the original standalone lane LUT.
    for i in range(8):
        w=CPU+f'memory_FazyDBus_second[{i}]'
        n,p,t=v.logic[w]
        assert t==23637 and p[1]==f'murax/system_readWord[{24+i}]'
        pins=[f'murax/system_readWord[{8+i}]']+p[1:]
        v.cells[n]=('LUT4',dict(F=w,**{f'I{j}':x for j,x in enumerate(pins)}))
        v.logic[w]=(n,pins,44202)
    # Debug loader is absent. qcore ties both command ready signals high.
    # PC enable directly uses standalone fetch valid.
    for i,n in v.state.items():
        k,p=v.cells[n]
        assert k=='DFFCE' and v.logic[p['CE']][1][2]=='loader_status[4]' and v.logic[p['CE']][2]==61439
        del p['CE']
        v.cells[n]=('DFFC',p)
    wr='murax/system_cpu_dBus_cmd_payload_wr'
    size=[f'murax/system_cpu_dBus_cmd_payload_size[{i}]' for i in range(2)]
    addr=[v.cells[CPU+'addSubBit'+(f'_{i}' if i else '')][1]['SUM'] for i in range(32)]
    store=[f'murax/system_cpu_storeSource[{i}]' for i in range(32)]
    def gate(w,p,t):
        v.logic[w]=(w,p,t)
        v.cells[w]=('LUT'+str(len(p)),dict(F=w,**{f'I{j}':x for j,x in enumerate(p)}))
        return w
    fetch=gate('issue',['murax/resetCtrl_systemReset','murax/system_instructionRspValid',v.q[5],v.q[2]],1)
    for n,(k,p) in v.cells.items():
        if n.startswith(PC+'_') and k.startswith('DFF'):
            assert p['CE']=='murax/system_fetchRamEnable'
            p['CE']=fetch
    # Reconstruct the command from the two shared memory predicates.
    dv=gate('cmd',['murax/c4_o2','murax/execute_FazyShift_state_5_9','murax/system_fetchRamEnable_5'],4)
    mask=[gate('m0',addr[:2],1),gate('m1',size[::-1]+addr[:2],254),
          gate('m2',size+addr[:2],4076),gate('m3',[size[0],*addr[:2],size[1]],65504)]
    data=store[:8]
    for i in range(8):
        data.append(gate('w'+str(8+i),[store[8+i],store[i],size[1],size[0]],43692))
    for i in range(16,32):
        data.append(gate('w'+str(i),[data[i-16],store[i],size[1]],202))
    outputs=['GND']+addr[1:13]+['GND']*19+addr+data+mask+[fetch,dv,wr]
    return v,ports,outputs

def live(v,ports,outputs):
    used=set()
    def wire(w):
        if w in ports:return
        cell(v.logic[w][0])
    def cell(n):
        if n in used:return
        used.add(n)
        k,p=v.cells[n]
        for pin,arg in p.items():
            if pin not in ('F','O','COUT','SUM','DO','Q'):
                for w in bits(arg):wire(w)
    for n,(k,p) in v.cells.items():
        if n.startswith(CPU) and (k.startswith('DFF') or k=='SDPB'):
            for w in bits(p.get('Q',p.get('DO',''))):ports[w]=None
    for n,(k,p) in v.cells.items():
        if n.startswith(CPU) and (k.startswith('DFF') or k=='SDPB'):cell(n)
    for w in outputs:wire(w)
    return sorted(used)
def emit(stage):
    v,ports,outputs=adapt(stage)
    used=live(v,ports,outputs)
    print(stage,Counter(v.cells[n][0] for n in used),flush=True)
    lines=[]
    raw=(SOC/'intermediate/d2/MuraxJtag.v').read_text().split('module VexRiscv (')[1].split(');')[0]
    lines.append('module VexRiscv ('+raw+');')
    wires={}
    def one(w):
        if w in ports and ports[w] is not None:return ports[w]
        if w not in wires:wires[w]='n'+str(len(wires))
        return wires[w]
    def arg(w):
        q=[one(x) for x in bits(w)]
        return q[0] if len(q)==1 else '{'+','.join(q)+'}'
    for i,n in enumerate(used):
        k,p=v.cells[n]
        if k.startswith('LUT'):
            count=1<<int(k[-1])
            param=f"#(.INIT({count}'h{v.logic[p['F']][2]:x}))"
        elif k=='SDPB':
            param='#(.BIT_WIDTH_0(32),.BIT_WIDTH_1(32),.READ_MODE(1\'b0),.RESET_MODE("SYNC"),.BLK_SEL_0(3\'b000),.BLK_SEL_1(3\'b000))'
        elif k=='ALU':
            assert v.logic[p['SUM']][2]!=None
            param='#(.ALU_MODE(2))'
        else:
            param=''
        lines.append(k+' '+param+' inst'+str(i)+'('+','.join('.'+pin+'('+arg(w)+')' for pin,w in p.items())+');')
    names=['iBus_cmd_payload_pc','dBus_cmd_payload_address','dBus_cmd_payload_data','dBus_cmd_payload_mask','iBus_cmd_valid','dBus_cmd_valid','dBus_cmd_payload_wr']
    for name,start,num in zip(names,[0,32,64,96,100,101,102],[32,32,32,4,1,1,1]):
        lines.append('assign '+name+'={'+','.join(one(w) for w in reversed(outputs[start:start+num]))+'};')
    lines.insert(1,'wire '+','.join(wires.values())+';')
    BUILD.mkdir(parents=True, exist_ok=True)
    path=BUILD/(stage+'.v')
    path.write_text('\n'.join(lines+['endmodule','']))
    (BUILD/(stage+'.json')).write_text(json.dumps({'cells':used,'wires':wires}))
    return path
if __name__=='__main__':
    check_source()
    for s in sys.argv[1:] or ['D']:
        run({'d2':'B_control','E':'C','D':'D'}[s],emit(s))
