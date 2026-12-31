"""Reuse the pinned riscv-dv PyGen opcode sampler. No UVM or PyVSC constraint engine."""
import ast
from collections import Counter
import copy
import logging
from pathlib import Path
import random
import re
import sys
from build_tests import out
from vectors import rr, ri, expected, check, build

sys.path.insert(0, str(out / 'dvdeps'))
from bitstring import BitArray

root = Path('third_party/riscv-dv/pygen/pygen_src/isa')
definitions = {}
for group in ['rv32i', 'rv32m']:
    text = (root / (group + '_instr.py')).read_text()
    for name, fmt in re.findall(r'DEFINE_INSTR\(riscv_instr_name_t\.(\w+),\s*riscv_instr_format_t\.(\w+)', text):
        op = name.lower()
        if op in rr + ri:
            if fmt != ('R_FORMAT' if op in rr else 'I_FORMAT'):
                raise ValueError((op, fmt))
            definitions[op] = fmt
if set(definitions) != set(rr + ri):
    raise ValueError(definitions)

# Only import the upstream class method that has no PyVSC dependencies.
# The instruction templates here are mnemonics. Operands and checks are local.
source = root / 'riscv_instr.py'
cls = next(c for c in ast.parse(source.read_text()).body
           if isinstance(c, ast.ClassDef) and c.name == 'riscv_instr')
method = next(f for f in cls.body if isinstance(f, ast.FunctionDef) and f.name == 'get_rand_instr')
scope = dict(random=random, copy=copy, BitArray=BitArray, sys=sys, logging=logging)
exec(compile(ast.Module(body=[method], type_ignores=[]), str(source), 'exec'), scope)
sampler = type('riscv_instr', (), dict(get_rand_instr=scope['get_rand_instr'],
                                     instr_template={n: n for n in definitions}))
scope['riscv_instr'] = sampler
# Upstream uses randrange(0,len(include_instr)-1), with exclusive upper bound.
allowed = list(definitions) + [None]
names = []
coverage = Counter()
for seed in range(16):
    random.seed(seed)
    regs = [0] + [random.getrandbits(32) for _ in range(30)]
    lines = [f'li x{i},{regs[i]}' for i in range(1, 31)]
    last = 1
    for index in range(1, 257):
        op = sampler.get_rand_instr(include_instr=allowed)
        coverage[op] += 1
        src = last if random.randrange(2) else random.randrange(31)
        rd = random.randrange(31)
        if definitions[op] == 'R_FORMAT':
            rs2 = random.randrange(31)
            arg, b = f'x{rs2}', regs[rs2]
        else:
            b = random.randrange(32) if op in ('slli', 'srli', 'srai') else random.randrange(-2048, 2048)
            arg = str(b)
        lines.append(f'{op} x{rd},x{src},{arg}')
        if rd:
            regs[rd] = expected(op, regs[src], b)
        lines.extend(check(f'x{rd}', regs[rd], index))
        last = rd
    name = f'dv-{seed:02}'
    build(name, lines, 256)
    names.append(name)
if set(coverage) != set(definitions):
    raise RuntimeError(coverage)
(out / 'dv.txt').write_text('\n'.join(names) + '\n')
print(coverage)
