"""Run one list of already built images on MuraxJtag or an explicitly prepared board."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import time

out = Path('build/isa').resolve()
parser = argparse.ArgumentParser()
parser.add_argument('suite')
mode = parser.add_mutually_exclusive_group(required=True)
mode.add_argument('--rtl', type=Path, help='directory containing MuraxJtag.v and register file init')
mode.add_argument('--board', action='store_true', help='overwrites board RAM and leaves CPU held')
parser.add_argument('--prim', type=Path, default=Path('C:/Gowin/Gowin_V1.9.11.03_Education_x64/IDE/simlib/gw1n/prim_sim.v'))
parser.add_argument('--trace', action='store_true', help='log EX and WB for the first 200 RTL clocks')
args = parser.parse_args()
names = (out / (args.suite + '.txt')).read_text().split()
if not names or len(set(names)) != len(names):
    raise ValueError('empty or duplicate cases')
work = out / ('board' if args.board else 'rtl') / args.suite
work.mkdir(parents=True, exist_ok=True)
images = {n: (out / (n + '.bin')).read_bytes() for n in names}
if any(len(b) > 12288 or len(b) < 8224 or any(b[8192:8224]) for b in images.values()):
    raise ValueError('invalid RAM image')


def simulate():
    suite = Path(shutil.which('iverilog')).parents[1]
    os.environ['PATH'] = os.pathsep.join([str(suite / 'bin'), str(suite / 'lib'), os.environ['PATH']])
    rtl = (args.rtl / 'MuraxJtag.v').resolve()
    shutil.copy2(str(rtl) + '_toplevel_system_cpu_RegFilePlugin_regFile.bin', work)
    subprocess.run(['iverilog', '-g2012', '-DSYNTHESIS', '-s', 'isa_tb', f'-Pisa_tb.COUNT={len(names)}', '-o', work/'tb.vvp',
                    rtl, args.prim, Path(__file__).with_name('isa_tb.v')], check=True)
    (work / 'cases.txt').write_text('\n'.join(names) + '\n')
    chunks = []
    for b in images.values():
        words = struct.unpack('<3072I', b.ljust(12288, b'\0'))
        chunks.append(''.join(f'{w:08x}\n' for w in words))
    (work / 'images.hex').write_text(''.join(chunks))
    command = ['vvp', 'tb.vvp'] + (['+trace'] if args.trace else [])
    with subprocess.Popen(command, cwd=work, text=True, stdout=subprocess.PIPE) as proc:
        for line in proc.stdout:
            if line.startswith('CASE '):
                _, name, status, num, ticks = line.split()
                yield names[int(name)], status, num, int(ticks)
            else:
                print(line.strip(), flush=True)
    if proc.returncode:
        raise RuntimeError(f'vvp failed {proc.returncode}')


def board():
    for name in names:
        def tool(script, *options):
            p = subprocess.run([sys.executable, '-B', 'script/jtag_port/host/' + script + '.py',
                                *options], capture_output=True, text=True, timeout=30)
            s = p.stdout + p.stderr
            (work / (name + '_' + script + '.log')).write_text(s)
            return p.returncode, s
        rc, s = tool('murax_jtag_load', out / (name + '.bin'), '--memory-bytes', '12288',
                     '--log', work / (name + '_transfer.log'))
        if rc or any(key not in s for key in ['RESULT: PASS', 'READBACK: PASS', 'RESUME_USER2=0x00']):
            raise RuntimeError(s)
        time.sleep(.15)
        rc, s = tool('murax_read_results')
        m = re.search(r'^RAM: (.*)$', s, re.M)
        if not m or 'CPU remains held in reset.' not in s or rc not in (0, 1):
            raise RuntimeError(s)
        words = m[1].lower().split()
        if len(words) != 8 or rc != int(words[0] != '80000000'):
            raise RuntimeError(s)
        yield name, words[0], words[2], None


failed = 0
seen = []
with (work / 'results.jsonl').open('w') as report:
    for n, status, num, ticks in (board() if args.board else simulate()):
        seen.append(n)
        ok = status == '80000000' and ticks != 50000
        failed += int(not ok)
        print(n, 'PASS' if ok else 'FAIL', status, num, ticks, flush=True)
        print(json.dumps(dict(name=n, passed=ok, status=status, testnum=num, ticks=ticks,
                              sha256=hashlib.sha256(images[n]).hexdigest())), file=report, flush=True)
if seen != names:
    raise RuntimeError('incomplete execution')
print(len(names), 'tested,', failed, 'failed')
sys.exit(int(bool(failed)))
