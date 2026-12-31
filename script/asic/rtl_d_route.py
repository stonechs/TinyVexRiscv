"""Route and verify D1/D2 at RTL without modifying the upstream build."""
from rtl_d_care import BASE,ROOT,Path,sys,shutil
from rtl_c import solve
from rvc_dc_route import build
from phase_stats import report

def run(key):
    out=Path('build/rtl_runs')
    d=out/key
    d.mkdir(parents=True)
    shutil.copytree(BASE/'rtl',d/'rtl')
    for f in ['build_gowin.tcl','MuraxV4.8.44.gprj','gw_jtag.v',*[p.name for p in BASE.glob('MuraxJtag.v*.bin')]]:
        shutil.copy2(BASE/f,d/f)
    text=Path('build/'+key+'.v').read_text()
    (d/'MuraxJtag.v').write_text(text)
    solve((ROOT/'v612'/'MuraxJtag.v').read_text(),text,d)
    build(d)
    report(BASE,[out])

if __name__=='__main__':run(sys.argv[1])
