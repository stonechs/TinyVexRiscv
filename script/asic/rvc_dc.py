"""Group decoder sources using the RF25 consumer care table, without placement directives."""
import csv
import re
from collections import defaultdict

Z='_zz_FazyFetch_iBusRsp_output_payload_rsp_inst'
FIELD='FazyFetch_iBusRsp_output_payload_rsp_inst'
# Mutually exclusive classes in the RF25 generated decoder, including every
# reserved encoding handled as a zero expansion. Each class has fixed wiring.

def classify(i):
    k=(i&3)*8+(i>>13)
    if k==0:return 'spn' if i else 'invalid'
    if k==11:return 'sp' if (i>>7)&31==2 else 'lui'
    if k==12:
        if i & 0xc00 == 0xc00:return ['sub','xor','or','and'][(i>>5)&3]
        return ['srl','sra','andi'][(i>>10)&3]
    if k==20:
        if i==0x9002:return 'brk'
        return ('add' if i & 0x1000 else 'mv') if i & 0x7c else ('jalr' if i & 0x1000 else 'jr')
    return {2:'lw',6:'sw',8:'addi',9:'jal',10:'li',13:'j',14:'beq',15:'bne',
            16:'sll',18:'lwsp',22:'swsp'}.get(k,'invalid')

def classes(table):
    by=defaultdict(list)
    with table.open() as f:
        rows = csv.reader(f)
        next(rows)
        for i,row in enumerate(rows):
            if int(row[0],16) != i:
                raise ValueError("Unexpected halfword order")
            if i%4!=3:by[classify(i)].append(tuple(int(x,16) for x in row[:3]))
    assert sum(map(len,by.values()))==49152
    return by
# Predicate numbers are cross-checked against all short encodings by SAT.
pred={'spn':'z_7','lw':'z_8','sw':'z_9','addi':'z_10','li':'z_12','sp':'z_13','lui':'z_14',
      'sll':'z_20','lwsp':'z_21','swsp':'z_26','brk':'z_23','jal':'(z_2==9)','j':'(z_2==13)',
      'beq':'(z_2==14)','bne':'(z_2==15)','srl':'(z_18&&!z[10])','sra':'(z_18&&z[10])',
      'mv':'(z_25&&!z[12])','add':'(z_25&&z[12])','jalr':'(z_24&&z[12])','jr':'(z_24&&!z[12])'}
for idx,op in enumerate(('sub','xor','or','and')):pred[op]=f'(z_16&&(z[6:5]=={idx}))'
common=[('srl sra andi sub xor or and','z_15'),('sub xor or and','z_16'),('srl sra','z_18'),
        ('jr jalr mv add brk','z_22'),('mv add','z_25'),('jr jalr','z_24'),('jal j','z_11'),
        ('beq bne','z_19'),('sp lui',"(z_2==11)"),('sw swsp','z_27'),('lw lwsp','z_28')]
pred['andi']='z_17'

def gate(keys):
    keys=set(keys)
    terms=[]
    for group,signal in common:
        need=set(group.split())
        if need<=keys:
            terms.append(signal)
            keys-=need
    terms+= [pred[o] for o in sorted(keys)]
    return '('+' | '.join(terms)+')'

def wires(table):
    # Source choices per class, grouped across outputs. Keep opcode, rd and
    # funct3 identical unless a bit is explicitly covered by the care mask.
    by=classes(table)
    for j in range(32):
        sets=defaultdict(set)
        for op,rows in by.items():
            sample=[(i,(v>>j)&1) for i,v,m in rows if (m>>j)&1]
            if not sample:continue
            if not any(r for _,r in sample):continue
            if all(r for _,r in sample):sets['one'].add(op);continue
            for k in range(2,16):
                if all((i>>k)&1==r for i,r in sample):
                    sets[f'z[{k}]'].add(op);break
            else:raise ValueError((j,op))
        yield sets

def equations(table):
    for group in wires(table):
        terms=[gate(ops) if s=='one' else '('+gate(ops)+' & '+s+')' for s,ops in sorted(group.items())]
        yield ' | '.join(terms) or "1'b0"

def update(text,expr,fields):
    raw=next(l for l in text.splitlines() if l.startswith('  assign '+FIELD+' = '))
    assert text.count(raw)==1
    lines=['  wire [31:0] dcExact = '+raw.split(' = ')[1], '  wire [31:0] dcFields;']
    for j,e in enumerate(expr):
        data=f'_zz_execute_NATIVE_6[{j}] | '+e.replace('z',Z) if j in fields else f'dcExact[{j}]'
        lines.append(f'  assign dcFields[{j}] = {data};')
    lines.append('  assign '+FIELD+' = dcFields;')
    return text.replace(raw,'\n'.join(lines))

def variant(text,expr,name):
    if name=='ref': return text
    fields={'u':range(32),'high':range(25,32),'data':range(15,32),'r':range(7,32),
           'j':range(13,20),'rs':range(15,20),'imm':range(20,32),'upper':range(16,32),
           'ctrl':range(7),'tail':range(12,32),'mix':range(13,32),'part':range(15,25)}
    if name in fields:return update(text,expr,fields[name])
    if name.startswith('loose'):
        expr=expr.copy()
        for j in [26,27,28,29,31]:expr[j]=expr[j].replace('z_17','z_15')
        return update(text,expr,fields[name[5:]])
    if name == 'zero':
        return text.replace('{{z_71,z_78},z_67}'.replace('z',Z),"{{z_71,z_78},z[12],7'b0,z[12]}".replace('z',Z))
    raise ValueError(name)

def compact(text,expr,name):
    mode,group=name.split('_')
    # The reference suffix leaves all unselected expansion bits untouched.
    if not re.fullmatch('[a-i]*(x[0-9]+)?', mode) or not mode:
        raise ValueError(mode)
    result=variant(text,expr,group)
    def replace(signal,formula):
        nonlocal result
        prefix='  assign '+Z+'_'+signal+' = '
        lhs=next(l for l in result.splitlines() if l.startswith(prefix))
        result=result.replace(lhs,prefix+formula.replace('z',Z)+';')
    # a/h/i directly cover opcode bits 5/4/6, respectively. For bit 6,
    # reg && !mv includes JR/JALR and EBREAK. All other keys are unchanged.
    if 'a' in mode:
        replace('156','(z_14 | z_11 | z_19 | z_27 | z_22 | z_16)')
    if 'b' in mode:
        replace('24','(z_22 && !(|z[6:2]) && !z_23)')
        replace('25','(z_22 && (|z[6:2]))')
        replace('44','(z_10 | z_13 | z_20 | (z_22 && (z[12] || !(|z[6:2]))))')
    if 'c' in mode:
        replace('44','(z_10 | z_13 | z_20 | z_24 | (z_25 && z[12]))')
    if 'd' in mode:
        replace('70',"""{{z_71,z_78},z[12],7'b0,z[12]}""")
    if 'e' in mode:
        replace('70',"""{{z_71,z_78},z[12],3'b0,{5{z[12]}}}""")
    if 'f' in mode:
        replace('70',"""{{z_71,z_78},{4{z[12]}},4'b0,z[12]}""")
    if 'g' in mode:
        replace('70',"""{{z_71,z_78},{9{z[12]}}}""")
        replace('31',"(z_7 | z_28 | z_27 | (z[1:0]==1) | z_20 | z_22)")
    if 'h' in mode:
        replace('159',"(z_7 | z_10 | z_12 | (z_2 == 5'h0b) | z_15 | z_20 | z_25 | z_23)")
    if 'i' in mode:
        replace('153','(z_11 | z_19 | (z_22 & ~z_25))')
    if 'x' in mode:
        mask=int(mode.split('x')[1])
        if not 0 <= mask <= 127:
            raise ValueError(mask)
        replace('70',"""{{z_71,z_78},z[12],({7{z[12]}} & 7'd%d),z[12]}"""%mask)
    return result
