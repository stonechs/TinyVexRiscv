"""Fixed-placement, analysis-only PC13 builds. Never write the source design."""
import argparse
import hashlib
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


# Physical mapping for PC13 boards without IRQ. The system ports, logical
# address bits, initialization contents and the two RF read ports do not change.
RVI27_BANKS = {
    'murax/system_spRam/gowinSp16': 0,
    'murax/system_spRam/gowinSp16_1': 1,
    'murax/system_cpu/RegFilePlugin_regFile_RegFilePlugin_regFile_0_0_s': 3,
    'murax/system_cpu/RegFilePlugin_regFile_RegFilePlugin_regFile_0_0_s0': 2,
    **{f'murax/system_instructionRam/ram_ram_{i}': site
       for i, site in enumerate((5, 4, 6, 7))},
}


# S36 uses flattened hierarchy names. Keep each port and its contents intact.
RVC25_BANKS = {
    'murax/system_spRam/gowinSp16': 1,
    'murax/system_spRam/gowinSp16_1': 2,
    'murax/system_cpu/RegFilePlugin_regFile_RegFilePlugin_regFile_0_0_s': 4,
    'murax/system_cpu/RegFilePlugin_regFile_RegFilePlugin_regFile_0_0_s0': 3,
    **{f'murax/system_instructionRam/ram_ram_{i}': site
       for i, site in enumerate((6, 5, 7, 8))},
}


def expected_sites(d, rvi27=False, rvc25=False):
    sites = places(d)
    if rvi27 or rvc25:
        from state6_timing import Net
        vo = design(d, 'vo').read_text()
        net = Net(vo.replace('__H__', '/'))
        require(not net.irq, 'Memory-only floorplans exclude interrupts')
        net.inspect(rvc=rvc25)
        mapping = RVC25_BANKS if rvc25 else RVI27_BANKS
        if '__H__' in vo:
            mapping = {n.replace('/', '__H__'): i for n, i in mapping.items()}
        banks = {n for n, (k, *_) in sites.items() if k in ('SP','SDPB')}
        require(banks == mapping.keys(), 'Unexpected PC13 RAM instances')
        for name, index in mapping.items():
            kind, typ, y, x, j = sites[name]
            # The two centre columns interrupt the three-column RAM pitch.
            col = 2 + 3*index + (6 if index >= 5 else 0)
            sites[name] = (kind, typ, y, col, j)
    return sites


def lock(d, rvi27=False, rvc25=False):
    cst = (d / SDC.with_suffix('.cst')).read_text()
    if rvi27 or rvc25:
        # Replace only the RAM sites. Every logic placement is checked below.
        cst = re.sub(r'(?m)^INS_LOC "[^"]+" BSRAM_R10\[\d+\];$', '', cst)
    existing = dict(re.findall(r'INS_LOC\s+"([^"]+)"\s+([^;]+);', cst))
    for name, (kind, typ, y, x, j) in sorted(expected_sites(d, rvi27, rvc25).items()):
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


def irq_floorplan(src, compressed=False):
    """V6.1.9 IRQ profiles. Keep the board I/O and replace instance sites."""
    from state6_timing import Net
    net = Net(design(src, 'vo').read_text())
    require(net.irq, 'IRQ profile requires interrupts')
    if not compressed:
        net.inspect(rvc=False)
    # The compressed design is checked with its phase proof in auto_proof.generate.
    board = (src / SDC.with_suffix('.cst')).read_text()
    fixed = Path(__file__).with_name('rvc_irq.cst' if compressed else 'rvi_irq.cst').read_text()
    pattern = r'(?m)^INS_LOC "([^"]+)" [^;]+;$'
    names = re.findall(pattern, fixed)
    applicable = {n for n, (k, _, y, x, j) in places(src).items()
                  if k in ('SP', 'SDPB', 'ALU') or k.startswith('LUT')
                  or (k.startswith('DFF') and y != 21)}
    require(len(names) == len(applicable) and set(names) == applicable,
            'IRQ floorplan does not match the mapped design')
    require(set(re.findall(pattern, board)) <= applicable, 'Unknown board location')
    return re.sub(pattern, '', board) + '\n' + fixed


def verify_placement(src, dst, rvi27=False, irq_layout=False, rvc25=False, rvc_irq=False):
    require(clean(src,'vo') == clean(dst,'vo'), 'Logic changed after PNR')
    if irq_layout or rvc_irq:
        require((dst / SDC.with_suffix('.cst')).read_text() == irq_floorplan(src, rvc_irq),
                'Unexpected IRQ constraints')
        lock(dst)  # Check each explicit location against the routed DB.
        # Include inferred wide mux sites and the IO register in the check.
        signature = json.dumps(sorted(places(dst).items())).encode()
        expected = ('74f1799f8ba24a530cd9494ec83b13820d88fe3bd77358d126f4abdddcc08281' if rvc_irq else
                    'cf247e07fb45d1db3e0e7c83541e107d2781f4e7669f20116ea7b95d2d5ebcca')
        require(hashlib.sha256(signature).hexdigest() == expected, 'IRQ placement changed')
    else:
        require(expected_sites(src, rvi27, rvc25) == places(dst), 'Placement changed after PNR')


def copy_project(src, dst):
    project, = src.glob('*.gprj')
    for path in [*src.glob("*.bin"), project, src/'build_gowin.tcl'] + [
            src/e.attrib['path'] for e in ET.parse(project).iter('File')]:
        rel = path.relative_to(src)
        require(not rel.is_absolute() and '..' not in rel.parts, 'External project file')
        (dst/rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, dst/rel)
    tcl = dst/'build_gowin.tcl'
    require(tcl.read_text().startswith('open_project '+project.name) and
            'run all' in tcl.read_text(), 'Expected local Gowin board project')
    return tcl


def invoke(tcl, gowin):
    dst = tcl.parent
    with (dst/'gowin.log').open('w') as log:
        subprocess.run([gowin, tcl.name], cwd=dst, stdout=log, stderr=subprocess.STDOUT, check=True)


def build(src, dst, sdc, gowin, rvi27=False, irq_layout=False, rvc25=False, rvc_irq=False):
    tcl = copy_project(src, dst)
    (dst/SDC).write_text(sdc)
    cst = irq_floorplan(src, rvc_irq) if irq_layout or rvc_irq else lock(src, rvi27, rvc25)
    (dst/SDC.with_suffix('.cst')).write_text(cst)
    if rvc25 or rvc_irq:
        recipe, count = re.subn(r'(?m)^set_option -route_option [12]$', 'set_option -route_option 1',
                                tcl.read_text())
        require(count == 1, 'Expected a single Gowin route option')
        tcl.write_text(recipe)
    invoke(tcl, gowin)
    verify_placement(src, dst, rvi27, irq_layout, rvc25, rvc_irq)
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


def run(src, dst, gowin, baseline, board_clock=False, rvi27=False, irq_mhz=None, rvc25=False, rvc_irq_mhz=None):
    dst.mkdir(parents=True, exist_ok=False)
    vo = design(src,'vo').read_text()
    target = 25 if len(re.findall(r'^DFF\w* \\?\S*FazyFetch_base_\d+_\w+\s+\(',vo,re.M)) == 12 else 27
    sdc = (src/SDC).read_text()
    require('50.000 [get_pins {pll_inst/CLKOUTD}]' in sdc, 'Expected 20 MHz reference')
    original = src
    rvc_irq = rvc_irq_mhz is not None
    if rvc_irq:
        from rvc_irq import specialize
        require(target == 25 and not baseline and not board_clock, 'Expected automatic RVC timing')
        src = dst/'guide'
        tcl = copy_project(original, src)
        (src/'MuraxJtag.v').write_text(specialize(original, dst/'mret'))
        invoke(tcl, gowin)
        vo = design(src, 'vo').read_text()
    if baseline:
        sdc = sdc.replace('50.000 [get_pins {pll_inst/CLKOUTD}]',
                          f'{1000/target:.3f} [get_pins {{pll_inst/CLKOUTD}}]').replace('] 25.000','] 20.000')
    else:
        from auto_proof import generate
        sdc = generate(vo, target, dst/'proof')
    irq_layout = irq_mhz is not None
    if board_clock or irq_layout or rvc_irq:
        # The proof is structural. Only the system period changes for this check.
        requested = rvc_irq_mhz if rvc_irq else (irq_mhz if irq_layout else 20)
        sdc = sdc.replace(f'{1000/target:.3f} [get_pins {{pll_inst/CLKOUTD}}]',
                          f'{1000/requested:.3f} [get_pins {{pll_inst/CLKOUTD}}]')
        target = requested
    result = build(src, dst, sdc, gowin, rvi27, irq_layout, rvc25, rvc_irq)
    if rvc_irq:
        result.update(layout='rvc_irq', route_option=1, requested_mhz=target,
                      same_bitstream=clean(original,'fs') == clean(dst,'fs'))
    if rvc25:
        result.update(layout='rvc25', memory_sites=RVC25_BANKS, route_option=1)
    if irq_layout:
        result['layout'] = 'rvi_irq'
        result['requested_mhz'] = target
    if rvi27:
        result['layout'] = 'rvi27'
        result['memory_sites'] = RVI27_BANKS
    result['detail'] = detail(dst)
    result['analysis_only'] = True
    result.update(original=timing(original), measured=timing(dst))
    require(abs(result['measured']['mhz'] - target) < 0.001, 'Unexpected analysis clock')
    (dst/'summary.json').write_text(json.dumps(result, indent=2))
    print(src.name, result, flush=True)
    if rvi27 or rvc25 or irq_layout or rvc_irq:
        report = result['measured']
        require(report['violations'] == {'Setup':0,'Hold':0} and
                min(report['setup'], report['hold'], result['detail']['sys_net_slack']) >= 0 and
                result['detail']['html_mhz'] >= target, f'{target:g} MHz timing did not close')


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('source',type=Path)
    ap.add_argument('destination',type=Path)
    ap.add_argument('--baseline',action='store_true', help='Keep existing exceptions as a control')
    ap.add_argument('--board-clock', action='store_true', help='Recheck automatic rules at the 20 MHz PLL rate')
    ap.add_argument('--rvi27', action='store_true', help='Time the RVI memory floorplan at 27 MHz')
    ap.add_argument('--rvc25', action='store_true', help='Time the RVC S36 memory floorplan at 25 MHz')
    ap.add_argument('--rvc-irq-mhz', type=float, help='Prove MRET and time RVC + IRQ at 20 to 25 MHz')
    ap.add_argument('--irq-mhz', type=float, help='Time the fixed RVI + IRQ floorplan at 20 to 27 MHz')
    ap.add_argument('--gowin',default='C:/Gowin/Gowin_V1.9.11.03_Education_x64/IDE/bin/gw_sh.exe')
    args = ap.parse_args()
    require(not (args.baseline and args.board_clock), 'Use original board report for the 20 MHz baseline')
    require(args.irq_mhz is None or 20 <= args.irq_mhz <= 27, 'IRQ clock out of range')
    require(args.rvc_irq_mhz is None or 20 <= args.rvc_irq_mhz <= 25, 'RVC IRQ clock out of range')
    profiles = sum((args.rvi27, args.rvc25, args.rvc_irq_mhz is not None, args.irq_mhz is not None))
    require(profiles <= 1, 'Choose one floorplan')
    require(not (profiles and (args.board_clock or args.baseline)),
            'Floorplan replay requires automatic STA')
    run(args.source, args.destination, args.gowin, args.baseline, args.board_clock, args.rvi27, args.irq_mhz, args.rvc25, args.rvc_irq_mhz)
