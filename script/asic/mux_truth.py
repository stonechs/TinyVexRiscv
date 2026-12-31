"""Exact OR constraints at the existing shared instruction fields."""
import csv
from itertools import combinations
from pathlib import Path
import sys
from mux_space import IDS, LABEL, SLOTS, classify, rows

ALL=(1<<65536)-1
ORDER=IDS+[0]


def bits(values):
    return int.from_bytes(values,'little')


def make(src,cert,out):
    out.mkdir(exist_ok=False,parents=True)
    with (cert/'free.csv').open() as f:
        masks={r['class']:(int(r['free_inst'],16),int(r['free_split'])) for r in csv.DictReader(f)}
    masks_by_output=[]
    for _,_,b,w,_ in SLOTS:
        masks_by_output.append(((1<<w)-1)<<b)
    # Each condition uses only the first half. Quantify over the other half
    # of every native instruction by using zero for unknown upper bits in
    # the subset test. The original native gate already drives all 32 bits.
    # low/high below are extrema of the entire permissible selector cube.
    on=[bytearray(8192) for _ in ORDER]
    free={k:[bytearray(8192) for _ in ORDER] for k in ['C','D','exact']}
    zero=equal=0
    with (out/'relation.csv').open('w',newline='') as f:
        writer=csv.writer(f)
        writer.writerow(['first','class','original','free_C','free_D','free_strict','required','forbidden'])
        for h,data,en,word,split in rows(src):
            nat=h&3==3
            op=f'n{h&127:02x}' if nat else classify(h)
            fm,fs=masks[op]
            idx,one=divmod(h,8)
            mark=1<<one
            flags=[0,0,0]
            original=en|(split<<24)
            # Constant opcode and funct3 drivers are not part of the enables.
            fixed=word if nat else word&(0x7f if op in ('lui','j','jal') else 0x707f)
            hard=word & ~fm & ~fixed
            invalid=0
            guaranteed=possible=fixed
            min_strict=max_strict=fixed
            for j,source in enumerate(data):
                active=(en>>j)&1
                live=source&~fm
                if active:
                    on[j][idx]|=mark
                # Under the original decoder simultaneously enabled sources
                # are bit-disjoint. Thus removing a live one cannot be masked
                # by another originally selected source.
                if live&~word:
                    invalid|=1<<j
                c=(masks_by_output[j]&~fm)==0
                d=(not live) if active else not (live&~word)
                strict=(not source) if active else not (source&~word)
                if d and not c:
                    if live:
                        equal+=1
                    else:
                        zero+=1
                assert not c or d
                for k,(tag,ok) in enumerate(zip(free,(c,d,strict))):
                    if ok:
                        free[tag][j][idx]|=mark
                        flags[k]|=1<<j
                if active and not d:
                    guaranteed|=source
                if active or d:
                    possible|=source
                if active and not strict:
                    min_strict|=source
                if active or strict:
                    max_strict|=source
            assert ((guaranteed^word)|(possible^word))&~fm==0
            assert min_strict==max_strict==word
            if split:
                on[-1][idx]|=mark
            # The split MUX may also change if the two lanes coincide.
            # Only release it if both are equal throughout the full D cube.
            low_equal=(not nat and (guaranteed>>7&31)==(possible>>7&31)
                       ==(guaranteed>>20&31)==(possible>>20&31))
            old_equal=not nat and (word>>7&31)==(word>>20&31)
            for k,(tag,ok) in enumerate(zip(free,(fs,fs or low_equal,old_equal))):
                if ok:
                    free[tag][-1][idx]|=mark
                    flags[k]|=1<<24
            writer.writerow([f'{h:04x}',op,f'{original:x}',*[f'{i:x}' for i in flags],f'{hard:x}',f'{invalid:x}'])
    with (out/'summary.csv').open('w',newline='') as f:
        w=csv.writer(f)
        w.writerow(['id','name','original_on','C_free','D_free','D_on','D_off','strict_free'])
        for j,i in enumerate(ORDER):
            a=bits(on[j])
            c,d,e=[bits(free[k][j]) for k in free]
            w.writerow([i,LABEL[i],a.bit_count(),c.bit_count(),d.bit_count(),(a&~d).bit_count(),
                        (ALL&~(a|d)).bit_count(),e.bit_count()])
            (out/f'{i}.bin').write_bytes(on[j]+free['C'][j]+free['D'][j]+free['exact'][j])
    print('C, D, strict independent releases:',*[sum(bits(a).bit_count() for a in group) for group in free.values()])
    print('D additional data gates: zero, covered',zero,equal)


def load(folder,stage):
    result={}
    for i in ORDER:
        data=(folder/f'{i}.bin').read_bytes()
        assert len(data)==4*8192
        a,c,d,e=[bits(data[j:j+8192]) for j in range(0,len(data),8192)]
        free={'B':0,'C':c,'D':d,'exact':e}[stage]
        result[i]=(a,free)
    return result


def aliases(folder):
    # Can two selectors share one signal? Allow either polarity, and also
    # check whether one of their ORIGINAL functions works without a new gate.
    with (folder/'aliases.csv').open('w',newline='') as f:
        w=csv.writer(f)
        w.writerow(['stage','left','right','same_conflicts','inverse_conflicts','use_left','use_right'])
        for stage in ('B','C','D','exact'):
            spec=load(folder,stage)
            for a,b in combinations(ORDER,2):
                x,fx=spec[a]
                y,fy=spec[b]
                diff=x^y
                live=ALL&~(fx|fy)
                w.writerow([stage,LABEL[a],LABEL[b],(diff&live).bit_count(),(live&~diff).bit_count(),
                            int(not diff&~fy),int(not diff&~fx)])


if __name__=='__main__':
    make(*map(Path,sys.argv[1:]))
    aliases(Path(sys.argv[3]))
