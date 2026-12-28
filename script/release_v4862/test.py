"""Area V4.8.62. Functional acceptance and routing metrics are reported separately."""
from pathlib import Path
import argparse
import json
import sys
import subprocess
import hashlib

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'script'))
sys.path.insert(0, str(ROOT / 'tests'))
from dsp_shared.mapping import check as mapping
from dsp_shared.check import check as check_dsp
from release_v4858.test import record_benchmarks


def verify_report(build):
    summary = json.loads((build/'regression_v4858/summary.json').read_text(encoding='utf8'))
    if summary['rtl_sha256'] != hashlib.sha256((build/'MuraxJtag.v').read_bytes()).hexdigest():
        raise ValueError('Regression RTL hash mismatch')
    if len(summary['phases']) != 23 or any(row['status'] != 'PASS' for row in summary['phases']):
        raise ValueError('Incomplete regression')
    print('PASS 23 functional and build stages')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('build', type=Path, nargs='?', default=ROOT / 'build/v4862_soc')
    parser.add_argument('--check-only', action='store_true', help='Check RS1 equivalence, DSP and mapped hardware')
    args = parser.parse_args()
    build = args.build.resolve()
    mapping(build)
    subprocess.run([sys.executable, '-B', ROOT / 'tests/compact_pc/rs1_equivalence.py',
                    ROOT / 'dist/V4.8.61/MuraxJtag.v', build / 'MuraxJtag.v'], check=True)
    if args.check_only:
        check_dsp(build)
    else:
        subprocess.run([sys.executable, '-B', ROOT / 'tests/v4857/regression.py', build,
                        '--report-dir', 'regression_v4858'], cwd=ROOT, check=True)
        verify_report(build)
        record_benchmarks(build)
