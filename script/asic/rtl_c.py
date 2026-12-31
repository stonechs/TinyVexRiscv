"""Measure RTL variants on ahi_ref. Never tune physical settings or exempt opcodes."""
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from care_ports import line
from mux_space import read_gold,Z,FIELD
from phase_run import render
from phase_stats import stats,SDC,RF25,PNR
from rtl_ab import module,OBS,INPUTS,declarations,yosys
from rvc_dc_route import GOWIN

def solve(gold,trial,out):
    top=''
    for i,text in enumerate([gold,trial]):
        src=module(text).replace('module raw(',f'module raw{i}(output serial,output [1:0] branch,')
        top+=src.replace('endmodule','assign serial=execute_FazyShift_step; assign branch=execute_BRANCH_CTRL; endmodule')
    top+='module check('+declarations(INPUTS,'input')+',output [5:0] error,output bad);\n'
    for i in range(2):
        conns=[f'.{k}({k})' for k in INPUTS]
        for k,(w,_) in OBS.items():
            top+=f'wire [{w-1}:0] {k}{i};\n'
            conns.append(f'.out_{k}({k}{i})')
        if i==0:
            top+='wire serial; wire [1:0] branch;\n'
            conns+=['.serial(serial)','.branch(branch)']
        top+=f'raw{i} u{i}('+','.join(conns)+');\n'
    top+="""
    wire id=rsp && (phase==0 || phase==2 || phase==3);
    wire run=phase==4 || (phase[5] && serial);
    wire commit=!rsp && (phase==2 || (phase==3 && |branch));
    wire fetch=commit || (!rsp && phase==0);
    assign error[0]=id && (read0!=read1 || (read0 && (ra0!=ra1 || rb0!=rb1)));
    assign error[1]=(id||run) && state0!=state1;
    assign error[2]=run && (advance0!=advance1 || result0[31:2]!=result1[31:2] ||
                            (advance0 && result0[1:0]!=result1[1:0]));
    assign error[3]=run && (issue0!=issue1 || (issue0 && (store0!=store1 || bus0!=bus1 ||
           size0!=size1 || (store0 && (data0!=data1 || source0!=source1)))));
    assign error[4]=commit && (write0!=write1 || (write0 && (rd0!=rd1 || wb0!=wb1)));
    assign error[5]=fetch && (fetch0!=fetch1 || (fetch0 && addr0!=addr1));
    assign bad=|error;
    endmodule
    """
    (out/'phase.v').write_text(top)
    yosys(out,'read_verilog phase.v; hierarchy -top check; proc; flatten; opt; clean; check -assert; '
          'sat -verify -prove bad 0 -show banks,pc,phase,rsp,error,opA,opB,acc','phase.log')
    assert 'no model found: SUCCESS' in (out/'phase.log').read_text()

def change(text,key,expr):
    old=line(text,key)
    match='  assign '+key+' = '+old+';'
    assert text.count(match)==1,key
    return text.replace(match,'  assign '+key+' = '+expr+';')

def wire(text,key,width,expr):
    start=text.index(');',text.index('module VexRiscv ('))+2
    text=text[:start]+f'\n  wire [{width-1}:0] {key};'+text[start:]
    anchor='  assign '+FIELD+' = '
    assert text.count(anchor)==1
    return text.replace(anchor,f'  assign {key} = {expr};\n'+anchor)

def make(gold,name):
    t=gold
    for key in name.split('-'):
        if key=='base':continue
        if key in ('a','b'):
            # Share A/X or B/Y selection. Keep U/J and spliced immediates
            # for the real ID address, including normally unused RF reads.
            t=render(t,{'a':'c','b':'d'}[key])
            if key=='b':
                t=change(t,'FazyRegFile_second','(decode_INSTRUCTION[24:20] | phaseLane)')
            else:
                t=change(t,'FazyRegFile_first','(decode_INSTRUCTION[19:15] | phaseLane)')
        elif key in ('ra','rb'):
            pin='FazyRegFile_'+('first' if key=='ra' else 'second')
            t=wire(t,'sharedRF',5,'(iBus_rsp_valid ? '+line(t,pin)+' : memory_INSTRUCTION[11:7])')
            t=change(t,pin,'sharedRF')
            t=change(t,'lastStageRegFileWrite_payload_address','sharedRF')
        else:
            t=logic(t,key)
    return t

def logic(t,key):
    # C2. Reuse mutually exclusive integer, logic and shift predicates.
    src='execute_FazySrc_'
    if key=='logic':
        k=src+'useA'
        old=line(t,k)
        tail=old[old.index('((! execute_FazySrc_inst[2])'):]
        assert 'useA_2' in tail
        return change(t,k,old[:-len(tail)]+'(!execute_INSTRUCTION[2] && !(execute_FazyAlu_lo || execute_FazyAlu_hi)))))')
    if key=='mul':
        t=change(t,'FazyPipeline_oddOp',"(FazyPipeline_op == 4'b0101 && execute_INSTRUCTION[25])")
        return change(t,'FazyPipeline_unsupported','(|execute_INSTRUCTION[31:26] || execute_INSTRUCTION[14])')
    if key=='upper':
        # Inspect normalized native T directly, H already uses decompressed fields.
        t=change(t,'FazyPipeline_oddOp',"(FazyPipeline_op == 4'b0101 && execute_NATIVE[25])")
        return change(t,'FazyPipeline_unsupported','(|execute_NATIVE[31:26] || execute_INSTRUCTION[14])')
    if key=='shift':
        t=change(t,src+'shifting','execute_FazyShift_shift')
        return change(t,'execute_FazyShift_shift','(FazyPipeline_shiftOp && (execute_INSTRUCTION[14] || FazyPipeline_fn30 || !execute_INSTRUCTION[25]))')
    if key=='reg':
        return change(t,src+'regOperand','(execute_FazySrc_split && (execute_INSTRUCTION[6] || execute_INSTRUCTION[4]))')
    if key=='group':
        t=change(t,'FazyPipeline_aluWrite','(FazyPipeline_intOp || (!execute_INSTRUCTION[6] && execute_INSTRUCTION[4] && execute_INSTRUCTION[2]))')
        t=change(t,'execute_FazyAlu_bit0','(memory_FazyDBus_slt ? execute_SRC_LESS : execute_SRC_ADD_SUB[0])')
        t=change(t,'execute_FazyShift_high','(!memory_FazyDBus_lb)')
        return change(t,src+'shifting','execute_FazyShift_shift')
    if key=='branch':
        return change(t,'execute_FazyBranch_taken','(execute_BRANCH_CTRL[1] || (execute_BRANCH_CTRL[0] && execute_FazyBranch_compare))')
    # C3. Retain the dedicated I/B/J offset at redirect; in register
    # shifts the normal low immediate and the initial count are disjoint.
    if key in ('amount','split'):
        return render(t,'a' if key=='amount' else 's')
    if key=='offset':
        return change(t,src+'split','('+Z+'_19 || '+Z+'_27 || (execute_NATIVE[5] && !execute_NATIVE[2]))')
    if key in ('store','storeq'):
        return render(t,'b' if key=='store' else 'bq')
    if key=='read':
        return render(t,'ra')
    if key=='common':
        # Share the OR of the I and S groups before the low operand LUTs.
        t=wire(t,'fromReg',1,'(execute_FazyShift_shift && execute_INSTRUCTION[5])')
        t=change(t,src+'lowImm',"(({5{fromReg}} & execute_RS2[4:0]) | ({5{!fromReg && execute_FazySrc_split}} & execute_INSTRUCTION[11:7]) | ({5{!execute_FazySrc_split}} & execute_INSTRUCTION[24:20]))")
        return change(t,'execute_FazyShift_firstAmount',src+'lowImm')
    if key.startswith('lut') and set(key[3:])<=set('imarfs'):
        from rtl_c_lut import map_rtl
        return map_rtl(t,key,change)
    raise ValueError(key)

def job(base,root,name):
    d=root/name
    d.mkdir(parents=True,exist_ok=False)
    gold=read_gold(base)
    assert (base/SDC).read_text().count(RF25)==1
    assert 'INS_LOC "murax/system_cpu/' not in (base/SDC.with_suffix('.cst')).read_text()
    t=make(gold,name)
    shutil.copytree(base/'rtl',d/'rtl')
    for p in ['build_gowin.tcl','MuraxV4.8.44.gprj','gw_jtag.v',*[x.name for x in base.glob('MuraxJtag.v*.bin')]]:
        shutil.copy2(base/p,d/p)
    (d/'MuraxJtag.v').write_text(t)
    try:solve(gold,t,d)
    except subprocess.CalledProcessError:
        print(name,'SAT fail',flush=True)
        return
    print(name,'SAT pass',flush=True)
    with (d/'gowin.log').open('w') as f:
        subprocess.run([GOWIN,'build_gowin.tcl'],cwd=d,stdout=f,stderr=subprocess.STDOUT,check=True)
        assert (d/PNR/'MuraxV4.fs').is_file()
        subprocess.run([sys.executable,'-B',Path(__file__).with_name('cls_audit.py'),d/PNR,d/'cls.csv'],
                       stdout=f,check=True)
    r=stats(d)
    print(*r[:10],*r[-3:],flush=True)
    (d/'status.txt').write_text(r[-1])

if __name__=='__main__':
    base,root=map(Path,sys.argv[1:3])
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(lambda n:job(base,root,n),sys.argv[3:]))
