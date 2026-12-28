"""Run RV32I or Zmmul firmware on the selected RTL using the board loader interface."""
import argparse
import os
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys

root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root / 'script'))
local_suite = Path.home() / 'AppData/Local/oss-cad-suite'
if local_suite.exists():
    os.environ.setdefault('OSS_CAD_SUITE', str(local_suite))
local_ide = Path('C:/Gowin/Gowin_V1.9.11.03_Education_x64/IDE')
if local_ide.exists():
    os.environ.setdefault('GOWIN_IDE', str(local_ide))
from release_v4820.test import env, ide, msys, suite
if os.name == 'nt' and Path('C:/Program Files/Git/usr/bin/sh.exe').exists():
    env['PATH'] = 'C:/Program Files/Git/usr/bin;' + env['PATH']

parser = argparse.ArgumentParser()
parser.add_argument('build', type=Path, help='Gowin build directory containing MuraxJtag.v')
mode = parser.add_mutually_exclusive_group()
mode.add_argument('--coremark-o3', action='store_true', help='Run the Zmmul CoreMark -O3 build')
mode.add_argument('--rv32i', action='store_true', help='Run the RV32I control images')
args = parser.parse_args()
design = args.build.resolve(strict=True)
work = design / 'bench'
variant = 'rv32i' if args.rv32i else 'o3' if args.coremark_o3 else ''
firmware = design / ('firmware_' + variant if variant else 'firmware')
prefix = variant + '_' if variant else ''
work.mkdir(exist_ok=True)
top = 'benchmark_ram_tb'
# Older ASIC builds expose the RAW interlock. Fixed-phase cores have no
# such signal, and the testbench checks the stronger EX/MEM invariant.
fixed_phase = 'rawStall' not in (design / 'MuraxJtag.v').read_text(errors='replace')
phase_flags = ['-DASIC_FIXED_PHASE'] if fixed_phase else []


def run(log, command, cwd=work):
    with (work / log).open('w') as stream:
        subprocess.run(command, cwd=cwd, env=env, stdout=stream, stderr=subprocess.STDOUT,
                       check=True, timeout=900)
    return (work / log).read_text(errors='replace')


run('verilate.log', [suite / 'bin/verilator_bin.exe', '-DSYNTHESIS', '-DASIC_PROFILE', *phase_flags, '--cc', '--timing',
                     '--main', '--exe', '--Mdir', 'obj', '--top-module', top, '-Wno-fatal',
                     (design / 'MuraxJtag.v').as_posix(),
                     (ide / 'simlib/gw1n/prim_sim.v').as_posix(),
                     (root / 'tests/fazy/benchmark_ram_tb.v').as_posix()])
run('compile.log', [shutil.which('make') or 'make', '-C', 'obj', '-f', f'V{top}.mk',
                    '-j4', 'SHELL=sh.exe', 'USER_CPPFLAGS=-std=gnu++17'])
results = {}
for name in ('coremark', 'dhrystone_100'):
    dest = work / (prefix + name)
    run(prefix + name + '_prepare.log', [sys.executable, '-B', root / 'script/harvard/prepare_split4k.py',
                                firmware / (name + '.bin'), dest])
    for image in design.glob('MuraxJtag.v*.bin'):
        shutil.copy2(image, dest)
    output = run(prefix + name + '.log', [work / 'obj' / f'V{top}.exe'], dest)
    profile = re.search(r'PROFILE ticks=(\d+) retired=(\d+) raw=(\d+) dspRaw=(\d+)', output)
    done = re.search(r'PASS benchmark cycles=(\d+)', output)
    mul = re.search(r'MULTIPLIES (\d+)', output)
    if not profile or not done or not mul or done[1] != profile[1]:
        raise RuntimeError(f'Check {work / (prefix + name + ".log")} for missing or inconsistent results')
    cycles, retired, raw, dsp_raw = map(int, profile.groups())
    mul_count = int(mul[1])
    if args.rv32i and mul_count:
        raise RuntimeError('Unexpected multiply in RV32I control run')
    results[name] = dict(cycles=cycles, multiplies=mul_count, retired=retired, raw_stalls=raw, mul_or_shift_dependency_raw_stalls=dsp_raw,
                         per_mhz=(1e6 if name == 'coremark' else 100e6 / 1757) / cycles)
    if fixed_phase:
        phases = re.search(r'PHASES ex=(\d+) mem=(\d+) refill=(\d+)', output)
        if not phases or sum(map(int, phases.groups())) != cycles:
            raise RuntimeError(f'Check {name} phase counts')
        results[name].update(ex_cycles=int(phases[1]), mem_cycles=int(phases[2]), refill_cycles=int(phases[3]))
report = json.dumps(results, indent=2)
(work / (prefix + 'results.json')).write_text(report + '\n')
print(report)
