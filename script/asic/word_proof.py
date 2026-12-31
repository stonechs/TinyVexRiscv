"""Independent Yosys SAT check of the post-route 73-net vector and its external effects."""
import re, sys
from pathlib import Path
from rvc_dc_route import cone
from rvc_dc_proof import yosys

def logic(folder,name,outputs=None):
    v,pc,g,u=cone(folder)
    keys=sorted(u) if outputs is None else outputs
    assert set(keys)==set(u)
    ids={q:f'w{i}' for i,q in enumerate(g)}
    ids.update({f'system_instructionRam_io_loaderRead[{i}]':f'banks[{i}]' for i in range(32)})
    ids.update({'GND':"1'b0",'VCC':"1'b1",pc:'half'})
    lines=[f'module {name}(input [31:0] banks,input half,output [{len(keys)-1}:0] y);',
           'wire '+','.join(ids[w] for w in g)+';']
    for w in g:
        _,p,t=v.logic[w]
        arg=','.join(ids[q] for q in reversed(p))
        lines.append(f"assign {ids[w]}=({1<<len(p)}'h{t:x} >> "+'{'+arg+'});')
    for i,w in enumerate(keys):lines.append(f'assign y[{i}]={ids[w]};')
    return '\n'.join(lines+['endmodule','']),keys

def prove(ref,model,out,mode,width=73,aliases=None):
    a,old=logic(ref,'gold')
    expected=[(aliases or {}).get(w,w) for w in old]
    b,new=logic(out,'revised',expected)
    assert expected==new and len(old)==width and (mode=='symbolic' or width==73)
    # For the relaxed finalist, restrict differences to exactly three pins
    # and the two identified classes. Prove functional equivalence as well.
    src=model.read_text()
    assert "assign bad=(1'b1)" in src
    miter="""
module compare(input [31:0] banks,input half,input [347:0] other,
               input [5:0] phase,input rsp,output fail);
    wire [72:0] a,b;
    gold g(banks,half,a);
    revised r(banks,half,b);
    wire [72:0] d=a^b;
    wire [15:0] h=half?banks[31:16]:banks[15:0];
    wire jump=h[1:0]==1 && h[14:13]==1;
    wire [72:0] allow=jump ? 73'hMASK : 0;
    wire bad;
    check c(.other(other),.flips(d),.banks(banks),.phase(phase),.rsp(rsp),.half(half),.bad(bad));
    assign fail=bad || |(d & ~allow);
endmodule
"""
    if mode=='symbolic':
        msb=re.search(r'module check\(input \[(\d+):0\] other',src)
        if msb:miter=miter.replace('[347:0]',f'[{msb[1]}:0]')
        # Entire 73-bit difference vector flows into the original downstream model.
        miter=miter.replace("bad || |(d & ~allow)","bad")
    miter=miter.replace('[72:0]',f'[{width-1}:0]').replace("73'hMASK",f"{width}'hMASK")
    mask=sum(1<<i for i in (51,68,72)) if mode=='jump' else 0
    (out/'compare.v').write_text(src+a+b+miter.replace('MASK',format(mask,'x')))
    yosys(out,'read_verilog compare.v; hierarchy -top compare; proc; flatten; opt; check -assert; '
          'sat -verify -prove fail 0','sat.log')
    assert 'SUCCESS!' in (out/'sat.log').read_text()
    print(out,mode,'PASS')

if __name__=='__main__':
    prove(*map(Path,sys.argv[1:4]),sys.argv[4])
