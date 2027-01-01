"""Bind a proven single-bit ADDSUB truth table to a library's dual-output FA."""
import re
from pathlib import Path
import sys

# Shared decoder proofs live with the FPGA implementation.
sys.path.append(str(Path(__file__).resolve().parents[1] / 'fpga'))
from rvc_dc_proof import yosys


CELLS={'nangate45':('FA_X1','CI','S','CO'),
       'saed32':('FADDX1_RVT','CI','S','CO'),
       'sky130':('sky130_fd_sc_hd__fa_1','CIN','SUM','COUT')}


def bind(work,tech):
    cell,ci,s,co=CELLS[tech]
    path=work/'d6_asic.v'
    rtl=not path.is_file()
    if rtl:
        path=work/'MuraxJtag.v'
    doc=path.read_text()
    header=f'module {cell}(input A,B,{ci}, output {s},{co});'
    (work/'fa.v').write_text(header+'\nendmodule\n')
    cpu='murax__H__system_cpu__H__'
    block=f"""
module BitAdd(input I0,I1,I3,CIN,output COUT,SUM);
  {cell} fa(.A(I0),.B(I1 ^ ~I3),.{ci}(CIN),.{s}(SUM),.{co}(COUT));
endmodule
"""
    def convert(hit):
        return f'BitAdd \\{hit[1]} ({hit[2]});'
    pat=r'^ALU \\('+cpu+r'addSubBit(?:_\d+)?)\s+\(([^;]+)\);\ndefparam \\\1 \.ALU_MODE=2;'
    if rtl:
        pattern=r'  ALU #\(\s*\.ALU_MODE \(2\)\s*\) (addSubBit(?:_\d+)?) \('
        doc,n=re.subn(pattern,r'  BitAdd \1 (',doc)
    else:
        doc,n=re.subn(pat,convert,doc,flags=re.M)
    assert n==32,n
    path.write_text(doc+block)
    # Read and simulate the actual sum and carry functions from the pinned lib.
    data=(work/'cells.lib').read_text()
    body=re.split(r'\bcell\s*\(\s*"?'+cell+r'"?\s*\)\s*\{',data,maxsplit=1)[1]
    body=re.split(r'\bcell\s*\(',body,maxsplit=1)[0]
    def function(pin):
        text=re.split(r'\bpin\s*\(\s*"?'+pin+r'"?\s*\)',body,maxsplit=1)[1]
        f=re.search(r'\bfunction\s*:\s*"([^"]+)"',text)[1]
        assert re.fullmatch(r'[\sABCIN\^\(\)*+&|!]+',f)
        return f.replace('*','&').replace('+','|')
    (work/'fa_proof.v').write_text(header+f"""
  assign {s}={function(s)};
  assign {co}={function(co)};
endmodule
"""+block+"""
module check(input a,b,cin,mode,output bad);
wire s,t,c,d;
ALU #(.ALU_MODE(2)) x(.I0(a),.I1(b),.CIN(cin),.I3(mode),.COUT(c),.SUM(s));
BitAdd y(.I0(a),.I1(b),.CIN(cin),.I3(mode),.COUT(d),.SUM(t));
assign bad=(c!=d)||(s!=t);
endmodule
""")
    yosys(work,'read_verilog fa_proof.v; hierarchy -top check; proc; flatten; opt; '
          'sat -verify -prove bad 0','fa_proof.log')
    assert 'SUCCESS!' in (work/'fa_proof.log').read_text()
    script=work/'map.ys'
    script.write_text('read_verilog -lib fa.v\n'+script.read_text())
