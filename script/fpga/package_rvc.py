"""Package the verified RVC F2 project and intermediate Verilog as separate assets."""
import argparse
import csv
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from state6_timing import check_board_clock

ROOT = Path(__file__).resolve().parents[2]
VERSION = (ROOT/'VERSION').read_text().strip()
BUILD = ROOT/'build'/f"asic_v{VERSION.replace('.', '')}_rvc_f2_soc"
DIST = ROOT/'dist'/('V'+VERSION)
PREFIX = f'AsicNano-V{VERSION}-RVC-F2'
PIN = 'rtl/murax_tangnano4k_jtag.'
LICENSES = ['rtl/GoWinJtagLoader-LICENSE.txt', 'rtl/VexRiscv-LICENSE.txt']


def digest(data):
    return hashlib.sha256(data).hexdigest()


def checksums(files):
    return ''.join(f'{digest(data)}  {name}\n' for name,data in sorted(files.items())).encode()


def comparison(build, work):
    """Regenerate the hierarchical don't-care implementation from this build's C2."""
    rtl = 'MuraxJtag.v'
    image = rtl + '_toplevel_system_cpu_RegFilePlugin_regFile.bin'
    for name in (rtl, image):
        if (build/name).read_bytes() != (work/'raw'/name).read_bytes():
            raise ValueError(f'Stale Scala reference: {name}')
    with tempfile.TemporaryDirectory(prefix='rvc_bdd_', dir=build.parent) as tmp:
        stage = Path(tmp)
        for name in (rtl, image):
            shutil.copyfile(build/name, stage/name)
        subprocess.run([sys.executable, '-B', str(ROOT/'script/asic/c2_dc.py'),
                        str(stage), '--bdd-sta'], check=True)
        revised = (stage/rtl).read_bytes()
        proof = (stage/'rvc_dc/care.json').read_bytes()
        info = json.loads(proof)
        if (not info.get('consumer_sat') or not info.get('bdd_sta')
                or info.get('independent_x') != 0 or info.get('compressed') != 28460
                or info['sha256'] != digest(revised) or revised == (build/rtl).read_bytes()):
            raise ValueError('Missing or stale BDD-STA proof')
        return {'RV32C/MuraxJtag_original.v': (build/rtl).read_bytes(),
                'RV32C/MuraxJtag.v': revised, 'RV32C/'+image: (build/image).read_bytes(),
                'RV32C/care.json': proof}


def assets(build):
    check_board_clock(build)
    work = build.with_name(build.name+'_work')
    for log in ('audit/sinks.log', 'audit/export.log'):
        if 'no model found: SUCCESS' not in (build/log).read_text():
            raise ValueError(f'Unverified F2 build: {log}')
    with (build/'routed.csv').open() as f:
        row, = csv.DictReader(f)
    manifest = json.loads((build/'intermediate/manifest.json').read_text())
    if row['name'] != 'f2' or row['audit'] != 'pass' or int(row['pure']) != manifest['f2']['luts']:
        raise ValueError('F2 metrics do not match the verified network')
    if (manifest['f2'].get('variant') != 'S36' or int(row['pure']) != 141
            or int(row['phase_luts']) != 159 or manifest['f2'].get('expanded') != 159
            or manifest['f2'].get('compressed_encodings') != 28460):
        raise ValueError('Expected the verified S36 network and encoding profile')
    if max(sum(manifest['f2']['ports'], [])) > 8 or manifest['f2']['asic'] not in ('c2-ge', 'c2-dc', 'c2-bdd-sta'):
        raise ValueError('F2 RF depth or ASIC profile mismatch')
    common = {name:(build/name).read_bytes() for name in ['F2.v','gw_jtag.v','routed.csv',*LICENSES]}
    board = dict(common)
    for name in ('MuraxV4.8.44.gprj', 'build_gowin.tcl', PIN+'cst', PIN+'sdc'):
        board[name] = (build/name).read_bytes()
    if manifest['f2'].get('sat') != 'feedback' or manifest['f2'].get('timing_mhz') != 20:
        raise ValueError('Expected the SAT feedback timing profile')
    for name in ('proof/pins.json', 'proof/joint.smt2'):
        board[name] = (build/name).read_bytes()
    board['MuraxV4.fs'] = (build/'impl/pnr/MuraxV4.fs').read_bytes()
    # Only the validated mapped design and JTAG wrapper may enter the project.
    project = ET.fromstring(board['MuraxV4.8.44.gprj'])
    enabled = sorted(f.attrib['path'] for f in project.iter('File')
                     if f.get('type') == 'file.verilog' and f.get('enable', '1') == '1')
    if enabled != ['F2.v', 'gw_jtag.v']:
        raise ValueError(f'Unexpected Gowin inputs: {enabled}')
    sources = dict(common)
    for src in build.glob('MuraxJtag.v*'):
        sources['C2/'+src.name] = src.read_bytes()
    for src in (build/'intermediate').rglob('*'):
        if src.is_file():
            sources[src.relative_to(build/'intermediate').as_posix()] = src.read_bytes()
    sources['C4/MuraxJtag.v'] = (work/'c4.v').read_bytes()
    for src in build.glob('MuraxJtag.v*.bin'):
        sources['C4/'+src.name] = src.read_bytes()
    for name in ('e.v', 'e_decoder.v'):
        sources['stages/'+name] = (work/'opt/runs'/name).read_bytes()
    for key in manifest:
        for suffix in ('.v', '_decoder.v'):
            if key=='f2' and suffix=='_decoder.v':
                continue
            name = key+suffix
            sources['stages/'+name] = (work/'opt/runs'/name).read_bytes()
    pair = comparison(build, work)
    sources.update(pair)
    board.update(pair)
    for name in ('f2_decoder.v', 'boundary.json', 'manifest.json'):
        board[name] = sources[name]
    intro = f"""# {PREFIX}

PC13, RV32IC + Zmmul, interrupts off. Gowin GW1NSR-LV4CQN48PC6/I5.
S36 checks 28,460 normal compressed encodings. C.NOP (0x0001) is retained.
Relative to V6.1.6, the proof excludes 362 HINTs, 0x0000 and C.EBREAK.
The E reference has known internal differences on 65 excluded encodings.
Avoid relying on excluded encodings. DIV remains unsupported.
Timing was checked at 20 MHz with a 25 ns RF address budget.
The SAT feedback proof covers the new setup exceptions through selected pins.
It assumes the separate next-fetch setup exception used in the phase study.
The board PLL uses the 27 MHz oscillator and supplies 20 MHz via CLKOUTD.
The summary Fmax is an estimate. Only the 20 MHz timing target was checked.
The recorded whole-system Fmax is {row['fmax']} MHz.

Verilog guide / Verilog 文件说明
* F2.v and gw_jtag.v are the only synthesis inputs in the Gowin project.
  高云工程只编译这两份文件。F2.v 是经过无关项化简和 S36 映射的整机设计。
* f2_decoder.v is the extracted S36 decoder. Use boundary.json for output order.
  独立组合译码器的输出位序见 boundary.json。
* RV32C/MuraxJtag.v is the SAT-checked hierarchical BDD-STA implementation
  before Yosys mapping. MuraxJtag_original.v is its readable Scala reference.
  Use one at a time from RV32C/ with its RF image. Neither is loaded by Gowin.
  两份分层 RTL 分别为无关项化简后和化简前的版本。仿真时在 RV32C 目录
  选取一份并保留寄存器堆初始化文件。care.json 记录化简后的校验信息。
"""
    board['README.md'] = (intro+"""
Run gw_sh build_gowin.tcl with Gowin Education 1.9.11.03 in this directory.
The top is murax_tangnano4k_jtag. F2.v is the actual FPGA synthesis input.
MuraxV4.fs is the corresponding bitstream. No board programming is performed.
""").encode()
    sources['README.md'] = (intro+"""
Compile one design at a time. Several files intentionally define the same module.
* C2/MuraxJtag.v is the hierarchical Scala output for simulation and ASIC mapping.
  The ASIC flow resolves RVC don't-cares with timing-guided BDDs before Yosys mapping.
  Run script/asic/nangate45.py on the original S36 build. Use --source c2-ge for the baseline.
* C4/MuraxJtag.v and d2/MuraxJtag.v are intermediate LUT-based RTL.
  Use top MuraxJtag in each directory with its included RF image and Gowin primitives.
* f2_decoder.v is the standalone combinational module decoder(banks,half,y).
  boundary.json lists y in ascending order and the corresponding consumers.
  manifest.json records the RF depths. banks holds the two RAM halfwords.
* stages/e.v and stages/e_decoder.v are the verified E reference.
* stages/f2.v is S36 before flattening instance names.
  These are alternative snapshots. Do not add them all to a single project.
* F2.v and gw_jtag.v match the companion FPGA package byte for byte.
  Only these two Verilog files belong in the final Gowin project.
""").encode()
    return {'Verilog':sources, 'Gowin':board}


def package(dest, *, release=False):
    payloads = assets(BUILD)
    dest.mkdir(parents=True, exist_ok=True)
    paths = {k:dest/f'{PREFIX}-{k}.zip' for k in payloads}
    decoder = dest/f'{PREFIX}-decoder.v'
    for path in [*paths.values(), decoder, dest/'SHA256SUMS.txt']:
        if path.exists():
            raise FileExistsError(path)
    if release:
        subprocess.run([sys.executable, "-B", str(ROOT/"script/asic/nangate45.py"),
                        str(BUILD), "--tech", "saed32", "--release"], check=True)
    for k,files in payloads.items():
        with ZipFile(paths[k], 'x', compression=ZIP_DEFLATED) as archive:
            for name, data in sorted(files.items()):
                archive.writestr(name, data)
            archive.writestr('SHA256SUMS.txt', checksums(files))
        print(paths[k], len(files), 'files plus checksums')
    with decoder.open('xb') as f:
        f.write(payloads['Verilog']['f2_decoder.v'])
    paths['decoder'] = decoder
    (dest/'SHA256SUMS.txt').write_bytes(checksums({p.name:p.read_bytes() for p in paths.values()}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, default=DIST)
    parser.add_argument('--release', action='store_true',
                        help='Run default and E_post SAED32 evaluations before creating release assets')
    args = parser.parse_args()
    package(args.out, release=args.release)
