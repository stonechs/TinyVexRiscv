"""Build alternative covers over existing shared selector predicates only."""
import csv
import re
from collections import defaultdict
from pathlib import Path
import sys
from mux_space import Z, IDS, LABEL, SLOTS, classify
from mux_truth import ALL, ORDER, load


def bitvector(fn):
    vec=bytearray(8192)
    for h in range(65536):
        if fn(h):
            vec[h>>3]|=1<<(h&7)
    return int.from_bytes(vec,'little')


def dictionary():
    ops=defaultdict(int)
    for h in range(65536):
        if h%4!=3:
            ops[classify(h)]|=1<<h
    terms={}
    def add(expr,mask):
        terms[expr]=mask
    def group(expr,names):
        add(expr,sum(ops[o] for o in names.split()))
    for j,names in enumerate(['spn','lw','sw','addi','jal j','li','sp','lui','srl sra andi sub xor or and',
                              'sub xor or and','andi','srl sra','beq bne','sll','lwsp','brk jr jalr mv add',
                              'brk','jr jalr','mv add','swsp','sw swsp','lw lwsp'],7):
        group(f'z_{j}',names)
    group('z_29','spn addi li sp srl sra andi sll')
    group('z_30','sub xor or and mv add')
    group('z_31',' '.join(k for k in ops if k!='invalid'))
    group('z_153','jal j jr jalr brk beq bne')
    group('z_156','lui jal j beq bne sw swsp jr jalr brk mv add sub xor or and')
    group('z_159','spn addi li sp lui srl sra andi sub xor or and sll mv add brk')
    group('z_162','lui jal j jr jalr')
    for i in (0,1,2,5,6,10,11,12,13,14,15):
        add(f'z[{i}]',bitvector(lambda h:h>>i&1))
    for i in (0,2,6,8,9,11,12,13,14,15,16,18,20,22):
        add(f"(z_2 == 5'd{i})",bitvector(lambda h:(h&3)*8+(h>>13)==i))
    add('execute_SHORT_INST',bitvector(lambda h:h&3!=3))
    native="(_zz_execute_NATIVE_6[5] && !_zz_execute_NATIVE_6[2])"
    add(native,bitvector(lambda h:h&3==3 and h&32 and not h&4))
    for i in (2,4,5,6):
        add(f'_zz_execute_NATIVE_6[{i}]',bitvector(lambda h:h&3==3 and h>>i&1))
    add('(!(|z[6:2]))',bitvector(lambda h:not h&0x7c))
    add('(!(|z[6:5]))',bitvector(lambda h:not h&0x60))
    # Reuse a group only if every constituent class belongs to it.
    for groupname,names in [('(z_22 & z[12])','brk jalr add'),('(z_24 & z[12])','jalr'),
                            ('(z_22 & ~z_25)','brk jr jalr'),('(z_22 & ~z_25 & z[12])','brk jalr'),
                            ('(z_18 & z[10])','sra'),('(z_16 & ~z[6] & ~z[5])','sub'),
                            ('(z_15 & z[10])','sra sub xor or and'),
                            ('(z_11 & ~z[15])','jal'),('(z_22 & (z[12] | ~z_25))','brk jr jalr add')]:
        group(groupname,names)
    return terms


def patterns():
    # Each letter changes one enable, except the explicitly joint covers.
    return {
        'A':(38,'z_62'),  # SWSP rd fragment already covered on other rs2B rows.
        'l':(35,'((z_159 & (z[14] | z[1])) | z_10 | z_21)'),
        'a':(45,'(z_10 | z_13 | z_20 | z_24 | (z_22 & z[12]))'),
        'b':(45,'(z_10 | z_13 | z_20 | (z_22 & (z[12] | ~z_25)))'),
        'c':(45,'(z_10 | z_13 | z_20 | z_24 | (z_25 & z[12]))'),
        'd':(45,'(z_10 | z_13 | z_20 | (z_22 & (z[12] | (!(|z[6:2])))))'),
        'e':(63,'(z_26 | z_20 | z_18 | z_22)'),
        'f':(50,"(z_2 == 5'd0)"),
        'g':(64,'(z_15 & z[10])'),
        'h':(64,'((z_18 & z[10]) | z_16)'),
        'i':(150,"((z_2 == 5'd9) | (z_22 & ~z_25 & z[12]))"),
        'j':(150,'((z_11 & ~z[15]) | (z_24 & z[12]))'),
        'k':(0,'(z_27 | z_19 | (_zz_execute_NATIVE_6[5] && !_zz_execute_NATIVE_6[2]))'),
        'm':(35,"(z_10 | z_12 | (z_2 == 5'd11) | z_20 | z_21 | z_25)"),
        'n':(43,'(z_8 | z_9 | z_15 | z_19)'),
        'o':(41,'(z_7 | z_21 | z_26)'),
        'p':(61,'(z_9 | z_16)'),
        'q':(63,'(z_26 | z_20 | z_18 | z_25)'),
        'r':(64,'((z_18 & z[10]) | (z_16 & ~z[6] & ~z[5]))'),
        's':(150,"((z_2 == 5'd9) | (z_24 & z[12]))"),
        't':(49,'(z_10 | z_12 | z_17)'),
        'u':(33,'(z_7 | z_8)'),
        'v':(54,'(z_8 | z_9)'),
        'w':(0,'(z_27 | z_19 | (_zz_execute_NATIVE_6[5] && !_zz_execute_NATIVE_6[2]) | z_30)'),
        'x':(0,'(z_27 | z_19 | (_zz_execute_NATIVE_6[5] && !_zz_execute_NATIVE_6[2]) | z_16)'),
    }


def convert(expr):
    return re.sub(r'\bz(?=_|\[)',lambda _:Z,expr)


def presets(name):
    table=patterns()
    patch={}
    for key in name:
        if key=='y':
            patch.update({-1:'((! FazyFetch_base[1]) && _zz_execute_NATIVE_4)',
                          -2:'(FazyFetch_base[1] && _zz_execute_NATIVE_4)'})
            continue
        if key=='z':
            patch[-3]='(_zz_execute_NATIVE | _zz_execute_NATIVE_1)'
            continue
        i,expr=table[key]
        if i in patch:
            raise ValueError('two expressions for one input')
        patch[i]=convert(expr)
    if -3 in patch and -1 in patch:
        raise ValueError('cyclic native enables')
    return patch


def search(folder,stage,terms):
    # Generate several covers, reusing entire signals (not bitwise data SOPs).
    spec=load(folder,stage)
    # Evaluate coarse keys and all pairwise product terms. Absorb equivalent
    # terms, keep shared RTL predicates and allow off-set checks on all rows.
    pool=dict(terms)
    simple={g:v for g,v in terms.items() if g.startswith('z_') or g.startswith('z[')}
    for g,x in simple.items():
        for h,y in simple.items():
            if g>=h:
                continue
            for expr,value in [(f'({g} & {h})',x&y),(f'({g} & ~{h})',x&~y),(f'({h} & ~{g})',y&~x)]:
                if value and value not in (x,y):
                    pool[expr]=value
    def cost(s):
        return 1+sum(s.count(c) for c in ('&','|','=='))
    alternatives={}
    used=set()
    for idx in ORDER:
        old,free=spec[idx]
        target=old&~free
        forbidden=ALL&~(old|free)
        buckets={}
        for expr,v in pool.items():
            if v&forbidden or not v&target:
                continue
            key=v&target
            score=(cost(expr),expr not in used,len(expr),expr)
            if key not in buckets or score<buckets[key][0]:
                buckets[key]=(score,expr)
        usable=[(expr,mask) for mask,(_,expr) in buckets.items()]
        solutions={}
        def cover(start=None):
            pending=target
            group=[]
            if start:
                group=[start[0]]
                pending&=~start[1]
            while pending:
                def rank(item):
                    g,m=item
                    return ((m&pending).bit_count()/(cost(g)+0.5-(0.35 if g in used else 0)),-len(g))
                g,m=max(usable,key=rank,default=('',0))
                if not pending&m:
                    return
                group.append(g)
                pending&=~m
            g='('+' | '.join(sorted(group))+')'
            v=0
            for name in group:
                v|=pool[name]
            assert not (v^old)&~free
            solutions[g]=(sum(cost(t) for t in group),len(group),len(g),g,group,(v^old).bit_count())
        cover()
        for t in usable:
            cover(t)
        if solutions:
            sols=sorted(solutions.values())
            alternatives[idx]=sols
            used.update(sols[0][4])
    return alternatives


def generate(folder):
    terms=dictionary()
    with (folder/'covers.csv').open('w',newline='') as f:
        w=csv.writer(f)
        w.writerow(['stage','id','name','rank','term_cost','changed_rows','expr'])
        for stage in ('B','C','D','exact'):
            solutions=search(folder,stage,terms)
            for i,sols in solutions.items():
                for rank,(cost,_,_,expr,_,diff) in enumerate(sols):
                    w.writerow([stage,i,LABEL[i],rank,cost,diff,expr])
            print(stage,len(solutions),'selectors',sum(len(s) for s in solutions.values()),'covers')


if __name__=='__main__':
    generate(Path(sys.argv[1]))
