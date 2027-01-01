"""E: compact one audited RVC placement, keeping the same netlist and SDC."""
import argparse
import csv
from collections import defaultdict
from pathlib import Path
import re
import shutil
import subprocess
import sys
from reuse25 import CST, PNR, SDC, TCL
from state6_timing import CPU, RF25, Net, check, require


def read_sites(path):
    cells = {}
    with (path / 'cls.csv').open(encoding='utf-8-sig') as f:
        for row in list(csv.reader(f))[1:]:
            for col in row[4:6]:
                for item in col.split(' | ') if col else []:
                    pin, kind, name = item.split()
                    cells[name] = (row[0], pin, kind)
    return cells


def distance(a, b):
    y, x, i = map(int, re.findall(r'\d+', a))
    v, u, j = map(int, re.findall(r'\d+', b))
    return 4*(abs(y-v)+abs(x-u))+abs(i-j)


def compact(cells, radius, mux, pc, peripheral):
    sites = defaultdict(dict)
    for name, (s, p, k) in cells.items():
        sites[s][name] = (p,k)

    def cpu(n):
        return n.startswith(CPU)

    def group(s, prefix):
        return [n for n,(p,k) in sites[s].items() if k.startswith(prefix)]

    def luts(s):
        return group(s,'LUT')

    def move(n, site, pin):
        old,p,k = cells[n]
        del sites[old][n]
        sites[site][n] = (pin,k)
        cells[n] = site,pin,k

    def single(s):
        return len(luts(s))==1 and not group(s,'ALU')

    def free(s):
        return 'A' if sites[s][luts(s)[0]][0]=='B' else 'B'

    def plain(s):
        return not group(s,'MUX') and not group(s,'ALU') and not group(s,'DFF')

    # Move PC flops only into occupied pairs with no other flops.
    if pc:
        for n in sorted(cells):
            s,p,k = cells[n]
            if not (n.startswith(CPU+'FazyFetch_base_') and k.startswith('DFF')):
                continue
            targets = [t for t in sites if not t.endswith("[3]") and plain(t) and len(luts(t))==2
                       and all(cpu(x) for x in luts(t))]
            if targets:
                target = min(targets,key=lambda t: (distance(s,t),t))
                if distance(s,target)<=radius:
                    move(n,target,p)

    # An ALU, feedback MUX or register with its source LUT stays together.
    # A free LUT pin beside such a pair can accept a standalone function.
    def sink(t, owner):
        if not single(t) or (not mux and group(t,'MUX')):
            return False
        if not all(cpu(n)==owner for n in sites[t]):
            return False
        return not any(sites[t][n][0]==free(t) for n in group(t,'DFF'))

    def pair(owner):
        sources = {s for s in sites if plain(s) and single(s) and cpu(luts(s)[0])==owner}
        targets = {t for t in sites if sink(t,owner)}
        pairs = sorted((int(t in sources), distance(s,t),s,t) for s in sources for t in targets
                       if s!=t and distance(s,t)<=radius)
        for _,_,s,t in pairs:
            if single(s) and sink(t,owner):
                move(luts(s)[0], t, free(t))
    pair(True)

    # Fold two ordinary mixed CPU/peripheral pairs into one CPU pair and
    # one peripheral pair. If another free peripheral slot exists, consume
    # it and release the second CLS completely.
    mixed = {s for s in sites if plain(s) and len(luts(s))==2 and
             sum(map(cpu,luts(s)))==1}
    candidates = sorted((distance(s,t),s,t) for s in mixed for t in mixed if s<t)
    for dist,s,t in candidates:
        if s not in mixed or t not in mixed or dist>radius:
            continue
        mixed.difference_update((s,t))
        a, = [n for n in luts(s) if cpu(n)]
        b, = [n for n in luts(t) if not cpu(n)]
        pin = cells[b][1]
        move(b, s, cells[a][1])
        move(a, t, pin)

    # Fill leftover CPU-only singletons with a free-standing LUT from
    # a mixed pair. Never displace a peripheral register or a wide MUX.
    for s in sorted(sites):
        if group(s,'MUX') or group(s,'ALU') or any(cpu(n) for n in group(s,'DFF')):
            continue
        src = [n for n in luts(s) if cpu(n)]
        if len(src)!=1 or len(sites[s])==1:
            continue
        targets = [t for t in sites if sink(t,True) and distance(s,t)<=radius]
        if targets:
            t=min(targets,key=lambda t:(distance(s,t),t))
            move(src[0],t,free(t))
    if peripheral:
        pair(False)
    return sum(any(cpu(n) for n in members) for members in sites.values()), sum(bool(x) for x in sites.values())


def rf_layout(cells, profile):
    """Placement refinements for the two V6.1.2 mappings. Preserve every CPU cell."""
    prefix = CPU + 'FazyFetch_iBusRsp_output_payload_rsp_inst_'
    if profile in ('bc', 'abc'):
        # The added decode LUTs take 279 CLS after generic packing. Three
        # pairs of mixed sites have compatible loader FFs (same CLK/CE/reset).
        # Keep each FF and its own LUT together, and pair the two CPU LUTs.
        for left, right in ((13, 8), (15, 7), (2, 5)):
            a, b = [cells[f'loader/scan_shift_user1_{i}_s1'] for i in (left, right)]
            dst, = [n for n, (s, p, k) in cells.items() if s == a[0] and n.startswith(CPU)]
            src = [n for n, (s, p, k) in cells.items() if s == b[0] and n.startswith('loader/')]
            require(len(src) == 2 and cells[dst][2].startswith('LUT'), 'Changed mixed CLS')
            for n in src:
                cells[n] = (a[0], 'B' if a[1] == 'A' else 'A', cells[n][2])
            cells[dst] = (b[0], b[1], cells[dst][2])
    # After B+C the critical chain has changed. Use the corresponding
    # halfword-selection and register-address LUTs of each mapping.
    moves = {'a': [('7_s17', 'R12C21[1]B'), ('15_s3', 'R12C23[2]A')],
             'abc': [('28_s4', 'R12C23[0]A'), ('17_s3', 'R12C20[0]B')]}
    for part, target in moves.get(profile, []):
        n = prefix + part
        q, = [m for m, (s, p, k) in cells.items() if s+p == target and k.startswith('LUT')]
        s, p, k = cells[n]
        t, r, u = cells[q]
        require(all(m.startswith(CPU) and typ.startswith('LUT')
                    for m, (site, _, typ) in cells.items() if site in (s, t)), 'Not a plain CPU pair')
        cells[n], cells[q] = (t, r, k), (s, p, u)
    predicted = len({s for n,(s,_,_) in cells.items() if n.startswith(CPU)}), len({v[0] for v in cells.values()})
    require(predicted == (276, 422), 'Unexpected RF25 placement')
    return predicted


def verify(guide, out, cells, predicted, rf25=False):
    # Placement must not change a primitive, pin connection, LUT table
    # or clock constraint. Check the actual VO, including dedicated MUXes.
    if read_sites(out) != cells:
        raise ValueError("Mapping or placement differs from plan")
    def signature(directory):
        vo = (directory / PNR / "MuraxV4.vo").read_text()
        return Net(vo).cells, sorted(re.findall(r"^defparam .*$", vo, re.M))
    if signature(guide) != signature(out):
        raise ValueError("Routed primitive connectivity or parameters changed")
    with (out / "cls.csv").open(encoding="utf-8-sig") as f:
        rows = list(csv.reader(f))[1:]
    if (sum(bool(row[4]) for row in rows), len(rows)) != predicted:
        raise ValueError("Routed CPU/located CLS differ from plan")
    if rf25:
        report = (out / PNR / "MuraxV4.rpt.txt").read_text()
        require(re.search(r"CLS\s*\|\s*427/", report), "Expected 427 SoC CLS")
    check(out, 16, "rvc", rf25)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('guide',type=Path)
    parser.add_argument('out',type=Path)
    parser.add_argument('--radius',type=int,default=26,
                        help='Maximum 4*(row + column distance) plus CLS index distance')
    parser.add_argument('--mux', action='store_true',
                        help='Diagnostic only: try occupied MUX sites, reject any displacement')
    parser.add_argument('--no-pc', action='store_true')
    parser.add_argument('--no-peripheral', action='store_true')
    parser.add_argument('--route',type=int,choices=[1,2],default=2)
    parser.add_argument('--gowin',type=Path,default=Path('C:/Gowin/Gowin_V1.9.11.03_Education_x64/IDE/bin/gw_sh.exe'))
    parser.add_argument('--rf25', choices=['base','a','bc','abc'],
                        help='Apply the 20 ns RF budget to the matching original or B+C guide')
    args=parser.parse_args()
    guide,out=args.guide.resolve(),args.out.resolve()
    if out.exists() or out.is_relative_to(guide):
        raise FileExistsError(out)
    check(guide,16,'rvc')
    original=read_sites(guide)
    cells=original.copy()
    predicted=compact(cells,args.radius,args.mux,not args.no_pc,not args.no_peripheral)
    if args.rf25:
        predicted = rf_layout(cells, args.rf25)
    print('planned CPU / located CLS',predicted,'moved',sum(cells[n]!=v for n,v in original.items()),flush=True)
    out.mkdir()
    for name in ('rtl','firmware'):
        shutil.copytree(guide/name,out/name)
    for name in ['MuraxV4.8.44.gprj','gw_jtag.v','MuraxJtag.v',TCL,*[x.name for x in guide.glob('MuraxJtag.v*.bin')]]:
        shutil.copy2(guide/name,out/name)
    if args.route==2:
        (out/TCL).write_text((out/TCL).read_text().replace('route_option 1','route_option 2'))
    if args.rf25:
        with (out/SDC).open('a') as f:
            f.write('\n' + RF25 + '\n')
    with (out/CST).open('a') as f:
        f.write('\n')
        for n,(s,p,k) in sorted(cells.items()):
            if not k.startswith('MUX'):
                f.write(f'INS_LOC "{n}" {s}[{p}];\n')
    with (out/'gowin.log').open('w') as log:
        subprocess.run([args.gowin.resolve(strict=True),TCL],cwd=out,stdout=log,stderr=subprocess.STDOUT,check=True)
    if not (out/PNR/'MuraxV4.fs').is_file():
        raise ValueError('Missing bitstream')
    subprocess.run([sys.executable,'-B',Path(__file__).with_name('cls_audit.py'),out/PNR,out/'cls.csv'],check=True)
    verify(guide, out, cells, predicted, bool(args.rf25))


if __name__=='__main__':
    main()
