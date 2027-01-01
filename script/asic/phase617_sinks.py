"""Whole CPU sink miter for changes crossing the old decoder cut."""
from phase617 import *
from dc8_domain import REACH

def prove(a,z,folder,*,probes=None,trace=None):
    """Compare routed primitives on their active edge with shared free PI values."""
    folder.mkdir(exist_ok=True,parents=True)
    assert a.q==z.q
    pc,=[p['Q'] for n,(k,p) in a.cells.items() if n.startswith(BASE+'_1_') and k.startswith('DFF')]
    ids={w:f'banks[{i}]' for i,w in enumerate(BANKS)}
    ids.update({w:f'phase[{i}]' for i,w in enumerate(a.q)})
    ids.update({'GND':"1'b0",'VCC':"1'b1",pc:'half',RSP:'rsp',
                'loader_status[4]':"1'b0",'murax/resetCtrl_systemReset':"1'b0"})
    wires=[]
    width=10 if trace else 8
    @lru_cache(None)
    def value(v,w):
        if w in ids:return ids[w]
        if w not in v.logic or v.logic[w][2] is None:
            assert a.logic.get(w)==z.logic.get(w),w
            ids[w]=f'other[{len(ids)}]'
            return ids[w]
        n,p,t=v.logic[w]
        arg=','.join(value(v,q) for q in reversed(p))
        s=f'v{len(wires)}'
        term=f"({1<<len(p)}'h{t:x} >> "+'{'+arg+'})'
        if probes is not None and v is z and w in probes:
            term+=f" ^ (probe=={width}'d{probes[w]})"
        wires.append(f"wire {s}="+term+';')
        return s
    checks={'pos':[],'neg':[]}
    def compare(edge,p,q,ce,pins):
        def diff(x,y):
            return '('+value(a,x)+'^'+value(z,y)+')'
        ena=p.get(ce,'VCC')
        cond=value(a,ena)
        tests=checks[edge]
        tests.append(diff(ena,q.get(ce,'VCC')))
        for pin in pins:
            gate=cond
            if pin=='DI' and ce=='CE':gate+=' && '+value(a,p['WRE'])
            for x,y in zip(bits(p[pin]),bits(q[pin]),strict=True):
                tests.append('('+gate+' && '+diff(x,y)+')')
    def fixed(v):
        return {n:(k,{key:w for key,w in p.items() if key!='DO' or k!='SP'})
                for n,(k,p) in v.cells.items() if not k.startswith('LUT')}
    assert fixed(a)==fixed(z)
    for n,(k,p) in a.cells.items():
        if not n.startswith('murax/'):continue
        if not (k.startswith('DFF') or k in ('SP','SDPB')):continue
        q=z.cells[n][1]
        if k=='SDPB':
            compare('pos',p,q,'CEB',['ADB'])
            compare('neg',p,q,'CEA',['ADA','DI'])
        else:
            edge='pos' if p['CLK']=='sys_clk' else 'neg'
            assert edge=='pos' or a.cells[a.logic[p['CLK']][0]][0]=='INV'
            compare(edge,p,q,'CE',['D'] if k!='SP' else ['AD','WRE','DI'])
    pos,neg=[' ||\n'.join(checks[x]) for x in ('pos','neg')]
    if trace:
        values=','.join(value(a,w) for w in reversed(trace))
    src=f"""module compare(input [{len(ids)}:0] other, input [31:0] banks,
        input half,rsp,input [5:0] phase,output bad);
        wire [15:0] h=half?banks[31:16]:banks[15:0];
        wire [5:0] phase_next=0;
        wire id=(phase==0 || phase==2 || phase==3) && rsp;
        wire ex=phase==4 || phase[5];
        wire fetch=(phase==0 || phase==2 || phase==3) && !rsp;
    """+E_PROFILE+REACH+'\n'.join(wires)+f"""
        wire pos_diff={pos};
        wire neg_diff={neg};
        assign bad=(phase==0 && !rsp && neg_diff) ||
          (supported && (id || reachable) &&
          (((id || ex) && pos_diff) || ((fetch || ex) && neg_diff)));
    endmodule
    """
    if trace:
        assert a is not z and len(probes)<1023
        src=src.replace('output bad);',f'input [9:0] probe,output [{len(trace)-1}:0] taps,output bad);')
        src=src.replace('    assign bad=', '    assign taps={'+values+'};\n    assign bad=')
        (folder/'trace.v').write_text(src)
        yosys(folder,'read_verilog trace.v; hierarchy -top compare; proc; flatten; opt; check -assert; '
              'write_smt2 -stbv trace.smt2; sat -verify -set probe 1023 -prove bad 0','trace.log')
        return
    if probes is not None:
        from phase617_class import SPLIT
        assert len(probes)<255 and a is not z
        src=src.replace('output bad);','input [7:0] probe,output [3:0] category,output [2:0] evt,output bad);')
        src=src.replace('    assign bad=',SPLIT+"""
        assign category=cls;
        assign evt=id ? 0 : (ex ? (phase[5]?2:1) : (phase==2 ? 3 : (phase==3 ? 4 : 5)));
        assign bad=""")
        (folder/'probes.v').write_text(src)
        yosys(folder,'read_verilog probes.v; hierarchy -top compare; proc; flatten; opt; check -assert; '
              'write_smt2 -stbv probes.smt2; sat -verify -set probe 255 -prove bad 0','probes.log')
        return
    (folder/'sinks.v').write_text(src)
    yosys(folder,'read_verilog sinks.v; hierarchy -top compare; proc; flatten; opt; check -assert; '
          'sat -verify -prove bad 0 -show phase,word,rsp,half,pos_diff,neg_diff','sinks.log')
    assert 'SUCCESS!' in (folder/'sinks.log').read_text()
    print('sink proof PASS',folder,flush=True)

if __name__=='__main__':
    for key in sys.argv[1:]:
        d=RUN/key/'audit'
        prove(expanded(REF/'audit')[0],expanded(d)[0],d)
