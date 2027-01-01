"""Characterize the OpenRAM FreePDK45 sense-amplifier output stage in ngspice."""
import argparse
from pathlib import Path
from urllib.request import urlopen
import hashlib, re, subprocess, csv, tarfile, io

root=Path('build/ram45')
rev='2f7b3866418ac1ce17ad959207a1489033d8c577'
url='https://raw.githubusercontent.com/VLSIDA/OpenRAM/'+rev+'/technology/freepdk45/'
files={
    'sram_2_16_1_freepdk45.sp':'9fb5b7047c0f4ee936bf3b0a3d5e1f74705f6adbba1f859ceb8b076ad4e491e7',
    'sp_lib/sense_amp.sp':'aa8c8a52cd50d1be8021feb86d1b9a3b88b0b0d800f68ea7283b7a26b2c46312',
    'models/tran_models/models_nom/NMOS_VTG.inc':'62b301162a0889e52fd0ce590b9e5b6393a507c96b7a4825e4721143bd9a8197',
    'models/tran_models/models_nom/PMOS_VTG.inc':'c72fa9eff863aa40260e68c3226324e24ee9bbb4825c9ccfd63ee2c76aae44b1',
}
loads=[0.01,1,2,4,8,12,16,24,32,48,64,96,128,192,256,384,512,640,768,1024,1280,1536,1792,2048,3072,4096]
slews=[0.02,0.05,0.10]
keys=['cell_rise','cell_fall','rise_transition','fall_transition']


def get_inputs(fetch):
    root.mkdir(exist_ok=True)
    for name,digest in files.items():
        p=root/Path(name).name
        if fetch and not p.exists():
            src=url+name if '/' in name else url.split('technology/')[0]+'compiler/tests/golden/'+name
            p.write_bytes(urlopen(src,timeout=45).read())
        if hashlib.sha256(p.read_bytes()).hexdigest()!=digest:
            raise ValueError(name)
    exe=root/'ng/Library/bin/ngspice_con.exe'
    if fetch and not exe.exists():
        pkg=urlopen('https://conda.anaconda.org/conda-forge/win-64/ngspice-exe-38-h295a5eb_0.tar.bz2',timeout=90).read()
        if hashlib.sha256(pkg).hexdigest()!='3c67ae7c0f046ea5f4aa8d56572b83664f0ed62969b2bcaff6236e940e365c6e':
            raise ValueError('ngspice package')
        with tarfile.open(fileobj=io.BytesIO(pkg),mode='r:bz2') as tar:
            for f in tar:
                if f.isfile() and f.name.startswith('Library/'):
                    tar.extract(f,root/'ng',filter='data')
    return exe.resolve()


def sweep(exe,slew):
    # Preserve transistor widths, lengths, bulk and terminal order from M9..M12.
    amp=(root/'sense_amp.sp').read_text()
    stage=re.findall(r'^M_(?:9|10|11|12) .*$',amp,re.M)
    assert len(stage)==4
    lines=['OpenRAM dout from dint, nominal process, 1.1 V', '.temp 25',
           '.include NMOS_VTG.inc','.include PMOS_VTG.inc',
           '.subckt outstage dint dout vdd gnd',*stage,'.ends outstage',
           'Vs vdd 0 1.1',f'Vin a 0 PULSE(0 1.1 1n {slew/0.4}n {slew/0.4}n 90n 190n)',
           '.options method=gear reltol=0.0002','.tran 5p 182n 0 30p']
    for i,cap in enumerate(loads):
        lines.extend([f'X{i} a z{i} vdd 0 outstage',f'C{i} z{i} 0 {cap}f'])
        for j,edge in enumerate(('rise','fall')):
            lo,hi=(0.33,0.77) if j==0 else (0.77,0.33)
            lines.extend([f'.meas tran m{i}_{j} trig v(a) val=0.55 {edge}=1 targ v(z{i}) val=0.55 {edge}=1',
                          f'.meas tran m{i}_{j+2} trig v(z{i}) val={lo} {edge}=1 targ v(z{i}) val={hi} {edge}=1'])
    tag=f'dout{round(slew*1000)}'
    (root/(tag+'.sp')).write_text('\n'.join(lines+['.end','']))
    subprocess.run([exe,'-n','-b','-o',tag+'.log',tag+'.sp'],cwd=root,check=True,
                   stdout=subprocess.DEVNULL,timeout=90)
    log=(root/(tag+'.log')).read_text(errors='replace')
    points={(int(i),int(j)):float(n)*1e9 for i,j,n in re.findall(r'm(\d+)_(\d+)\s+=\s+([0-9.eE+-]+)',log)}
    assert len(points)==4*len(loads),log[-800:]
    return [[points[i,j] for j in range(4)] for i in range(len(loads))]


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--fetch',action='store_true')
    exe=get_inputs(p.parse_args().fetch)
    data=[sweep(exe,s) for s in slews]
    with (root/'driver.csv').open('w',newline='') as out:
        w=csv.writer(out)
        w.writerow(['slew_ns','load_ff']+[k+'_ns' for k in keys])
        for s,table in zip(slews,data):
            for c,row in zip(loads,table):
                w.writerow([s,c]+row)
    for i in (1,6,17,23,25):print(loads[i],data[1][i])
    # Liberty uses Nangate thresholds and fF/ns units, with an explicit
    # zero-area driver cell at each modeled data pin, outside logic GE.
    def values(a):return '"'+','.join(f'{v:.8g}' for v in a)+'"'
    arcs=[]
    for j,key in enumerate(keys):
        rows=',\n'.join(values(r[j] for r in tab) for tab in data)
        arcs.append(f'{key}(ram_grid) {{ values({rows}); }}')
    (root/'dout.lib').write_text(f'''library (openram_driver) {{
delay_model : table_lookup;
time_unit : "1ns";
capacitive_load_unit (1,ff);
voltage_unit : "1V";
nom_voltage : 1.1;
nom_temperature : 25;
slew_lower_threshold_pct_fall : 30;
slew_lower_threshold_pct_rise : 30;
slew_upper_threshold_pct_fall : 70;
slew_upper_threshold_pct_rise : 70;
input_threshold_pct_fall : 50;
input_threshold_pct_rise : 50;
output_threshold_pct_rise : 50;
output_threshold_pct_fall : 50;
lu_table_template(ram_grid) {{
 variable_1 : input_net_transition;
 variable_2 : total_output_net_capacitance;
 index_1({values(slews)});
 index_2({values(loads)});
}}
cell(SRAM_DOUT) {{
 area : 0;
 pin(A) {{ direction : input; capacitance : 0; }}
 pin(Z) {{ direction : output; function : "A";
 timing() {{ related_pin : "A"; timing_sense : positive_unate;
 {chr(10).join(arcs)}
 }}
 }}
}}
}}
''')

if __name__=='__main__':main()
