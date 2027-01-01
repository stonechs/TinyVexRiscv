"""Instrument a build-local copy only. Keep downstream logic after the 86-bit cut."""
from cut import *
import re

def generate(gold=False):
    d=root/'build/v7118_socdsp0_rv32c_soc'
    s=(d/'MuraxJtag.v').read_text()
    def replace(a,b):
        nonlocal s
        assert s.count(a)==1,a
        s=s.replace(a,b)
    def inject(n,v):
        nonlocal s
        s,k=re.subn(r'(?m)^  assign '+n+r' = [^;\n]+;',f'  assign {n} = {v};',s)
        assert k==1,n
    # P1/P2 select correlated arbitrary RF words in the wrapper.
    ports='input [85:0] z,input [31:0] ra,rb,pc0,input carry0,output [319:0] sig'
    if gold:ports=ports.replace('[85:0] z','[31:0] instr')
    replace('module VexRiscv (','module VexRiscv ('+ports+',')
    decl=[]
    if gold:
        decl.append('wire [85:0] z={'+','.join(row.split()[2] for row in nets.splitlines())+'};')
    index=86
    for row in nets.splitlines():
        k,n,name=row.split()
        n=int(n)
        decl.append(f'wire [{n-1}:0] t{k}=z[{index-1}:{index-n}];')
        index-=n
        if gold:continue
        if k=='LOGIC':
            inject('execute_FazyAlu_codeHi','tLOGIC[1]')
            inject('execute_FazyAlu_codeLo','tLOGIC[0]')
        else:
            name={'Y':'decode_INSTRUCTION','F3':'execute_FazyBranch_f'}.get(k,name)
            inject(name,'t'+k)
    for key,val in [('execute_PC','pc0'),('execute_RS1','ra'),('execute_RS2','rb')]:inject(key,val)
    replace('(! execute_FazyMul_unit_live[32])','(! carry0)')
    pos=s.index('endmodule',s.index('module VexRiscv ('))
    # Observe the active input buses of the hard DSP.
    # A factor of zero masks the entire multiplicand. SB/SH store high data rides on factor.
    sig="""
    wire doStore=tMEM && tSTORE;
    wire cmp=tBR==1 && |tF3[2:1];
    wire addr=tMEM || cmp;
    wire useResult=tMW || tLOAD;
    wire useLower=addr || useResult;
    wire [31:0] fac=execute_FazyMul_factor;
    wire upperUsed=useResult;
    wire signedA=(execute_FazyMul_active && tARITH) || (tMUL && ^tMOP);
    wire signedB=tMUL && tMOP==1;
    wire [31:0] multA=execute_SRC1;
    wire [31:0] upperB={execute_LOGIC_DATA[31:21],multA[20:0]};
    wire [12:0] off={FazyFetch_offset[12:5],(tY[2] ? tY[24:23] : tY[11:10]),FazyFetch_offset[2:0]};
    assign sig={decode_IS_EBREAK,tSHORT,tBR,tWE,tMW,tMEM,tLOAD,
        tMW ? tWA : 5'b0,
        execute_FazyBranch_taken,
        execute_FazyBranch_taken ? off : 13'b0,
        FazyFetch_indirect ? rb[12:0] : 13'b0,
        tMEM ? {tSTORE,tSIZE[1],!tSIZE[1] && tSIZE[0]} : 3'b0,
        tLOAD ? {tY[13],!tY[13] && tY[12],!tY[13] && tY[14]} : 3'b0,
        doStore ? {dBus_cmd_payload_data,storeSource} : 48'b0,
        useLower ? {fac[15:0],execute_FazyMul_unit_addend} : 49'b0,
        useLower && |fac[15:0] ? {signedA && multA[31],multA} : 33'b0,
        useResult ? {execute_FazyMul_unit_writeLow,tSLT} : 2'b0,
        useResult && tSLT ? execute_SRC_LESS : 1'b0,
        upperUsed ? {signedB && fac[31],fac[31:16]} : 17'b0,
        upperUsed && |fac[31:16] ? {signedA && multA[31],upperB} : 33'b0};
"""
    start=s.index(');',s.index('module VexRiscv ('))+2
    s=s[:start]+'\n'+'\n'.join(decl)+'\n'+s[start:pos]+sig+s[pos:]
    s+="""
module LUT4 #(parameter [15:0] INIT=0)(input I0,I1,I2,I3,output F);
 assign F=INIT[{I3,I2,I1,I0}];
endmodule
module MUX2_LUT5(input I0,I1,S0,output O);
 assign O=S0 ? I1 : I0;
endmodule
module obs("""+ports+""");
 VexRiscv cpu(.z(z),.ra(ra),.rb(rb),.pc0(pc0),.carry0(carry0),.sig(sig));
endmodule
"""
    if gold:
        s=s.replace('module obs(','module baseline(').replace('cpu(.z(z),','cpu(.instr(instr),.iBus_rsp_payload_inst(instr),')
    tag='baseline' if gold else 'obs'
    (work/(tag+'.sv')).write_text(s)
    (work/(tag+'.ys')).write_text(f"""read_verilog -sv -DSYNTHESIS "{(work/(tag+'.sv')).as_posix()}"
hierarchy -top {tag}
proc
flatten
setattr -unset keep
select -module {tag}
delete * o:* %cie* %d
select -clear
opt_clean -purge
opt
check -assert
write_verilog -noattr "{(work/(tag+'.v')).as_posix()}"
""")
    run(['yosys','-s',work/(tag+'.ys')],d,tag+'.log')
    if gold:
        (work/'identity.v').write_text("""
module identity(input [31:0] w,ra,rb,pc,input carry,output bad);
 wire [85:0] z;
 wire [319:0] a,b;
 b300 dec(w,z);
 baseline orig(w,ra,rb,pc,carry,a);
 obs split(z,ra,rb,pc,carry,b);
 assign bad=a!=b;
endmodule
""")
        (work/'identity.ys').write_text("""read_verilog b300.v obs.v baseline.v identity.v
prep -top identity -flatten
sat -verify -prove bad 0 -show-inputs
""")
        run(['yosys','-s','identity.ys'],work,'identity.log')
        return
    (work/'miter.v').write_text("""
module audit(input [31:0] w,input [85:0] flip,input [31:0] ra,rb,rc,rd,input [11:0] pc,input carry,output bad);
 wire [85:0] z;
 b300 dec(w,z);
 wire [85:0] t=z^flip;
 wire [4:0] a=z[52:48],b=z[47:43],c=t[52:48],d=t[47:43];
 wire [31:0] x=a==0?0:ra;
 wire [31:0] y=b==0?0:b==a?x:rb;
 wire [31:0] u=c==0?0:c==a?x:c==b?y:rc;
 wire [31:0] v=d==0?0:d==a?x:d==b?y:d==c?u:rd;
 wire [319:0] gold,gate;
 obs lhs(z,x,y,{19'b0,pc,1'b0},carry,gold);
 obs rhs(t,u,v,{19'b0,pc,1'b0},carry,gate);
 assign bad=gold!=gate;
endmodule
""")
    aig('audit','b300.v obs.v miter.v')
def aig(top,files):
    (work/(top+'.ys')).write_text(f"""read_verilog {files}
synth -top {top} -flatten -noabc
aigmap
opt_clean
check -assert
write_aiger -ascii -symbols {top}.aag
""")
    run(['yosys','-s',top+'.ys'],work,top+'.log')
if __name__=='__main__':
    generate()
    generate(True)
