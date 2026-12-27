"""Check both generator modes before synthesis can infer any dedicated muxes."""
import argparse
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[2]


def check(explicit, inferred):
    release = ROOT / 'dist/V4.8.58/MuraxJtag.v'
    if (explicit / release.name).read_bytes() != release.read_bytes():
        raise ValueError('Default RTL differs from V4.8.58')
    for folder, expected in [(explicit, (176, 28)), (inferred, (0, 0))]:
        rtl = (folder / release.name).read_text(encoding='utf8')
        if not re.search(r'^module MuraxJtag\b', rtl, re.M):
            raise ValueError(f'Missing SoC in {folder}')
        counts = tuple(len(re.findall(rf'^\s*MUX2_LUT{level}\b', rtl, re.M))
                       for level in (5, 6))
        if counts != expected:
            raise ValueError(f'{folder} expected {expected}, found {counts}')
        print(f'PASS {folder} MUX2_LUT5={counts[0]} MUX2_LUT6={counts[1]}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--explicit', type=Path, default=ROOT / 'build/v4858_soc')
    parser.add_argument('--inferred', type=Path, default=ROOT / 'build/v4858_inferred')
    args = parser.parse_args()
    check(args.explicit, args.inferred)
