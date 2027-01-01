"""Extract and verify the 33-input combinational boundary of Atto 7.1.18."""
from pathlib import Path
import subprocess,sys
root=Path(__file__).resolve().parents[2]
work=root/'build/truth33'
doc=root/'docs/atto_rvc_dc'
# Ordered MSB first. Entries are actual RTL nets, not ISA aliases.
nets="""Y 32 execute_INSTRUCTION
SHORT 1 execute_SHORT_INST
P1 5 _zz_execute_RS1
P2 5 _zz_execute_RS2
WA 5 lastStageRegFileWrite_payload_address
WE 1 execute_REGFILE_WRITE_VALID
MW 1 memory_REGFILE_WRITE_VALID
SRC1 2 execute_SRC1_CTRL
SRC2 2 execute_SRC2_CTRL
ZERO 1 execute_SRC2_FORCE_ZERO
UNS 1 execute_SRC_LESS_UNSIGNED
SUB 1 execute_SRC_USE_SUB_LESS
BR 2 execute_BRANCH_CTRL
F3 3 execute_INSTRUCTION[14:12]
SHIFT 2 execute_SHIFT_CTRL
MUL 1 execute_IS_MUL
SLT 1 execute_IS_SLT
LOGIC 2 {execute_FazyAlu_codeHi,execute_FazyAlu_codeLo}
DSP 1 execute_FazyAlu_dsp
MEM 1 execute_MEMORY_ENABLE
STORE 1 execute_MEMORY_STORE
SIZE 2 dBus_cmd_payload_size
LOAD 1 FazyPipeline_isLoad
LO 5 execute_FazySrc_lowImm
RS 1 execute_FazySrc_rs
PC 1 execute_FazySrc_pc
IM 1 execute_FazySrc_im
MOP 2 execute_FazyMul_op
LEFT 1 execute_FazyMul_left
ARITH 1 execute_FazyMul_unit_arithmetic"""
fields={a:int(b) for a,b,_ in (line.split() for line in nets.splitlines())}
width=sum(fields.values())
def run(cmd,cwd,log):
    with (work/log).open('w') as f:
        subprocess.run(cmd,cwd=cwd,stdout=f,stderr=subprocess.STDOUT,check=True)
def extract(tag,suffix):
    d=root/('build/v7118_socdsp0_rv32c'+suffix+'_soc')
    src=(d/'MuraxJtag.v').read_text()
    assert 'assign io_cpuData = (rvcHalf ? {banks[15 : 0],banks[31 : 16]} : banks);' in src
    assert ('module RvcCut(' in src)==(tag=='b300')
    ports=f'output wire [{width-1}:0] z'
    src=src.replace('module VexRiscv (','module VexRiscv ('+ports+',',1)
    idx=src.index('endmodule',src.index('module VexRiscv ('))
    src=src[:idx]+'assign z={'+','.join(line.split()[2] for line in nets.splitlines())+'};\n'+src[idx:]
    src+=f"""module {tag}(input [31:0] w,{ports});
 VexRiscv cpu(.iBus_rsp_payload_inst(w),.z(z));
endmodule
"""
    tmp=work/(tag+'.sv')
    tmp.write_text(src)
    ys=work/(tag+'.ys')
    ys.write_text(f"""read_verilog -sv -DSYNTHESIS "{tmp.as_posix()}"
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
    run(['yosys','-s',ys],d,tag+'.log')
if __name__=='__main__':
    work.mkdir(exist_ok=True,parents=True)
    extract('b300','')
    extract('ref','_readable')
    (work/'tb.v').write_text(f"""module tb;
 reg [31:0] w;
 wire [{width-1}:0] a,b;
 refcut x(w,a); b300 y(w,b);
 integer i;
 initial for(i=0;i<65536;i=i+1) begin
 w=i; #1; if(^{{a,b}}===1'bx) $fatal(1,"unknown");
 $display("%b %b",a,b);
 end
 endmodule
""")
    import re
    (work/'ref.v').write_text(re.sub(r'\bref\b','refcut',(work/'ref.v').read_text()))
    run(['iverilog','-g2012','-s','tb','-o','sim','tb.v','ref.v','b300.v'],work,'compile.log')
    run(['vvp','sim'],work,'values.txt')
    print(width, 'bits',sum(1 for _ in (work/'values.txt').open()),'vectors')
