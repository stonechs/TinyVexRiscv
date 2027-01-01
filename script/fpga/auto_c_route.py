"""Fixed RF25 comparison. Only post-build statistics read the routed design."""
from pathlib import Path
import shutil
from phase_stats import SDC, RF25, report
from rvc_dc_route import build, GOWIN

ROOT = Path(__file__).resolve().parents[2]


def prepare_board(raw, dest):
    board = ROOT/'src/board/tangnano4k'
    scripts = ROOT/'script/release_v4844'
    for f in (*raw.glob('MuraxJtag.v*.bin'), board/'gw_jtag.v', scripts/'MuraxV4.8.44.gprj'):
        shutil.copy2(f, dest/f.name)
    shutil.copytree(board/'rtl', dest/'rtl')
    p = dest/'rtl/top.v'
    p.write_text(p.read_text().replace('    input wire irq_pin,\n','')
                 .replace('.io_gpioA_read(irq_pin)',".io_gpioA_read(1'b0)"))
    p = (dest/SDC).with_suffix('.cst')
    cst = '\n'.join(x for x in p.read_text().splitlines()
                    if 'irq_pin' not in x and not x.startswith('# External interrupt input.'))
    if 'INS_LOC "murax/system_cpu/' in cst:
        raise ValueError('Unexpected CPU placement directives')
    p.write_text(cst+'\n')
    sdc = Path(__file__).with_name('auto_c.sdc').read_text()
    if sdc.count(RF25)!=1:
        raise ValueError('Missing RF25 constraint')
    (dest/SDC).write_text(sdc)
    cmd = (scripts/'build_gowin.tcl').read_text().replace(
        'run all','set_option -gen_text_timing_rpt 1\nset_option -gen_sdf 1\nrun all')
    (dest/'build_gowin.tcl').write_text(cmd)


def route(raw, dest, gw=GOWIN):
    prepare_board(raw, dest)
    build(dest,gw)
