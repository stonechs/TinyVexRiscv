"""Bus and state equivalence at the two active edges for qcore."""
from adapt import *
def model(tag):
    mapped=tag in ('RC','RD')
    if tag in ('A','B') or mapped:
        s=(BUILD/('adapter' if tag=='B' else 'adapter'+tag[-1])/PNR/'cpu.vo').read_text()
        if mapped:
            key='E' if tag=='RC' else 'D'
            ids=json.loads((BUILD/(key+'.json')).read_text())['cells']
            def label(m):
                name=ids[int(m[1])]
                return name if name.startswith(CPU) else CPU+'port_'+m[1]
            s=re.sub(r'u/cpu/inst(\d+)(?=\s)',label,s)
        if mapped: assert 'u/cpu/inst' not in s and len(ids)>400
        v=Net(s.replace('u/cpu/',CPU).replace('clk_d','sys_clk'))
        names={q:f'banks[{i}]' for i,q in enumerate(inp(v)[:32])}
        names.update({q:f'rd[{i}]' for i,q in enumerate(inp(v)[32:64])})
        names.update({'x[64]':'rsp',v.cells['reset_ibuf'][1]['O']:"1'b0"})
        y=out(v)
    else:
        v,ports,y=adapt(tag)
        names={q:x.replace('iBus_rsp_payload_inst','banks').replace('dBus_rsp_data','rd').replace('resetCtrl_systemReset',"1'b0").replace('iBus_rsp_valid','rsp') for q,x in ports.items()}
    names.update(GND="1'b0",VCC="1'b1")
    names.update({w:f'phase[{i}]' for i,w in enumerate(v.q)})
    if mapped:source=ref(key)
    state={}
    ram={}
    for n,(k,p) in v.cells.items():
        if not n.startswith(CPU):continue
        if k=='SDPB':
            r=int(n.endswith('_s0'))
            ram[r]=p
            for i,w in enumerate(reversed(list(bits(p['DO'])))):names[w]=f'data{r}[{i}]'
        if k.startswith('DFF'):
            q=p['Q']
            if q not in v.q:names[q]='r'+re.search(r'(base|lane|upper)\[(\d+)\]',source.cells[n][1]['Q'] if mapped else q)[0]
            state[names[q]]=p
    assert len(state)==50 and len(ram)==2
    for name,p in state.items():
        assert p['CLK']=='sys_clk' if not name.startswith('rbase') else v.logic[p['CLK']][1:]==(['sys_clk'],1)
    for p in ram.values():
        assert p['CLKB']=='sys_clk' and v.logic[p['CLKA']][1:]==(['sys_clk'],1)
    return v,names,y,state,ram
def prove(a,z):
    folder=BUILD/('proof_'+a+'_'+z)
    folder.mkdir(exist_ok=True)
    lines=[]
    def decl(expr):
        q=f'n{len(lines)}'
        lines.append(f'wire {q}={expr};')
        return q
    def signals(tag):
        v,names,y,state,ram=model(tag)
        @lru_cache(None)
        def f(w):
            if w in names:
                return names[w].replace('data','alt') if tag==z else names[w]
            _,p,t=v.logic[w]
            assert t is not None
            arg=','.join(f(q) for q in reversed(p))
            return decl(f"({1<<len(p)}'h{t:x} >> {{{arg}}})")
        def bus(xx):return '{'+','.join(f(x) for x in xx)+'}'
        d={key:f(p['D']) for key,p in state.items()}
        ce={key:f(p.get('CE','VCC')) for key,p in state.items()}
        rf=[{s:bus(bits(p[s])) for s in ('CEB','ADB','CEA','ADA','DI')} for i,p in sorted(ram.items())]
        return [f(w) for w in y],d,ce,rf
    x,dx,cx,rx=signals(a)
    y,dy,cy,ry=signals(z)
    assert dx.keys()==dy.keys()
    def both(u,v):
        return '({'+','.join(u)+'}!={'+','.join(v)+'})'
    for i,(r,s) in enumerate(zip(rx,ry)):
        lines.append(f"wire [31:0] alt{i}=({r['ADB']}!={s['ADB']}) ? other{i} : data{i};")
    def change(field):
        return ' || '.join(f"({cx[k]}!={cy[k]} || ({cx[k]} && {dx[k]}!={dy[k]}))" for k in dx if field in k)
    def check(r,s):return f"({r['CEB']}!={s['CEB']} || {r['CEA']}!={s['CEA']} || ({r['CEA']} && ({r['ADA']}!={s['ADA']} || {r['DI']}!={s['DI']})))"
    src="""module check(input [31:0] banks,rd,data0,data1,other0,other1,
        input [12:1] rbase, input [1:0] rlane,input [29:0] rupper,input rsp,input [5:0] phase,output bad);
        wire half=rbase[1];
        wire [15:0] h=half?banks[31:16]:banks[15:0];
        wire id=(phase==0 || phase==2 || phase==3) && rsp;
        wire ex=phase==4 || phase[5];
        wire fetch=(phase==0 || phase==2 || phase==3) && !rsp;
    """+E_PROFILE+REACH+'\n'.join(lines)+f"""
    wire [5:0] phase_next={{{','.join(dx[f'phase[{i}]'] for i in reversed(range(6)))}}};
    wire state_diff={change('phase')};
    wire acc_diff={change('rupper')} || {change('rlane')};
    wire pc_diff={change('rbase')} || {x[100]}!={y[100]} || ({x[100]} && {both(x[:32],y[:32])});
    wire rf_diff={check(rx[0],ry[0])} || {check(rx[1],ry[1])};
    wire cmd_diff={x[101]}!={y[101]};
    wire addr_diff={both(x[32:64],y[32:64])};
    wire mask_diff={both(x[96:100],y[96:100])};
    wire data_diff={both(x[64:96],y[64:96])};
    wire io_diff=cmd_diff || ({x[101]} && (addr_diff || mask_diff || {x[102]}!={y[102]} || ({x[102]} && data_diff)));
    wire boot=(phase==0 && !rsp);
    wire legal=supported && (id || reachable);
    wire invariant=legal && ((id && phase_next!=4 && phase_next!=0) || (ex && !next_ok));
    assign bad=(boot && pc_diff) || invariant || (legal && (
         ((id || ex) && state_diff) || (ex && acc_diff) || (fetch && pc_diff) ||
         ((fetch || ex) && rf_diff) || io_diff || pc_diff));
    endmodule
    """
    src=src.replace("wire [31:0] alt0=", "assign alt0=").replace("wire [31:0] alt1=","assign alt1=").replace("wire half=", "wire [31:0] alt0,alt1; wire half=")
    (folder/'m.v').write_text(src)
    yosys(folder,'read_verilog m.v; hierarchy -top check; proc; flatten; opt; check -assert; sat -verify -prove bad 0 -show phase,word,rsp,half,pc_diff,state_diff,acc_diff,rf_diff,cmd_diff,addr_diff,mask_diff,data_diff,io_diff,invariant','sat.log')
    assert 'SUCCESS!' in (folder/'sat.log').read_text()
    print(a,z,'PASS')
if __name__=='__main__':
    for tag in sys.argv[1:]:prove(*tag.split('-'))
