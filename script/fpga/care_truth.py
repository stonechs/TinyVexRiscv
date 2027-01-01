"""Recheck the complete joint mask independently and emit the compressed truth table."""
import csv
import subprocess
import sys
from pathlib import Path
from care_joint import module, miter, span, WIDTH, yosys
from care_max import classify, NAMES
from rvc_care import env


def masks(out):
    with (out/'relax.csv').open() as f:
        rows=list(csv.DictReader(f))
    assert [r['class'] for r in rows]==NAMES
    return [int(r['relax'],16) for r in rows]


def table(base,out):
    rtl=(base/'MuraxJtag.v').read_text()
    data=masks(out)
    choice=''.join(f"classid=={i}?{WIDTH}'h{v:x}:" for i,v in enumerate(data))
    wires=f"wire [{WIDTH-1}:0] relax={choice}{WIDTH}'d0;"
    src=miter(rtl,rtl,None,True,True).replace(f'input [{WIDTH-1}:0] relax,','')
    src=src.replace('output bad);','output bad);\n    wire [5:0] classid;'+classify()+wires)
    (out/'audit.v').write_text(src)
    yosys(out,'read_verilog audit.v; hierarchy -top check; proc; flatten; opt; clean; check -assert; '
          'sat -verify -prove bad 0 -show banks,pc,phase,errors,noise','audit.log')
    assert 'no model found: SUCCESS' in (out/'audit.log').read_text()
    src=module(rtl,'reference')+f"""
    module truth(input [15:0] hword,output [{WIDTH-1}:0] care,bits,output [5:0] classid);
    wire [31:0] banks={{16'd0,hword}};
    wire [12:0] pc=13'd0;
    reference g(.phase(6'd2),.pc(pc),.iBus_rsp_payload_inst(banks),.care(care),.values(bits));
    """+classify()+'endmodule\n'
    (out/'table.v').write_text(src)
    yosys(out,'read_verilog table.v; hierarchy -top truth; proc; flatten; opt; clean; check -assert; '
          'write_verilog -noattr comb.v','table.log')
    (out/'tb.v').write_text(f"""module tb;
    reg [16:0] n; wire [{WIDTH-1}:0] mask,val; wire [5:0] id;
    truth t(n[15:0],mask,val,id);
    initial begin
        for (n=0;n<65536;n=n+1) begin
            #1; if(n[1:0]!=3) $display("%d %h %h %h",id,n[15:0],mask,val);
        end
        $finish;
    end endmodule
    """)
    subprocess.run(['iverilog','-g2012','-s','tb','-o','tb.vvp','tb.v','comb.v'],cwd=out,env=env(),check=True)
    logs=subprocess.check_output(['vvp','tb.vvp'],cwd=out,env=env(),text=True)
    totals=[0,0,0]
    with (out/'truth.csv').open('w',newline='') as f:
        w=csv.writer(f)
        w.writerow(['class','input','B','C','value'])
        for row in logs.splitlines():
            if '$finish' in row:
                continue
            idx,h,mask,val=row.split()
            before=int(mask,16)
            after=before & ~data[int(idx)]
            totals[0]+=1
            totals[1]+=WIDTH-before.bit_count()
            totals[2]+=WIDTH-after.bit_count()
            w.writerow([NAMES[int(idx)],h,mask,hex(after),hex(int(val,16))])
    assert totals[0]==49152
    print('compressed rows, B and C free bits',totals)
    with (out/'masks.csv').open('w',newline='') as f:
        w=csv.writer(f)
        w.writerow(['class']+[k for k,_,_ in span()])
        for n,mask in zip(NAMES,data):
            vals=[n]
            for k,width,_ in span():
                vals.append(f'{mask & ((1<<width)-1):x}')
                mask>>=width
            w.writerow(vals)


if __name__=='__main__':
    table(*map(Path,sys.argv[1:]))
