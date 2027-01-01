"""Replay the same ISA images on the routed RVC board, one reset per process."""
import argparse
import csv
import hashlib
import os
from pathlib import Path
import re
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
FAST = 'f8d2bac6f9292d8c7cd8110e82b509c6597689fe4178a65152ea42c0dcf4c358'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def compile_board(design, fast, out):
    suite = Path(os.environ.get('OSS_CAD_SUITE', Path(os.environ['LOCALAPPDATA'])/'oss-cad-suite'))
    env = dict(os.environ, VERILATOR_ROOT=(suite/'share/verilator').as_posix(),
               PATH=os.pathsep.join([str(suite/'bin'), str(suite/'lib'),
                                     'C:/Program Files/Git/usr/bin', os.environ['PATH']]))
    if sha(fast) != FAST:
        raise ValueError('Expected the pinned indexed Gowin simulation library')
    obj = out/'obj'
    board = design/'audit/impl/pnr/MuraxV4.vo'
    print('Routed VO', sha(board), flush=True)
    commands = [
        [suite/'bin/verilator_bin.exe', '--output-split', '0', '-DSYNTHESIS', '-DISA_CASE',
         '--cc', '--timing', '--main', '--exe', '--Mdir', obj, '--top-module', 'routed_bench_tb',
         '-Wno-fatal', board, design/'gw_jtag.v', fast, HERE.parent/'rtl_d_routed_bench_tb.v'],
        ['make', '-C', obj, '-f', 'Vrouted_bench_tb.mk', '-j1',
         'VERILATOR_ROOT='+env['VERILATOR_ROOT'], 'SHELL=sh.exe', 'USER_CPPFLAGS=-std=gnu++17']]
    for name, cmd in zip(('verilate','make'), commands):
        with (out/(name+'.log')).open('w') as log:
            subprocess.run(cmd, cwd=out, env=env, check=True, stdout=log,
                           stderr=subprocess.STDOUT, timeout=900)
    return obj/'Vrouted_bench_tb.exe', env


def run_image(exe, env, out, binary):
    data = binary.read_bytes()
    if not 8224 <= len(data) <= 12288 or any(data[8192:8224]):
        raise ValueError(binary)
    for prefix, words in [('i', data[:8192]), ('d', data[8192:].ljust(4096,b'\0'))]:
        for j in range(4):
            (out/f'{prefix}{j}.hex').write_text(''.join(f'{b:02x}\n' for b in words[j::4]))
    log = subprocess.check_output([exe], cwd=out, env=env, text=True, timeout=30)
    result, = re.findall(r'^ISA ([\da-f]{8}) ([\da-f]{8}) (\d+)$', log, re.M)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('design', type=Path)
    parser.add_argument('--fast', type=Path, required=True)
    parser.add_argument('--images', type=Path, default=Path('build/isa'))
    parser.add_argument('--reference', type=Path,
                        default=ROOT/'docs/asic_reports/asic_v6.1.0_isa.csv')
    parser.add_argument('--zca', action='store_true', help='Also run the dedicated two-slot Zca images')
    args = parser.parse_args()
    out = args.images.resolve()/'routed'
    out.mkdir(exist_ok=True)
    exe, env = compile_board(args.design.resolve(), args.fast.resolve(), out)
    with args.reference.open() as f:
        rows = list(csv.DictReader(f))
    if len(rows) != 177 or len({r['name'] for r in rows}) != 177:
        raise ValueError('Expected all 177 distinct RVC reference images')
    if args.zca:
        names = (args.images/'zca.txt').read_text().split()
        expected = [f'zca-{slot}-{i:04}' for slot in (0,2) for i in range(0,3127,105)]
        if names != expected:
            raise ValueError('Missing or reordered Zca cases')
        for name in names:
            count = min(105,3127-int(name.split('-')[-1]))
            rows.append(dict(suite='zca', name=name, passed='True', status='80000000',
                             testnum=f'{count:08x}', ticks=None,
                             sha256=sha(args.images/(name+'.bin')), waiver=''))
    errors = []
    with (out/'results.csv').open('w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=rows[0], lineterminator='\n')
        writer.writeheader()
        for r in rows:
            binary = args.images/(r['name']+'.bin')
            if sha(binary) != r['sha256']:
                raise ValueError(f'Firmware digest mismatch {binary}')
            status, detail, ticks = run_image(exe, env, out, binary)
            passed = status == '80000000' and 0 < int(ticks) < 50000
            actual = dict(r, status=status, testnum=detail, ticks=ticks, passed=str(passed))
            # New Zca programs have no historical cycle count. The paired
            # checker compares them against a fresh RTL run independently.
            mismatch = any(v is not None and v != actual[k] for k,v in r.items())
            if mismatch:
                errors.append(r['name'])
            writer.writerow(actual)
            f.flush()
            print(r['name'], status, detail, ticks, 'DIFF' if mismatch else 'MATCH', flush=True)
    if errors:
        raise SystemExit(f'{len(errors)} mismatches, first five: {errors[:5]}')
    print('Matched 177 reference images including known failures and', len(rows)-177, 'new signatures.')


if __name__ == '__main__':
    main()
