"""Project single-bit and ordered joint care from the automatic B observer."""
import json, re, shutil
from auto_decode import TOP, DEC, PREP, run, labels, dump, anchors
from auto_consumers import probe
from rtl_c import change
from care_ports import line
from rvc_dc import FIELD
from rtl_d_care import project

NAMES = ['inst[1:0]'] + [f'inst[{i}]' for i in range(2,32)] + ['short'] + [f'lowImm[{i}]' for i in range(5)]


def instrument(out, rtl, raw, gold=None):
    out.mkdir(parents=True)
    for image in raw.glob('MuraxJtag.v*.bin'):
        shutil.copy2(image,out/image.name)
    body = rtl.split('module VexRiscv (')[1].split('endmodule')[0]
    if gold is not None:
        restored=re.sub(r'^  (?:wire c4_\w+;|LUT\d #.*? c4m_.*?;)\n','',rtl,flags=re.M)
        for k in [FIELD, 'execute_SHORT_INST', 'execute_FazySrc_lowImm']:
            if line(body,k)!=line(gold,k):
                restored=change(restored,k,line(gold,k))
                body=change(body,k,'delta ? ('+line(body,k)+') : ('+line(gold,k)+')')
        if restored!=gold:
            raise ValueError('Unverified changes outside the C-stage cut')
        width=1
    else:
        width=37
        for k,mask in [(FIELD,'{delta[30:0],delta[0]}'),('execute_SHORT_INST','delta[31]'),
                       ('execute_FazySrc_lowImm','delta[36:32]')]:
            body = change(body,k,'('+line(body,k)+') ^ '+mask)
    observe_fields(out, body, width)
    if gold is not None:
        run(out,'compare','read_verilog -defer +/gowin/cells_sim.v; read_verilog cpu.v consumer.v check.v; '
            'hierarchy -check -top check; proc; flatten; opt; check -assert; '
            'sat -verify -set flips 1 -prove bad 0 -show banks,half,rsp,phase,changed')
        return
    text=(out/'check.v').read_text().replace('output bad);','output bad,output [2:0] eventno);')
    text=text.replace('endmodule','assign eventno=id?0:ex?1:iter?2:mem?3:redirect?4:5;\nendmodule')
    (out/'mapped.v').write_text(text)
    dump(out/'names.json',NAMES)
    run(out,'prep','read_verilog -defer +/gowin/cells_sim.v; read_verilog cpu.v consumer.v mapped.v; '
        'hierarchy -check -top check; proc; flatten; opt; setundef -zero; opt; check -assert; write_smt2 -stbv mapped.smt2; '
        'techmap; opt; aigmap; write_json graph.json')


def observe_fields(out, body, width):
    """Build the same edge-aware consumer and progress proof for any field perturbation."""
    (out/'perturb.v').write_text(f'module VexRiscv (input [{width-1}:0] delta,'+body+'endmodule\n')
    run(out,'perturb','read_verilog -lib +/gowin/cells_sim.v; read_verilog perturb.v; '+
        PREP+'select VexRiscv; write_json -selected perturbed.json')
    m=json.loads((out/'perturbed.json').read_text())['modules'][TOP]
    bits=m['ports'].pop('delta')['bits']
    (out/'cpu.v').write_text(f'module {DEC}(input [31:0] banks,input half,output [{width-1}:0] decoded);\n'
                             'assign decoded=0;\nendmodule\n')
    probe(out,m,set(),bits,None,labels(m),serial=m['netnames']['execute_FazyShift_step']['bits'],
          branch=m['netnames']['execute_BRANCH_CTRL']['bits'])
    check_progress(out)


def masks(out, fields, mode):
    from auto_c_fields import unpack
    def immediate(b):
        bits=unpack(b,fields)
        return bits[33:38]+bits[25:32]+[bits[31]]*20
    other=json.loads((out/'consumers.json').read_text())['other']
    # Operand substitution only accelerates witness generalization. Use the
    # actual Q port order, including the split accumulator and non-linear IDs.
    def group(name, n):
        return [other.index(f'{name}[{i}]') for i in range(n)]
    sources=[group('execute_RS1',32),group('execute_RS2',32),
             group('FazyPipeline_lane',2)+group('FazyPipeline_upper',30)]
    project(out,mode,immediate,sources)


def check_progress(out):
    """Prove that an EX transition preserves the two instruction guards.

    The board holds the fetched banks and PC half throughout EX. Let every
    other register and external input at the next observation be arbitrary.
    """
    data=json.loads((out/'consumers.json').read_text())
    m=json.loads((out/'perturbed.json').read_text())['modules'][TOP]
    name=labels(m)[anchors(m)[2][0]]
    state,=[s for s in data['observations'] if s['name']=='FF.'+name]
    enable=state['enable'].replace('@','a')
    value=state['value'].replace('@','a')
    last=len(data['pins'])-1
    other=len(data['other'])-1
    ports=json.loads((out/'consumer.json').read_text())['modules']['Consumer']['ports']
    n=len(ports['decoded']['bits'])
    order=sum((m['netnames'][k]['bits'] for k in ('execute_FazyShift_step','execute_BRANCH_CTRL')),[])
    if len(order)!=3 or data['pins'][-3:]!=list(map(labels(m).get,order)):
        raise ValueError('Unexpected stage guard ordering')
    top=f"""module progress(input [31:0] banks,input half,rsp,next_rsp,input [5:0] phase,
 input [{other}:0] other,next_other, output bad);
 wire [{last}:0] a,b;
 wire [5:0] next_state = {enable} ? {value} : phase;
 Consumer first(.banks(banks),.half(half),.rsp(rsp),.phase(phase),.other(other),
                .decoded({n}'b0),.pins(a));
 Consumer next(.banks(banks),.half(half),.rsp(next_rsp),.phase(next_state),
               .other(next_other),.decoded({n}'b0),.pins(b));
 wire executing=(phase==4 || (phase[5] && a[{last-2}]));
 wire idle=(phase==0 || phase==2 || phase==3);
 assign bad=(executing && ((next_state[5] && !b[{last-2}]) ||
             (next_state==3 && !(|b[{last}:{last-1}])))) ||
             (idle && next_state!=0 && next_state!=4);
endmodule
"""
    (out/'progress.v').write_text(top)
    run(out,'progress','read_verilog -defer +/gowin/cells_sim.v; read_verilog consumer.v progress.v; '
        'hierarchy -check -top progress; proc; flatten; opt; check -assert; '
        'sat -verify -prove bad 0 -show banks,phase,next_state')
