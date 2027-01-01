"""Retain 5-bit buses and coalesce their existing sources across sample events."""
import argparse
import re
from pathlib import Path
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor

from mux_space import Z,FIELD,read_gold
from care_ports import line
from phase_proof import prove
from rvc_dc_route import GOWIN,RF25,SDC,build


def render(text,name):
    if name=='base':
        return text
    def full(s):
        return re.sub(r'\bz(?=_|\[)',lambda _:Z,s)
    def change(key,value):
        nonlocal text
        key=full(key)
        old='  assign '+key+' = '+line(text,key)+';'
        assert text.count(old)==1
        text=text.replace(old,'  assign '+key+' = '+full(value)+';')
    def wire(width,key,value):
        nonlocal text
        anchor='  assign '+FIELD+' = '
        assert text.count(anchor)==1
        start=text.index(');',text.index('module VexRiscv ('))+2
        text=text[:start]+f'\n  wire [{width-1}:0] {key};'+text[start:]
        text=text.replace(anchor,f'  assign {key} = '+full(value)+';\n'+anchor)
    def replace(old,new):
        nonlocal text
        assert text.count(full(old))==1,old
        text=text.replace(full(old),full(new))
    ident='(iBus_rsp_valid && !execute_arbitration_isValid)'
    if 'x' in name:
        change('z_23',"1'b0")
    if 'g' in name:
        change('_zz_'+Z+'_64','(z_15 && z[10])')
    if 't' in name:
        ident='iBus_rsp_valid'
    inst='execute_INSTRUCTION'
    rd=inst+'[11 : 7]'
    rb=inst+'[24 : 20]'
    low='execute_FazySrc_lowImm'
    # EX S-type offsets are carried on the ID rs2 lane after its RF read.
    if 'b' in name or 'p' in name:
        ex='(!'+ident+')' if 'm' in name else 'execute_arbitration_isValid'
        change('z_60','(z_16 || (z_9 && !'+ex+'))')
        change('z_62','(z_18 || z_20 || z_25 || (z_26 && !'+ex+'))')
        wire(5,'phaseOffset','((z_138 & z_37) | z_142)')
        if 'b' in name:
            change('z_133','(z_134 | z_137)')
            replace('((z_133 | z_142) | (z_145 & z_39))','(z_133 | (z_145 & z_39))')
        change('z_79','(z_80 | z_108 | z_111 | {7\'d0, (phaseOffset & {5{'+ex+'}})})')
        change('execute_FazySrc_split','(execute_INSTRUCTION[5] && !execute_INSTRUCTION[2] && !z_27)')
    # ID ra and MEM rd have common A and X inputs. S/B fragments are
    # needed outside ID as well. U and J bits keep their original wiring.
    if 'c' in name or 'd' in name:
        assert not ('c' in name and 'd' in name)
        wire(1,'phaseID',ident)
        if 'c' in name:
            change('z_32','((z_7 || z_8) && !phaseID)')
            change('z_34','(phaseID ? z_44 : (z_10 || z_12 || (z_2 == 5\'h0b) || z_20 || z_21 || z_25))')
            change('z_137','(z_5 & {5{(phaseID ? z_42 : z_15)}})')
            change('z_113',"5'd0")
            change('FazyRegFile_first','(_zz_execute_NATIVE_6[19:15] | phaseLane)')
            extra='(z_114 & {5{phaseID}})'
        else:
            change('z_32','(phaseID ? z_60 : (z_7 || z_8))')
            change('z_34','(!phaseID && (z_10 || z_12 || (z_2 == 5\'h0b) || z_20 || z_21 || z_25))')
            change('z_137','(z_5 & {5{z_15 && !phaseID}})')
            change('FazyRegFile_second','(_zz_execute_NATIVE_6[24:20] | phaseLane | {4\'d0,z_23})')
            extra='(z_107 & {5{phaseID}})'
        residual='(z_145 & z_39) | z_149'
        if 'b' not in name:
            change('z_133','(z_134 | z_137)')
            residual+=' | (z_138 & z_37) | z_142'
            replace('(((z_133 | z_142) | (z_145 & z_39)) | z_149)','phaseLane')
        else:
            replace('((z_133 | (z_145 & z_39)) | z_149)','phaseLane')
        wire(5,'phaseLane','(z_133 | '+extra+' | ({5{!phaseID}} & ('+residual+')))')
    if 'q' in name:
        change('execute_FazySrc_split','(z_19 || (_zz_execute_NATIVE_6[5] && !_zz_execute_NATIVE_6[2]))')
    if 'e' in name:
        change('z_62',line(text,Z+'_62').replace(Z+'_25',Z+'_22'))
    if 'f' in name:
        assert 'c' in name
        change('z_137','(z_5 & {5{(z_15 || (phaseID && z_42))}})')
        change('z_34','(z_10 || z_20 || z_13 || (phaseID ? (z_22 && (z[12] || !z_25)) : (z_12 || z_14 || z_21 || z_25)))')
    if 'n' in name:
        # Shift rs2 and immediate addends never use the EX low mux together.
        change('z_62','(z_18 || z_20 || (z[1] && z_156 && (!z_26 || !execute_arbitration_isValid)))')
    if 'r' in name:
        change('FazyRegFile_second',low)
        change('execute_FazySrc_split','(!'+ident+' && '+line(text,'execute_FazySrc_split')+')')
    if 'a' in name or 's' in name:
        sel='(execute_FazySrc_shifting && execute_INSTRUCTION[5])'
        if 'r' in name:
            sel='('+sel+' && !'+ident+')'
        if 'a' in name:
            change(low,'('+sel+' ? execute_RS2[4:0] : '+line(text,low)+')')
        else:
            change(low,'(execute_FazySrc_split ? (execute_FazySrc_shifting ? execute_RS2[4:0] : '+rd+') : '+rb+')')
        change('execute_FazyShift_firstAmount',low)
    if 'u' in name or 'v' in name:
        # Full two-lane trial. MEM JALR consumes rd and I[4:0] together.
        # The existing I field bypasses A on that one path. [29:25] is
        # also J/B offset [9:5] in the six paired PC input LUTs.
        wire(1,'phaseRead',ident)
        right='execute_FazySrc_split ? '+rd+' : '+rb
        if 'u' in name:
            a='(phaseRead ? execute_INSTRUCTION[19:15] : (execute_arbitration_isValid ? ('+right+') : '+rd+'))'
        else:
            a='(({5{phaseRead}} & execute_INSTRUCTION[19:15]) | ({5{!phaseRead && (!execute_arbitration_isValid || execute_FazySrc_split)}} & '+rd+') | ({5{execute_arbitration_isValid && !execute_FazySrc_split}} & '+rb+'))'
        wire(5,'phaseA',a)
        wire(5,'phaseB','(phaseRead ? '+rb+' : execute_INSTRUCTION[29:25])')
        change('FazyRegFile_first','phaseA')
        change('FazyRegFile_second','phaseB')
        change('lastStageRegFileWrite_payload_address','phaseA')
        change('FazyPipeline_nonzeroRd','(|phaseA)')
        change(low,'((execute_TARGET_PENDING && !execute_FazySrc_split) ? '+rb+' : phaseA)')
        change('execute_FazySrc_inst','{execute_INSTRUCTION[31:30],phaseB,execute_FazySrc_lowImm,execute_INSTRUCTION[19:0]}')
    # ALU logic mux controls are dead at MEM. The WB data path can remain
    # live in iterative EX through the right-shift feedback.
    for ch,alu,wb in [('l','lo','fill'),('h','hi','ext'),('j','hi','pick'),('k','lo','selectUpper')]:
        if ch in name:
            akey='execute_FazyAlu_'+alu
            bkey='memory_FazyDBus_'+wb
            active='execute_arbitration_isValid'
            aa=line(text,akey)
            bb=line(text,bkey)
            change(akey,'('+active+' ? '+aa+' : '+bb+')')
            change(bkey,akey)
    return text


def job(base,root,name,route):
    out=root/name
    out.mkdir(exist_ok=False,parents=True)
    gold=read_gold(base)
    assert (base/SDC).read_text().count(RF25)==1
    assert 'INS_LOC "murax/system_cpu/' not in (base/SDC.with_suffix('.cst')).read_text()
    test=render(gold,name)
    shutil.copytree(base/'rtl',out/'rtl')
    for f in ['build_gowin.tcl','MuraxV4.8.44.gprj','gw_jtag.v',*[x.name for x in base.glob('MuraxJtag.v*.bin')]]:
        shutil.copy2(base/f,out/f)
    (out/'MuraxJtag.v').write_text(test)
    status='proof failed'
    try:
        prove(gold,test,out,normal="x" in name)
        status='SAT pass'
        if route:
            status='Gowin failed'
            # ADB can now have state inputs. The old pure-cone reporter
            # rejects these. Check all ten address endpoints in phase_stats.
            try:
                build(out,GOWIN)
            except ValueError as exc:
                if str(exc)!='Missing RF address endpoints':
                    raise
            from phase_stats import stats
            status=stats(out)[-1]
    except ValueError as exc:
        status=str(exc)
    except subprocess.CalledProcessError:
        pass
    print(name,status,flush=True)
    (out/'status.txt').write_text(status)
    return status in ('pass','SAT pass')


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('base',type=Path)
    p.add_argument('root',type=Path)
    p.add_argument('names',nargs='+')
    p.add_argument('--route',action='store_true')
    p.add_argument('--jobs',type=int,default=2)
    a=p.parse_args()
    with ThreadPoolExecutor(a.jobs) as pool:
        if not all(list(pool.map(lambda n:job(a.base,a.root,n,a.route),a.names))):
            raise SystemExit(1)
