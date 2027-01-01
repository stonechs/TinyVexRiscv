"""Generate physical input cubes, exact pin values, and a separate ISA view."""
from cut import *
import csv,itertools,re
from collections import defaultdict
def read(name):
    with (doc/name).open(encoding='utf-8-sig') as f: return list(csv.reader(f))[1:]
def write(name,headers,rows):
    if __name__!='__main__': return
    with (doc/(name+'.csv')).open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.writer(f,lineterminator='\n')
        writer.writerow(headers.split())
        writer.writerows(rows)
def unpack(s):
    assert len(s)==width
    d={}
    for k,n in fields.items(): d[k],s=s[:n],s[n:]
    return d
vec=[line.split() for line in (work/'values.txt').read_text().splitlines()]
assert len(vec)==65536
def matches(pat,cond):
    free=[i for i,c in enumerate(pat[::-1]) if c not in '01']
    base=int(re.sub('[^01]','0',pat),2)
    for val in range(1<<len(free)):
        w=base+sum((val>>k&1)<<i for k,i in enumerate(free))
        a,b=(w>>7)&31,(w>>2)&31
        test={'—':True,'A≠0':a,'B≠0':b,'A≠0,2':a not in (0,2),'A≠2':a!=2,
              'N≠0':b or (w&4096),'W[4:2]≠0':w&28,'W[12:5]≠0':w&0x1fe0}
        if all(test[c] for c in cond.split(' 且 ')): yield w
def refine(rule,w):
    if rule.startswith('not ('): return not refine(rule[5:-1],w)
    if rule in ('all','integrated word transfer','rd=x0','rs1=x0'):return True
    imm=((w>>7)&32)|((w>>2)&31)
    eq=(w>>7)&7==(w>>2)&7
    return {'rs1=rs2':eq,'rs1!=rs2':not eq,'imm=0':imm==0,'imm=1':imm==1,'imm!=0':imm!=0,
            'other':imm>1,'W12=0 and W2=1':w&0x1004==4,'W12=1':bool(w&4096),
            'offset=0':w&0x1c7c==0,'0<=offset<2048 and offset%32=0':w&0x1838==0}[rule]
def val(pat,w):
    return ''.join(c if c in '01X' else str(w>>(12-ord(c)+97)&1) for c in pat)
def fit(values,wlist,pat):
    # Prefer constants, then an input wire or its complement. Split the row if needed.
    choices={'0':'0'*len(values),'1':'1'*len(values)}
    for i,c in enumerate(pat):
        if c not in '01X':
            choices[c]=''.join(str(w>>(15-i)&1) for w in wlist)
    enc={v:k for k,v in reversed(list(choices.items()))}
    enc.update({v.translate(str.maketrans('01','10')):k.upper() for k,v in choices.items()
                if k not in '01' and v.translate(str.maketrans('01','10')) not in enc})
    return ''.join(enc.get(''.join(bits),'?') for bits in zip(*values))
def native():
    for op,group in [(3,'LB LH LW - LBU LHU - -'),(35,'SB SH SW'),(99,'BEQ BNE - - BLT BGE BLTU BGEU'),
                     (103,'JALR'),(19,'ADDI - SLTI SLTIU XORI - ORI ANDI')]:
        for f,name in enumerate(group.split()):
            if name!='-':yield name,op,f,None
    for j,name in enumerate('ADD SLL SLT SLTU XOR SRL OR AND'.split()):yield name,51,j,0
    for j,name in enumerate('MUL MULH MULHSU MULHU'.split()):yield name,51,j,1
    yield from [('SLLI',19,1,0),('SRLI',19,5,0),('SRAI',19,5,32),('SUB',51,0,32),('SRA',51,5,32),
                ('LUI',55,None,None),('AUIPC',23,None,None),('JAL',111,None,None)]
def decode(y):
    # Reference equations for native instructions, checked by SAT against both RTL cuts.
    b=lambda i:y>>i&1
    m=lambda mask,maskval:int(y&mask==maskval)
    br=2*((b(6)&b(3))|m(28,4))+m(88,64)
    sh=2*m(0x7054,0x5010)+(m(0x40003054,0x40001010)|m(0x02007054,0x1010))
    mul=m(0x02000074,0x02000030)
    dsp=int(bool(sh or mul))
    bit=(1-dsp)&b(4)&(1-b(2))&b(14)&(b(13)|(1-b(12)))
    slt=(1-dsp)&b(4)&(1-b(2))&m(0x6000,0x2000)
    lo=int((br==1 and not b(14)) or (bit and (not b(13) or b(12))) or
           (mul and not y&0x3000) or (sh and not b(14)))
    acc=m(88,0)
    load=acc&(1-b(5))
    wr=int(bool(y&0xf80) and bool((b(2)|b(3)) if b(6) else (b(4)|load)))
    rs=b(5)&(1-b(2))&(1-acc)
    zero=b(2)&b(5)&(1-b(6))
    vs=[y,0,(y>>15&31) if not (b(2) or b(6)&b(4)) else 0,y>>(15 if b(2) else 20)&31,
        y>>7&31,wr,wr,2*((1-b(4))&b(2))+((1-b(6))&b(2)),2*(b(2)|m(112,32))+(b(2)|(1-b(5))),
        zero,m(0x2010,0x2000)|m(0x5000,0x1000),m(68,64)|m(0x2014,0x2010)|m(0x40004034,0x40000030),
        br,y>>12&7,sh,mul,slt,2*((bit&b(13))|dsp)+lo,dsp,acc,b(5),y>>12&3,load,
        y>>(7 if b(5) and not b(2) else 20)&31,rs&(1-dsp),b(2)&(1-zero),
        (1-b(2))&(1-rs)&(1-dsp),y>>12&3,1-b(14),b(30)]
    return {k:format(v,f'0{n}b') for (k,n),v in zip(fields.items(),vs,strict=True)}
letters='ABCDEFGHIJKLMNOPQRSTuvwxy'
def raw32(op,f,g):
    pat=(letters[:7] if g is None else f'{g:07b}')+letters[7:17]+(letters[17:20] if f is None else f'{f:03b}')+letters[20:]+f'{op:07b}'
    d=decode(int(re.sub('[^01]','0',pat),2))
    d.update(Y=pat,P1='00000' if op&4 else pat[12:17],P2=pat[12:17] if op&4 else pat[7:12],
             WA=pat[20:25],F3=pat[17:20],SIZE=pat[18:20],LO=pat[20:25] if op&32 and not op&4 else pat[7:12],
             MOP=pat[18:20],ARITH=pat[1])
    if op not in (35,99):d['WE']=d['MW']='Dnz'
    if f is None:
        d['LEFT']='notR'
        d['UNS']='Uj' if op==111 else 'Uu'
    return d

def role(name,y):
    op=int(y[-7:],2)
    rd,ra,rb=y[20:25],y[12:17],y[7:12]
    usea=op in (3,19,35,51,99,103)
    useb=op in (35,51,99)
    writer=op not in (35,99) and rd!='00000'
    imm='X'*32
    kind='-'
    if op in (3,19,103):
        kind='I';imm=y[0]*20+y[:12]
        if op==19 and y[17:20] in ('001','101'):
            kind='SH';imm='0'*27+y[7:12]
    if op==35:kind='S';imm=y[0]*20+y[:7]+rd
    if op==99:kind='B';imm=y[0]*20+y[24]+y[1:7]+y[20:24]+'0'
    if op in (23,55):kind='U';imm=y[:20]+'0'*12
    if op==111:kind='J';imm=y[0]*12+y[12:20]+y[11]+y[1:11]+'0'
    if name=='C.NOP': usea=False;imm='X'*32;kind='-'
    return [ra if usea else 'XXXXX',rb if useb else 'XXXXX',rd if writer else 'XXXXX',kind,imm,
            y[17:20] if op==99 else 'XXX',y[18:20] if op in (3,35) else 'XX',
            y[17] if op==3 and y[18]=='0' else 'X',str(int(op==35)) if op in (3,35) else 'X',
            y[18:20] if name.startswith('MUL') else 'XX']
inputs=[];outputs=[];exact=[];normal={};groups=defaultdict(list)
for i,t in enumerate(read('sweep.csv'),1):groups[t[0]].append((i,t))
seen=set()
def add(tag,cls,name,pat,cond,rule,num):
    for side in (0,1):
        w=pat.rjust(32,'X')
        physical=w[16:]+w[:16] if side else w
        inputs.append([tag+str(side),tag,cls,name,str(side),physical[:16],physical[16:],str(side)+physical,
                       cond,rule,num])
def detail(tag,name,pat,ws,extra=''):
    v=fit([vec[w][1] for w in ws],ws,pat)
    if '?' in v:
        col=v.index('?')
        def score(i):
            parts=[[w for w in ws if (w>>i&1)==b] for b in (0,1)]
            return sum(fit([vec[w][1][col] for w in sub],sub,pat)=='?' for sub in parts),max(map(len,parts))
        i=min((j for j in range(16) if len({w>>j&1 for w in ws})==2),key=score)
        for b in (0,1):detail(tag,name,pat,[w for w in ws if w>>i&1==b],extra+f' W{i}={b}')
    else:
        exact.append([tag,name,extra.strip() or 'all',len(ws),*unpack(v).values()])
for ix,(cls,name,n,p,c,ref,_) in enumerate(read('patterns.csv'),1):
    words=set(matches(p,c))
    assert len(words)==int(n) and not words&seen,name
    seen|=words
    if cls!='正常':
        tag=f'X{ix:02}'
        add(tag,cls,name,p,c,'all',len(words)*65536)
        outputs.append([tag,name,'1','X'*32,'X'*32,'X'*5,'X'*5,'X'*5,'-','X'*32,'XXX','XX','X','X','XX'])
        continue
    split=set()
    for i,t in groups[name]:
        tag=f'C{i:02}'
        ws=sorted(w for w in words if refine(t[3],w))
        assert len(ws)==int(t[4]) and not split.intersection(ws),(name,t[3],len(ws))
        split.update(ws)
        for w in ws:
            assert val(ref,w)==vec[w][0][:32],(name,w)
            assert all(a in ('X',b) for a,b in zip(val(t[6],w),vec[w][1][:32]))
            assert vec[w][1][32]=='1'
        add(tag,cls,name,p,c,t[3],len(ws)*65536)
        outputs.append([tag,name,'1',ref,t[6],*role(name,ref)])
        detail(tag,name,p,ws)
        normal[tag]=ws
    assert words==split
assert len(seen)==49152 and sum(map(len,normal.values()))==28460
native_rows=[]
for i,(name,op,f,g) in enumerate(native(),1):
    tag=f'R{i:02}'
    d=raw32(op,f,g)
    y=d['Y']
    add(tag,'原生',name,y,'—','all',1<<sum(c not in '01' for c in y))
    outputs.append([tag,name,'0',y,y,*role(name,y)])
    exact.append([tag,name,'all',inputs[-1][-1],*d.values()])
    native_rows.append(d)
other=(1<<30)-sum(row[-1] for row in inputs if row[4]=='0' and row[2]=='原生')
add('R00','原生其余','OTHER','ABCDEFGHIJKLMNOPQRSTUVWYZuvwxy11','不匹配 R01..R%02d'%len(native_rows),'all',other)
outputs.append(['R00','OTHER','0','W[31:0]','W[31:0]',*['RTL']*10])
assert sum(row[-1] for row in inputs)==1<<33
assert all(len(row[7])==33 for row in inputs)
write('window_inputs','行ID 组 类别 指令 S H15至0 L15至0 输入33位 原条件 细分条件 物理输入数',inputs)
write('window_outputs','组 指令 SHORT 标准Y Y允许模式 RS1 RS2 RD IMM类型 IMM32 BR_F3 SIZE标准 LOAD_UNSIGNED STORE MUL_OP',outputs)
write('window_pins','组 指令 追加条件 W取值数 '+' '.join(fields),exact)
print(len(inputs),len(outputs),len(exact),len(native_rows),other)

# End-use masks never propagate back to the shared Y fields.
intent={r[0]:r for r in outputs}
ctrl=[]
for tag,name,extra,n,*values in exact:
    d=dict(zip(fields,values))
    op=int(intent[tag][3][-7:],2)
    d.pop('Y')
    if op not in (35,3): d.update(STORE='X',SIZE='XX')
    if name in ('C.LW','C.LWSP','C.SW','C.SWSP'):d['SIZE']='1X'
    if op!=99: d['F3']='XXX'  # branch comparator port only
    if op not in (99,51,35,103): d['P2']='XXXXX'
    if op in (35,99) or d['WE']=='0': d['WA']='XXXXX'
    if d['MUL']=='0': d['MOP']='XX'
    if d['SHIFT']=='00': d['LEFT']='X'
    if d['SHIFT']=='00': d['ARITH']='X'
    if d['SLT']=='0' and name not in ('BLT','BGE','BLTU','BGEU'): d['UNS']='X'
    if op not in (3,19,35,99,103,111) or name=='C.NOP':d['LO']='XXXXX'
    ctrl.append([tag,name,extra,*d.values()])
for tag,name,*_ in outputs:
    if tag.startswith('X'):ctrl.append([tag,name,'all','1',*['X'*n for n in list(fields.values())[2:]]])
ctrl.append(['R00','OTHER','all','0',*['RTL']*(len(fields)-2)])
# Keep the original control candidates available to joint.py for auditing.
def certified(base):
    path=doc/'window_joint.csv'
    if not path.exists():return base
    masks=read(path.name)
    assert len(masks)==len(exact)
    result=[row[:] for row in base]
    for row,proof in zip(result,masks):
        assert row[:3]==proof[:3] and len(proof[8])==86
        mask=proof[8][32:]
        for col,n in enumerate(list(fields.values())[1:],3):
            part,mask=mask[:n],mask[n:]
            if n==1:
                if part=='X':row[col]='X'
            else:
                assert len(row[col])==n
                row[col]=''.join('X' if x=='X' else c for x,c in zip(part,row[col]))
        assert not mask and sum(v.count('X') for v in row[3:])==int(proof[5])
    return result
write('window_controls','组 指令 追加条件 '+' '.join(list(fields)[1:]).replace(' F3 ',' BR_F3 '),certified(ctrl))
