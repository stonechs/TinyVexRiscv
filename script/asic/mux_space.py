"""RF25 selector inventory, original enable extraction and pairwise compatibility."""
from collections import Counter
import csv
import hashlib
import itertools
from pathlib import Path
import re
import shutil
import subprocess
import sys

from care_run import GOLD
from rvc_dc import Z, FIELD, classify
from rvc_dc_proof import yosys
from rvc_care import env

# (enable or mask number, mnemonic, first output bit, width, original data).
# Three one-bit OR contributions are equivalent to selecting 1 or 0.
SLOTS = [
    (33,'rdY',7,5,'z_6'), (35,'rdA',7,5,'z_3'), (36,'rdX',7,5,'z_5'),
    (37,'rdSW',7,5,'z_138'), (38,'rdSWSP',7,5,'{z_143,z_144}'),
    (39,'rdB',7,5,'z_145'), (150,'link',7,1,"1'b1"),
    (41,'stack',15,5,'z_115'), (43,'tiny',15,5,'z_5'), (45,'useA',15,5,'z_3'),
    (49,'signedI',20,12,'z_84'), (50,'spn',20,12,'z_85'),
    (52,'addSP',20,12,'{z_86,z_87}'), (54,'wordHi',20,12,"{{z_89,z_90},5'h0}"),
    (55,'lw',20,12,'z_91'), (56,'lwsp',20,12,'{z_95,z_98}'),
    (57,'swsp',20,12,"{{z_99,z_100},5'h0}"),
    (59,'branch',20,12,"{{{z_58,z_102},z_103},5'h0}"),
    (61,'rs2Y',20,5,'z_6'), (63,'rs2B',20,5,'z_4'),
    (112,'ebreak',20,1,"1'b1"), (64,'bit30',30,1,"1'b1"),
    (66,'upper',12,20,'z_69'), (68,'jump',12,20,'z_70')]
IDS = [i for i,*_ in SLOTS]
LABEL = {i:n for i,n,*_ in SLOTS}
LABEL[0]='split'
# Scalar predicates below only drive this selector, never other decoder data.
SCALAR = {33:32,35:34,41:40,43:42,45:44,49:47,54:53,61:60,63:62,
          150:150,112:112,64:64}


def read_gold(base):
    text=(base/'MuraxJtag.v').read_text()
    if hashlib.sha256(text.replace('\n','\r\n').encode()).hexdigest()!=GOLD:
        raise ValueError('Expected the original a7918386 ahi_ref netlist')
    return text


NATIVE={-1:'_zz_execute_NATIVE',-2:'_zz_execute_NATIVE_1',-3:'_zz_execute_NATIVE_4'}


def signal(i):
    if i in NATIVE:
        return NATIVE[i]
    if i==0:
        return 'execute_FazySrc_split'
    if i==64:
        return '_zz_'+Z+'_64'
    return Z+'_'+str(SCALAR.get(i,i))


def locations(text,i):
    # Return RHS spans only. Never replace a shared class predicate globally.
    key=re.escape(signal(i))
    if i in SCALAR or i<=0:
        pattern=r'^  assign '+key+r' = (.*);$'
        expected=1
    else:
        pattern=r'^    '+key+r'\[\d+\] = (.*);$'
        expected=next(w for j,n,b,w,s in SLOTS if j==i)
    hits=list(re.finditer(pattern,text,re.M))
    assert len(hits)==expected and len(set(m[1] for m in hits))==1,i
    return hits


def edit(text,patch):
    slots=[]
    for i,value in patch.items():
        for m in locations(text,i):
            slots.append((*m.span(1),value))
    for start,end,value in sorted(slots,reverse=True):
        text=text[:start]+value+text[end:]
    return text


def extract(base,out):
    text=read_gold(base)
    out.mkdir(parents=True,exist_ok=False)
    for img in base.glob('MuraxJtag.v*.bin'):
        shutil.copy2(img,out)
    with (out/'inventory.csv').open('w',newline='') as f:
        w=csv.writer(f)
        w.writerow(['id','name','LSB','width','source','enable'])
        extra=[(0,'split',0,5,'rd / rs2'),(-1,'nativeHi0',16,16,'banks[31:16]'),
               (-2,'nativeHi1',16,16,'banks[15:0]'),(-3,'nativeLo',0,16,'z')]
        for i,n,b,width,data in SLOTS+extra:
            w.writerow([i,n,b,width,data,locations(text,i)[0][1].replace(Z,'z')])
    body=text.split('module VexRiscv (',1)[1].split('endmodule',1)[0]
    body=body.replace('FazyFetch_base[1]',"1'b0")
    enables=[signal(i) if i in SCALAR else signal(i)+'[0]' for i in IDS]
    data=[s.replace('z',Z) for _,_,_,_,s in SLOTS]
    total=sum(k[3] for k in SLOTS)
    src=(f'module probe(output [{total-1}:0] src,output [23:0] en,output [31:0] inst,output split,'
         +body+'\nassign src={'+','.join(reversed(data))+'};\nassign en={'+','.join(reversed(enables))+
         '};\nassign inst=execute_INSTRUCTION;\nassign split=execute_FazySrc_split;\nendmodule\n')
    (out/'probe.v').write_text(src)
    yosys(out,'read_verilog probe.v; hierarchy -top probe; proc; flatten; '
          'delete -output probe/o:* probe/o:src probe/o:en %u probe/o:inst %u probe/o:split %u %d; '
          'opt; clean; check -assert; write_verilog -noattr comb.v','extract.log')
    (out/'tb.v').write_text(f"""module tb;
      reg [31:0] h; wire [{total-1}:0] src; wire [23:0] en; wire [31:0] inst; wire split;
      probe g(.iBus_rsp_payload_inst(h),.src(src),.en(en),.inst(inst),.split(split));
      initial begin
        for(h=0;h<65536;h=h+1) begin #1; $display("%h %h %h %h %b",h,src,en,inst,split); end
        $finish;
      end endmodule
    """)
    subprocess.run(['iverilog','-g2012','-s','tb','-o','probe.vvp','comb.v','tb.v'],cwd=out,env=env(),check=True)
    with (out/'probe.txt').open('w') as f:
        subprocess.run(['vvp','probe.vvp'],cwd=out,env=env(),stdout=f,check=True)


def rows(folder):
    with (folder/'probe.txt').open() as f:
        for n,row in enumerate(f):
            if '$finish' in row:
                continue
            h,bus,en,word,split=map(lambda v:int(v,16),row.split())
            assert h==n
            sources=[]
            value=0
            for j,(_,_,b,width,_) in enumerate(SLOTS):
                d=(bus & ((1<<width)-1))<<b
                bus>>=width
                sources.append(d)
                if en>>j&1:
                    value|=d
            if h%4==3:
                assert not en and word==h
            else:
                assert value|(word&0x707f)==word and (value&~0x707f)==(word&~0x707f)
            yield h,sources,en,word,split
        assert h==65535


def pairs(folder):
    activity=Counter()
    bybit=[0]*24
    for h,src,en,word,split in rows(folder):
        ids=[j for j in range(24) if en>>j&1]
        for j in ids:
            bybit[j]|=src[j]
        activity.update(itertools.combinations(ids,2))
    count=Counter()
    with (folder/'pairs.csv').open('w',newline='') as f:
        w=csv.writer(f)
        w.writerow(['left','right','coactive','kind','overlap mask'])
        for j,k in itertools.combinations(range(24),2):
            n=activity[j,k]
            overlap=bybit[j]&bybit[k]
            kind='exclusive' if not n else ('disjoint' if not overlap else 'overlap')
            count[kind]+=1
            w.writerow([LABEL[IDS[j]],LABEL[IDS[k]],n,kind,hex(overlap)])
        print('24 enables, 65536 rows',dict(count))
        # Count compressed pairs over both PC orientations in the extended table.
        # Each orientation sees all first halfwords, the second half is arbitrary.
        names=[LABEL[i] for i in IDS]+['nativeHi0','nativeHi1','nativeLo']
        spans=bybit+[0xffff0000,0xffff0000,0xffff]
        with (folder/'pairs_native.csv').open('w',newline='') as g:
            wr=csv.writer(g)
            wr.writerow(['left','right','coactive_of_131072','kind','overlap mask'])
            totals=Counter()
            for j,k in itertools.combinations(range(27),2):
                n=2*activity[j,k] if k<24 else (16384 if j>=24 and k==26 else 0)
                overlap=spans[j]&spans[k]
                kind='exclusive' if not n else ('disjoint' if not overlap else 'overlap')
                totals[kind]+=1
                wr.writerow([names[j],names[k],n,kind,hex(overlap)])
        print('27 enables, both orientations',dict(totals))


def orientations(base,out):
    # Prove the reduction to one halfword used in enumeration and the
    # additional native-pair counts, over arbitrary bank data and PC[1].
    from rvc_dc_proof import module
    enables=[signal(i) if i in SCALAR else signal(i)+'[0]' for i in IDS]
    data=[s.replace('z',Z) for _,_,_,_,s in SLOTS]
    total=sum(k[3] for k in SLOTS)+24
    decoder=module(base,'gold').replace('input half,',f'input half,output [{total-1}:0] all_inputs,output [2:0] nat,')
    decoder=decoder.replace('    endmodule','    assign all_inputs={'+','.join(data+enables)+
                            '}; assign nat={_zz_execute_NATIVE_4,_zz_execute_NATIVE_1,_zz_execute_NATIVE}; endmodule')
    (out/'orient.v').write_text(decoder+f"""
    module compare(input [31:0] banks,input half,output bad);
      wire [15:0] h=half ? banks[31:16] : banks[15:0];
      wire [{total-1}:0] a,b;
      wire [2:0] nat;
      gold x(.half(half),.iBus_rsp_payload_inst(banks),.all_inputs(a),.nat(nat));
      gold y(.half(1'b0),.iBus_rsp_payload_inst({{16'd0,h}}),.all_inputs(b));
      assign bad=a!=b || nat!=((&h[1:0]) ? (half ? 3'b110 : 3'b101) : 3'b0);
    endmodule
    """)
    yosys(out,'read_verilog orient.v; hierarchy -top compare; proc; flatten; opt; check -assert; '
          'sat -verify -prove bad 0 -show-ports','orient.log')


if __name__=='__main__':
    base,out=map(Path,sys.argv[1:])
    extract(base,out)
    orientations(base,out)
    pairs(out)
