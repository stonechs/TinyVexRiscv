"""Check only standalone hierarchy reports. No shim area enters the results."""
from qrun import ET, BASE, sha
from proof import model, live, bits, BUILD, ref, adapt, CPU, re, lru_cache
import csv
def depths(tag):
    v,ids,_,_,ram=model(tag)
    @lru_cache(None)
    def depth(w):
        if w in ids:return 0
        n,p,t=v.logic[w]
        assert v.cells[n][0].startswith('LUT')
        return 1+max(map(depth,p))
    pins=[[depth(x) for x in list(bits(p['ADB']))[4:9]] for p in ram.values()]
    assert len(pins)==2 and all(len(t)==5 and max(t)<=8 for t in pins)
    return pins
def check():
    rows=[]
    for stage,count,tag in [('A',528,'A'),('B',476,'B'),('B_control',476,'d2'),('C',438,'RC'),('D',424,'RD')]:
        path=BUILD/stage
        for f in ['cpu.gprj','cpu.tcl','top.v']:
            assert (BASE/f).read_text()==(path/f).read_text()
        reports=path/'impl/gwsynthesis'
        result=ET.parse(reports/'cpu_syn_rsc.xml').getroot()
        cpu,=result.findall("SubModule[@name='cpu']")
        assert int(cpu.get('Lut'))==count and int(result.get('Lut'))==32
        assert result.get('T_Lut')==f'{count+32}(32)'
        assert [cpu.get(k) for k in ('Register','Alu','Bsram')]==['50','32','2']
        assert not any('dsp' in k.lower() and int(v.split('(')[0]) for k,v in cpu.attrib.items())
        html=(reports/'cpu_syn.rpt.html').read_text()
        stats=dict(re.findall(r'(LUT[1-4]|INV|ALU|SDPB)(?: </b>)?</td>\s*<td>(\d+)',html))
        assert stats['LUT1']=='32' and stats['INV']=='1'
        assert int(stats['LUT2'])+int(stats['LUT3'])+int(stats['LUT4'])+1==count
        pins=depths(tag)
        if tag=='RD':assert pins==depths('D')
        if tag=='RC':assert pins==depths('E')
        print(stage,count,pins)
        rows.append([stage,count,count+32,stats['LUT2'],stats['LUT3'],stats['LUT4'],1,50,32,2,0,max(map(max,pins)),sha(path/'MuraxJtag.v')])
    for tag in ('A_B','B_d2','B_E','B_D','E_RC','D_RD'):
        log=(BUILD/('proof_'+tag)/'sat.log').read_text()
        assert 'SAT proof finished - no model found: SUCCESS!' in log
    for name,cycles in [('coremark',700598),('dhrystone_100',73826)]:
        assert re.search(rf'PASS A B C D qcore cycles=\s*{cycles}\b',(BUILD/'bench'/(name+'.log')).read_text())
    v,p,o=adapt('D')
    cells=set(live(v,p,o))
    orig={n for n,(k,p) in ref('D').cells.items() if n.startswith(CPU) and k.startswith('LUT')}
    standalone={n for n in cells if v.cells[n][0].startswith('LUT')}
    assert (len(orig),len(standalone-orig),len(orig-standalone))==(400,32,9)
    with (BUILD/'comparison.csv').open('w',newline='') as f:
        writer=csv.writer(f)
        writer.writerow('stage,cpu_xml_lut,top_xml_lut,lut2,lut3,lut4,inv,ff,alu,bsram,dsp,adapter_rf_depth,source_sha256'.split(','))
        writer.writerows(rows)
    print('PASS standalone qcore')
if __name__=='__main__':check()
