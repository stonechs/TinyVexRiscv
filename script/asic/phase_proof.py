"""Phase-specific checks for the PC13/RVC/no-IRQ falling-edge IRAM core."""
from care_joint import miter,yosys
from care_max import classify

# ID describes the RF capture, MEM the *pre*-falling-edge commit. In the
# second half of a MEM slot the same state bits still encode MEM, but IRAM
# and PC may already hold the next instruction. EX does not rely on rsp=0.
EVENTS = """
    wire in_ex=phase==4 || phase[5];
    wire id=(phase==0 || phase==2 || phase==3) && rsp;
    wire ex=phase==4 || (phase[5] && serial0);
    wire mem=!rsp && (phase==2 || (phase==3 && target_op0));
    wire fetch=mem || (phase==0 && !rsp);
    wire [5:0] classid;
""" + classify()

def model(gold,test,normal=False):
    s=miter(gold,test).replace('module check(input','module check(input rsp,input')
    s=s.replace('.iBus_rsp_payload_inst(banks)', '.iBus_rsp_valid(rsp),.iBus_rsp_payload_inst(banks)')
    assert s.count('.iBus_rsp_valid(rsp)')==2
    s=s[:s.index('    wire ex=')]+EVENTS+s[s.index('    assign errors[0]'):]
    for k,gate in {0:'id',1:'mem',2:'id',11:'ex'}.items():
        key=f'assign errors[{k}]='
        before,tail=s.split(key)
        rhs,end=tail.split(';',1)
        s=before+key+gate+' && ('+rhs+');'+end
    if normal:
        s=s.replace('assign bad=|errors;', "assign bad=(h!=16'h9002 && h[6:0]!=7'h73) && |errors;")
    return s


def prove(gold,test,out,normal=False):
    src=model(gold,test,normal)
    (out/'phase.v').write_text(src)
    yosys(out,'read_verilog phase.v; hierarchy -top check; proc; flatten; opt; clean; check -assert; '
          'sat -verify -prove bad 0 -show banks,pc,phase,rsp,errors,opA,opB','phase.log')
    assert 'no model found: SUCCESS' in (out/'phase.log').read_text()
