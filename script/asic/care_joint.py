"""One-step combinational observer on the actual PC13 datapath and its state controls."""
import argparse
import csv
from pathlib import Path
import re
import shutil
from care_ports import PORTS, WIDTH, FIELDS, GATES, rewrite, line, yosys


def span():
    offset=0
    for key,spec in PORTS.items():
        w=spec[0]
        yield key,w,f'[{offset+w-1}:{offset}]' if w>1 else f'[{offset}]'
        offset+=w


def module(text,name,inject=False,selected=None):
    body=text.split('module VexRiscv (',1)[1].split('endmodule',1)[0]
    # All live FFs incl. accumulator and both RF read values are independent
    # cut inputs. RF writes and reads are observed at their actual enables.
    body=re.sub(r'^  always @\((?:pos|neg)edge.*?^  end\n','',body,flags=re.M|re.S)
    for signal,source in [('execute_FazyShift_state','phase'),('FazyFetch_base','pc'),
                          ('FazyPipeline_upper','acc[31:2]'),('FazyPipeline_lane','acc[1:0]')]:
        body,n=re.subn(r'^  reg +(\[\d+:0\]) +'+signal+r';',r'  wire \1 '+signal+' = '+source+';',body,flags=re.M)
        assert n==1
    body=body.replace('= RegFilePlugin_regFile_spinal_port0;','= opA;')
    body=body.replace('= RegFilePlugin_regFile_spinal_port1;','= opB;')
    expr={}
    base=[]
    for key,w,s in span():
        sig=PORTS[key][1]
        base.append(sig)
        if inject and (selected is None or key in selected):
            old=line(body,sig) if key in FIELDS else sig
            expr[key]=f'((enable{s} & ({old})) | (~enable{s} & noise{s}))'
    body=rewrite(body,expr)
    gates=','.join('{'+str(w)+'{'+PORTS[key][2]+'}}' for key,w,_ in reversed(list(span())))
    return f"""module {name}(input [5:0] phase, input [12:0] pc,
    input [31:0] acc,opA,opB, input [{WIDTH-1}:0] enable,noise,
    output [{WIDTH-1}:0] care,values, output [31:0] result,busaddr,storedata,wb,
    output [12:0] nextpc, output [4:0] ra,rb,rd,cnt,output [1:0] size,
    output wr_en,mem_en,store_en,jump,target_op,serial,more,brk,short_op,load_op,
    """+body+GATES+"""
    assign care={"""+gates+"""};
    assign values={"""+','.join(reversed(base))+"""};
    assign result=FazyPipeline_result;
    assign busaddr=dBus_cmd_payload_address;
    assign storedata=storeSource;
    assign wb=lastStageRegFileWrite_payload_data;
    assign nextpc=FazyFetch_address[12:0];
    assign ra=_zz_execute_RS1;
    assign rb=_zz_execute_RS2;
    assign rd=lastStageRegFileWrite_payload_address;
    assign cnt=execute_FazyShift_nextCount;
    assign size=dBus_cmd_payload_size;
    assign wr_en=execute_REGFILE_WRITE_VALID;
    assign mem_en=execute_MEMORY_ENABLE;
    assign store_en=dBus_cmd_payload_wr;
    assign jump=execute_BRANCH_DO;
    assign target_op=(execute_BRANCH_CTRL!=BranchCtrlEnum_INC);
    assign serial=mul || shift;
    assign more=execute_CONTINUE;
    assign brk=decode_IS_EBREAK;
    assign short_op=execute_SHORT_INST;
    assign load_op=memory_LOAD_DATA;
    endmodule
    """


def miter(gold,candidate,selected=None,stress=False,search=False):
    top=module(gold,'reference')+module(candidate,'trial',stress,selected)
    top+=f"""module check(input [31:0] banks,opA,opB,freeA,freeB,acc,loadData,
    input [12:0] pc,input [5:0] phase,input [{WIDTH-1}:0] noise,output [11:0] errors,output bad);
    wire [{WIDTH-1}:0] care;
    wire need_a=care[0],need_b=care[5];
    """
    for i,typ in enumerate(('reference','trial')):
        ins=['.phase(phase)','.pc(pc)','.acc(acc)','.iBus_rsp_payload_inst(banks)',
             '.dBus_rsp_data(loadData)', '.enable(care)', '.noise(noise)']
        if i==0:
            ins+=['.care(care)','.opA(opA)','.opB(opB)']
        else:
            ins+=['.opA(need_a?opA:freeA)','.opB(need_b?opB:freeB)']
        for width,names in [(32,'result busaddr storedata wb'),(13,'nextpc'),(5,'ra rb rd cnt'),
                            (2,'size'),(1,'wr_en mem_en store_en jump target_op serial more brk short_op load_op')]:
            for key in names.split():
                top+=f'wire [{width-1}:0] {key}{i};\n'
                ins.append(f'.{key}({key}{i})')
        top+=f'{typ} m{i}('+','.join(ins)+');\n'
    if search:
        top=top.replace('output [11:0] errors',f'input [{WIDTH-1}:0] relax,output [{WIDTH-1}:0] baseline,output [11:0] errors')
        top=top.replace('.care(care)', '.care(baseline)').replace('wire need_a=', 'assign care=baseline & ~relax; wire need_a=')
    return top+"""
    wire ex=phase==4 || (phase[5] && serial0);
    wire mem=phase==2 || (phase==3 && target_op0);
    wire fetch=mem || phase==0;
    assign errors[0]=(need_a && ra0!=ra1) || (need_b && rb0!=rb1);
    assign errors[1]=(wr_en0!=wr_en1) || (wr_en0 && rd0!=rd1);
    assign errors[2]=brk0!=brk1 || short_op0!=short_op1;
    assign errors[3]=ex && (jump0!=jump1 || target_op0!=target_op1);
    assign errors[4]=ex && (more0!=more1 || (more0 && cnt0!=cnt1));
    assign errors[5]=ex && (mem_en0!=mem_en1 || (mem_en0 && (store_en0!=store_en1 || size0!=size1)));
    assign errors[6]=ex && mem_en0 && busaddr0!=busaddr1;
    assign errors[7]=ex && mem_en0 && store_en0 && storedata0!=storedata1;
    assign errors[8]=ex && (wr_en0 || more0) && result0!=result1;
    assign errors[9]=mem && wr_en0 && wb0!=wb1;
    assign errors[10]=fetch && nextpc0!=nextpc1;
    assign errors[11]=serial0!=serial1;
    assign bad=|errors;
    endmodule
    """


def prove(base, out, stress=False, selected=None):
    gold=(base/'MuraxJtag.v').read_text()
    test=gold if stress else (out/'MuraxJtag.v').read_text()
    (out/'joint.v').write_text(miter(gold,test,selected,stress))
    cmd=('read_verilog joint.v; hierarchy -top check; proc; flatten; opt; clean; '
         'check -assert; sat -verify -prove bad 0 -show banks,pc,phase,errors,noise,opA,opB')
    yosys(out,cmd,'joint.log')
    assert 'no model found: SUCCESS' in (out/'joint.log').read_text()


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('base',type=Path)
    p.add_argument('out',type=Path)
    p.add_argument('--stress',action='store_true')
    p.add_argument('--only',nargs='*')
    args=p.parse_args()
    if args.stress:
        args.out.mkdir(parents=True,exist_ok=True)
        for img in args.base.glob('MuraxJtag.v*.bin'):
            shutil.copy2(img,args.out)
    prove(args.base,args.out,args.stress,args.only)
