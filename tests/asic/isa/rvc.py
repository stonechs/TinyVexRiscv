"""Run the RV32 riscv-tests C cases in PC13, plus mixed-width programs."""
from pathlib import Path
import re
from build_tests import compile_case, isa, out

out.mkdir(parents=True, exist_ok=True)
# rv32uc/rvc.S includes rv64uc/rvc.S with this single macro substitution.
wrapper = (isa/'rv32uc/rvc.S').read_text()
if '#define RVTEST_RV64U RVTEST_RV32U' not in wrapper or '../rv64uc/rvc.S' not in wrapper:
    raise ValueError('review upstream RV32 wrapper')
text = (isa/'rv64uc/rvc.S').read_text()
for old, new in [
    ('\nRVTEST_RV64U\n', '\nRVTEST_RV32U\n'),
    ('data: \\', '.pushsection .data; data: \\'),
    ('.align 12; \\\n        .skip 4094;', '.popsection; .org 4094;')
]:
    if text.count(old) != 1:
        raise ValueError(old)
    text = text.replace(old, new)
name = 'rv32uc-rvc'
source = out/(name + '.S')
source.write_text(text)
compile_case(source, name, compressed=True)
listing = source.with_suffix('.lst').read_text()
if not re.search(r'^\s*ffe:\s+00158593', listing, re.M):
    raise ValueError('missing 32-bit addi at 4094')
names = [name]
compile_case(Path(__file__).with_name('rvc_mixed.S'), 'rvc-mixed', compressed=True)
names.append('rvc-mixed')
(out/'rvc.txt').write_text(''.join(n+'\n' for n in names))
# Re-assemble the exact ACT and DV inputs with compressed encoding enabled.
for group in ['act', 'dv']:
    cases = (out/(group+'.txt')).read_text().split()
    if len(cases) != dict(act=48, dv=16)[group]:
        raise ValueError(group)
    for n in cases:
        compile_case(out/(n+'.S'), 'c-'+n, compressed=True)
    (out/('c-'+group+'.txt')).write_text(''.join('c-'+n+'\n' for n in cases))
