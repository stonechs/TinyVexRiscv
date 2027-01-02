"""Fixed-placement, analysis-only PC13 builds. Never write the source design."""
import argparse
import json
from pathlib import Path
import re
import shutil
import struct
import subprocess
import xml.etree.ElementTree as ET

from state6_timing import PNR, SDC, commands, require


def design(d, ext):
    return d / PNR / ('MuraxV4.' + ext)


def clean(d, ext):
    return re.sub(rb'//[^\n]*', b'', design(d, ext).read_bytes())


def places(d):
    # Same GW1NSR-4C record layout as cls_audit.py, including the BSRAMs.
    rpt = design(d, 'rpt.txt').read_text()
    require('V1.9.11.03' in rpt and 'GW1NSR-4C' in rpt, 'Unsupported DB')
    cells = re.findall(r'(?m)^(\w+) (\\?\S+)\s+\(\s*$', design(d, 'vo').read_text())
    cells = [(k, n.lstrip('\\')) for k, n in cells if k not in ('VCC','GND','GSR','INV')]
    db = design(d, 'db').read_bytes()
    require(len(cells) == struct.unpack_from('<I', db)[0], 'DB record count')
    result = {}
    for i, (k, n) in enumerate(cells):
        seq, idx, typ, y, x, j, u = struct.unpack_from('<IIHHHHI', db, 16 + 20*i)
        require(i == seq and n not in result, 'DB record order')
        result[n] = (k, typ, y, x, j)
    return result


# Physical mapping for the PC13 RVI board only. The system ports, logical
# address bits, initialization contents and the two RF read ports do not change.
RVI27_BANKS = {
    'murax/system_spRam/gowinSp16': 0,
    'murax/system_spRam/gowinSp16_1': 1,
    'murax/system_cpu/RegFilePlugin_regFile_RegFilePlugin_regFile_0_0_s': 3,
    'murax/system_cpu/RegFilePlugin_regFile_RegFilePlugin_regFile_0_0_s0': 2,
    **{f'murax/system_instructionRam/ram_ram_{i}': site
       for i, site in enumerate((5, 4, 6, 7))},
}


def expected_sites(d, rvi27=False):
    sites = places(d)
    if rvi27:
        from state6_timing import Net
        net = Net(design(d, 'vo').read_text())
        require(not net.irq, 'RVI27 excludes interrupts')
        net.inspect(rvc=False)
        banks = {n for n, (k, *_) in sites.items() if k in ('SP','SDPB')}
        require(banks == RVI27_BANKS.keys(), 'Unexpected PC13 RAM instances')
        for name, index in RVI27_BANKS.items():
            kind, typ, y, x, j = sites[name]
            # The two centre columns interrupt the three-column RAM pitch.
            col = 2 + 3*index + (6 if index >= 5 else 0)
            sites[name] = (kind, typ, y, col, j)
    return sites


def lock(d, rvi27=False):
    cst = (d / SDC.with_suffix('.cst')).read_text()
    if rvi27:
        # Replace only the RAM sites. Every logic placement is checked below.
        cst = re.sub(r'(?m)^INS_LOC "[^"]+" BSRAM_R10\[\d+\];$', '', cst)
    existing = dict(re.findall(r'INS_LOC\s+"([^"]+)"\s+([^;]+);', cst))
    for name, (kind, typ, y, x, j) in sorted(expected_sites(d, rvi27).items()):
        if kind.startswith('DFF') and y == 21:  # Input register is fixed by IO_LOC.
            continue
        if kind in ('SP','SDPB'):
            require(typ in (88,199) and y == 10 and x >= 2 and x % 3 == 2, 'RAM site')
            site = f'BSRAM_R10[{(x-2)//3 - (2 if x >= 23 else 0)}]'
        elif kind.startswith(('LUT','DFF','ALU')):
            require(0 <= j < 8, 'Logic site')
            site = f'R{y}C{x}[{j//2}][{"AB"[j%2]}]'
        else:
            continue  # Wide mux sites follow their input LUTs; verify after PNR.
        if name in existing:
            require(existing[name] == site, 'CST differs from DB: ' + name)
        else:
            cst += f'\nINS_LOC "{name}" {site};'
    return cst + '\n'


def build(src, dst, sdc, gowin, rvi27=False):
    project, = src.glob('*.gprj')
    for path in [*src.glob("*.bin"), project, src/'build_gowin.tcl'] + [
            src/e.attrib['path'] for e in ET.parse(project).iter('File')]:
        rel = path.relative_to(src)
        require(not rel.is_absolute() and '..' not in rel.parts, 'External project file')
        (dst/rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, dst/rel)
    (dst/SDC).write_text(sdc)
    (dst/SDC.with_suffix('.cst')).write_text(lock(src, rvi27))
    tcl = dst/'build_gowin.tcl'
    require(tcl.read_text().startswith('open_project '+project.name) and
            'run all' in tcl.read_text(), 'Expected local Gowin board project')
    with (dst/'gowin.log').open('w') as log:
        subprocess.run([gowin, tcl.name], cwd=dst, stdout=log, stderr=subprocess.STDOUT, check=True)
    require(clean(src,'vo') == clean(dst,'vo'), 'Logic changed after PNR')
    require(expected_sites(src, rvi27) == places(dst), 'Placement changed after PNR')
    report = design(dst,'tr').read_text()
    active = re.findall(r'TC_\w+\s+Actived\s+((?:set_|create_)[^\n]+)', report)
    require(sorted(commands(sdc)) == sorted(x.strip() for x in active), 'Inactive/missing constraint')
    return dict(same_bitstream=clean(src,'fs') == clean(dst,'fs'), sites=len(places(dst)))


def timing(d):
    text = design(d,'tr').read_text().replace('__H__','/')
    target, fmax = re.search(r'\bsys_clk\s+([\d.]+)\(MHz\)\s+([\d.]+)\(MHz\)',text).groups()
    result = dict(mhz=float(target), fmax=float(fmax))
    for mode in ('Setup','Hold'):
        section = text.split(' '+mode+' Paths Table\n')[-1]
        row = re.search(r'^\s*1\s+([-\d.]+)\s+(\S+)\s+(\S+)', section, re.M)
        result[mode.lower()] = float(row[1])
        if mode == 'Setup':
            result.update(start=row[2], end=row[3])
    result['violations'] = {k:int(v) for k,v in re.findall(r'<Numbers of (\w+) Violated Endpoints>:(\d+)',text)}
    return result


def detail(d):
    text = design(d, 'tr').read_text()
    html = (d/PNR/'MuraxV4_tr_content.html').read_text()
    # The net summary can differ from the first reported register path.
    worst = re.search(r'^\s*\d+\s+sys_clk\s+([-\d.]+)\s+[\d.]+\s*$',text,re.M)
    frequencies = re.findall(r'>([\d.]+)\(MHz\)<',html)
    require(worst and len(frequencies)==2, 'Expected one system frequency and net slack')
    return dict(sys_net_slack=float(worst[1]), html_mhz=float(frequencies[1]))


def run(src, dst, gowin, baseline, board_clock=False, rvi27=False):
    dst.mkdir(parents=True, exist_ok=False)
    vo = design(src,'vo').read_text()
    target = 25 if len(re.findall(r'^DFF\w* \\?\S*FazyFetch_base_\d+_\w+\s+\(',vo,re.M)) == 12 else 27
    sdc = (src/SDC).read_text()
    require('50.000 [get_pins {pll_inst/CLKOUTD}]' in sdc, 'Expected 20 MHz reference')
    if baseline:
        sdc = sdc.replace('50.000 [get_pins {pll_inst/CLKOUTD}]',
                          f'{1000/target:.3f} [get_pins {{pll_inst/CLKOUTD}}]').replace('] 25.000','] 20.000')
    else:
        from auto_proof import generate
        sdc = generate(vo, target, dst/'proof')
    if board_clock:
        sdc = sdc.replace(f'{1000/target:.3f} [get_pins {{pll_inst/CLKOUTD}}]',
                          '50.000 [get_pins {pll_inst/CLKOUTD}]')
        target = 20
    result = build(src, dst, sdc, gowin, rvi27)
    if rvi27:
        result['layout'] = 'rvi27'
        result['memory_sites'] = RVI27_BANKS
    result['detail'] = detail(dst)
    result['analysis_only'] = True
    result.update(original=timing(src), measured=timing(dst))
    require(result['measured']['mhz'] == target, 'Unexpected analysis clock')
    (dst/'summary.json').write_text(json.dumps(result, indent=2))
    print(src.name, result, flush=True)
    if rvi27:
        report = result['measured']
        require(report['violations'] == {'Setup':0,'Hold':0} and
                min(report['setup'], report['hold'], result['detail']['sys_net_slack']) >= 0 and
                result['detail']['html_mhz'] >= 27, 'RVI27 timing did not close')


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('source',type=Path)
    ap.add_argument('destination',type=Path)
    ap.add_argument('--baseline',action='store_true', help='Keep existing exceptions as a control')
    ap.add_argument('--board-clock', action='store_true', help='Recheck automatic rules at the 20 MHz PLL rate')
    ap.add_argument('--rvi27', action='store_true', help='Time the RVI memory floorplan at 27 MHz')
    ap.add_argument('--gowin',default='C:/Gowin/Gowin_V1.9.11.03_Education_x64/IDE/bin/gw_sh.exe')
    args = ap.parse_args()
    require(not (args.baseline and args.board_clock), 'Use original board report for the 20 MHz baseline')
    require(not (args.rvi27 and (args.board_clock or args.baseline)), 'RVI27 requires automatic 27 MHz STA')
    run(args.source, args.destination, args.gowin, args.baseline, args.board_clock, args.rvi27)
