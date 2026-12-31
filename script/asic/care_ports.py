"""Consumer cut for the PC13, RF25, IRQ-off generated CPU at a7918386."""
import csv
from pathlib import Path
import re
import shutil
import sys
from rvc_dc_route import cone, PNR, CPU
from rvc_dc_proof import yosys

# Gates evaluated on the original decode, never on speculative field values.
# Output fields, width, precise consumer connection and active condition.
# The two shared immediate lanes also feed direct PC targets and U operands.
LIVE = "1'b1"
FIELDS = {
    'ra': (5,'FazyRegFile_first','needA'),
    'rb': (5,'FazyRegFile_second','needB'),
    'rd': (5,'lastStageRegFileWrite_payload_address','wr'),
    'low': (5,'execute_FazySrc_lowImm','imm || direct || upper'),
    'branch': (3,'execute_FazyBranch_f','cond'),
    'size': (2,'dBus_cmd_payload_size','mem'),
    'mulfn': (2,'execute_FazyShift_op','mul || shift'),
    'signedmul': (1,'execute_FazySrc_signedMul','mul'),
    'store': (1,'execute_MEMORY_STORE','mem'),
    'lessU': (1,'execute_SRC_LESS_UNSIGNED','memory_FazyDBus_slt || (cond && (x[14] || x[13]))'),
    'sub': (1,'execute_SRC_USE_SUB_LESS','!mul && (wr || mem || cond || shift)'),
    'zeroB': (1,'execute_SRC2_FORCE_ZERO','x[2] && wr'),
    'load': (1,'memory_LOAD_DATA','wr || shift || mul'),
    'slt': (1,'memory_FazyDBus_slt','wr || shift || mul'),
    'lo': (1,'execute_FazyAlu_lo','wr || mul || shift'),
    'hi': (1,'execute_FazyAlu_hi','wr || mul || shift'),
    'src': (2,'execute_SRC1_CTRL','wr || mem || cond || shift || mul || direct || indirect'),
    'reg': (1,'execute_FazySrc_regOperand','wr || mem || cond || shift || mul'),
    'ctrl': (2,'execute_BRANCH_CTRL',LIVE),
    'write': (1,'execute_REGFILE_WRITE_VALID',LIVE),
    'memory': (1,'execute_MEMORY_ENABLE',LIVE),
    'multiply': (1,'execute_IS_MUL',LIVE),
    'short': (1,'execute_SHORT_INST',LIVE),
    'breakpoint': (1,'decode_IS_EBREAK',LIVE),
    'shift': (2,'execute_SHIFT_CTRL',LIVE),
    'delta': (13,'execute_PC_OFFSET','direct'),
    'pcstep': (13,'FazyFetch_step',LIVE),
}
# Each occurrence below is a separate pin, not a global assignment to a
# shared instruction bit. Slice positions in the replacement use the signal
# from the left column and never change the decoder that determines the mask.
PINS = {
    'shamt': (5,'execute_INSTRUCTION[24 : 20]','shift && !x[5]', ['execute_FazyShift_firstAmount']),
    'byReg': (1,'execute_INSTRUCTION[5]','shift',['execute_FazyShift_firstAmount']),
    'right': (1,'execute_INSTRUCTION[14]','shift',['execute_FazyShift_right','execute_FazyShift_index']),
    'arith': (1,'execute_FazySrc_inst[30]','shift',['execute_FazySrc_invert']),
    'shiftSign': (1,'execute_FazySrc_inst[14]','shift',['execute_FazySrc_invert']),
    'fillDir': (1,'execute_INSTRUCTION[14]','shift',['_zz_FazyPipeline_result']),
    'fillArith': (1,'FazyPipeline_fn30','shift',['_zz_FazyPipeline_result']),
    'fillMul': (2,'execute_INSTRUCTION[13 : 12]','mul',['_zz_FazyPipeline_result']),
    'useMul': (2,'execute_FazySrc_inst[13 : 12]','mul',['execute_FazySrc_useA']),
    'loadSign': (1,'memory_INSTRUCTION[14]','ld && wr && !x[13]',['memory_FazyDBus_sign']),
    'loadHalf': (1,'memory_INSTRUCTION[12]','ld && wr && !x[13]',['memory_FazyDBus_selectUpper']),
    'loadByte': (2,'memory_INSTRUCTION[13 : 12]','ld && wr',['memory_FazyDBus_lb']),
    'loadWord': (1,'memory_INSTRUCTION[13]','ld && wr',['memory_FazyDBus_fill','memory_FazyDBus_pick']),
    'immSign': (1,'execute_FazySrc_inst[31]','imm',['execute_FazySrc_pick']),
    'delta2': (13,'_zz_execute_PC_DELTA','direct',['execute_PC_DELTA']),
}
for i in range(12,32):
    gate = 'upper' if i < 20 or i == 31 else ('upper || direct' if i >= 25 else 'upper')
    PINS['u'+str(i)] = (1,f'execute_FazySrc_inst[{i}]',gate,
                          ['wideMux_64_I0' if i == 12 else f'gowinLut_{i+57}_I0'])
for i in range(20,31):
    PINS['im'+str(i)] = (1,f'execute_FazySrc_inst[{i}]','imm',[f'gowinLut_{i+36}_I3'])
PORTS = {**FIELDS, **PINS}
WIDTH = sum(x[0] for x in PORTS.values())
# Gates use gold outputs so perturbations cannot turn off comparisons.
GATES = """
    wire [31:0] x = execute_INSTRUCTION;
    wire mem = execute_MEMORY_ENABLE, ld = memory_LOAD_DATA, wr = execute_REGFILE_WRITE_VALID;
    wire cond = execute_BRANCH_CTRL==1, direct = cond || execute_BRANCH_CTRL==2;
    wire indirect = execute_BRANCH_CTRL==3, upper = execute_SRC1_CTRL==1;
    wire mul = execute_IS_MUL, shift = |execute_SHIFT_CTRL;
    wire imm = indirect || (!x[2] && !execute_FazySrc_regOperand && !shift);
    wire needA = !x[2] || indirect || mul || shift;
    wire needB = execute_FazySrc_regOperand || (mem && execute_MEMORY_STORE) || mul || (shift && x[5]);
"""


def line(text, dst):
    match = re.findall(r'^  assign '+re.escape(dst)+r' = (.*);$',text,re.M)
    if len(match) != 1:
        raise ValueError((dst,len(match)))
    return match[0]


def rewrite(text, choices):
    for name, value in choices.items():
        spec = PORTS[name]
        if name in FIELDS:
            key = spec[1]
            old = line(text,key)
            text = text.replace('  assign '+key+' = '+old+';', '  assign '+key+' = '+value+';')
        else:
            for key in spec[3]:
                old = line(text,key)
                if spec[1] not in old:
                    raise ValueError((name,key,old))
                text = text.replace('  assign '+key+' = '+old+';',
                                    '  assign '+key+' = '+old.replace(spec[1],value)+';')
    return text


def extract(rtl, dst):
    dst.mkdir(parents=True,exist_ok=False)
    # Copy only the netlist. cone() emits its diagnostic file beside this copy.
    (dst/PNR).mkdir(parents=True)
    shutil.copy2(rtl/PNR/'MuraxV4.vo',dst/PNR/'MuraxV4.vo')
    v,pc,g,users = cone(dst)
    assert len(g)==204 and len(users)==73 and sum(map(len,users.values()))==278
    with (dst/'sinks.csv').open('w',newline='') as f:
        w=csv.writer(f)
        w.writerow(['net','sink','primitive'])
        for net in sorted(users):
            for sink in users[net]:
                w.writerow([net,sink,v.cells[sink.rsplit('/',1)[0]][0]])
    text=(rtl/'MuraxJtag.v').read_text()
    with (dst/'ports.csv').open('w',newline='') as f:
        w=csv.writer(f)
        w.writerow(['port','bits','consumers','source','active'])
        for k,s in PORTS.items():
            w.writerow([k,s[0],s[1] if k in FIELDS else ' '.join(s[3]),
                        line(text,s[1]) if k in FIELDS else s[1],s[2]])
    print('A: 204 LUT, 73 nets, 278 pins;',len(PORTS),'groups',WIDTH,'bits')
    rewrite(text,{k:'test_'+k for k in PORTS})


if __name__ == '__main__':
    extract(*map(Path,sys.argv[1:]))
