"""Compare Gowin netlists using the verified V4.8.51 LUT numbering and INITs."""
import csv
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'script'))
from release_v4852.lut_breakdown import HASHES, extract


if __name__ == '__main__':
    HASHES['4853'] = 'efacc026dd6d8a3b8c57adcf24ae66da101d98f6de46fc447542d53a36d535e6'
    base, cascade, current = map(extract, ('4851', '4852', '4853'))
    with (ROOT / 'docs/v4_reports/lut_v4853.csv').open('w', newline='', encoding='utf8') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(['module', 'group', 'V4.8.51', 'V4.8.52', 'V4.8.53', 'vs51', 'vs52'])
        for k in sorted(base.keys() | cascade.keys() | current.keys()):
            w.writerow([*k, base[k], cascade[k], current[k], current[k]-base[k], current[k]-cascade[k]])
