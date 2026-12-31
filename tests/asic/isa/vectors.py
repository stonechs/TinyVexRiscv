"""Replay ACT4 register vectors in small bare-metal chunks, without the Sail harness."""
from collections import Counter
from pathlib import Path
import re
from build_tests import compile_case, out

rr = 'add sub and or xor slt sltu sll srl sra mul mulh mulhsu mulhu'.split()
ri = 'addi andi ori xori slti sltiu slli srli srai'.split()
mask = 0xffffffff


def signed(v):
    return (v ^ 0x80000000) - 0x80000000


def expected(op, a, b):
    b &= mask
    sa, sb = signed(a), signed(b)
    if op in ri:
        op = op[:-1] if op != 'sltiu' else 'sltu'
    return int({'add': a+b, 'sub': a-b, 'and': a&b, 'or': a|b, 'xor': a^b,
                'slt': sa<sb, 'sltu': a<b, 'sll': a << (b & 31),
                'srl': a >> (b & 31), 'sra': sa >> (b & 31), 'mul': a*b,
                'mulh': (sa*sb) >> 32, 'mulhu': (a*b) >> 32,
                'mulhsu': (sa*b) >> 32, 'lui': b << 12, 'auipc': b << 12}[op]) & mask


def check(rd, value, index, pc=False):
    tmp = 'x31' if rd != 'x31' else 'x30'
    if pc and rd != 'x0':
        expr = f'probe{index}+{signed(value)}'
        load = [f'lui {tmp},%hi({expr})', f'addi {tmp},{tmp},%lo({expr})']
    else:
        load = [f'li {tmp}, {value if rd != "x0" else 0}']
    return load + [f'beq {rd},{tmp},1f', f'li gp,{index}', 'j failed', '1:']


def build(name, lines, count):
    code = ['#include "riscv_test.h"', 'RVTEST_CODE_BEGIN', *lines,
            f'li gp,{count}', 'RVTEST_PASS', 'failed: RVTEST_FAIL', 'RVTEST_CODE_END']
    src = out / (name + '.S')
    src.write_text('\n'.join(code) + '\n')
    compile_case(src, name)


def source_cases(op):
    ext = 'Zmmul' if op.startswith('mul') else 'I'
    path = Path('third_party/riscv-arch-test/tests/rv32i') / ext / f'{ext}-{op}-00.S'
    text = path.read_text(encoding='utf8')
    data = iter(re.findall(r'^\.word\s+(0x\w+)', text.split('RVTEST_DATA_BEGIN')[1], re.M))
    loads = []
    count = 0
    for line in text.splitlines():
        if 'RVTEST_TESTDATA_LOAD_INT(' in line:
            reg = re.search(r', (x\d+)\)', line)[1]
            val = int(next(data), 16)
            if val != int(line.split(' = ')[-1], 0):
                raise ValueError(line)
            loads.append((reg, val))
        if '# perform operation' in line:
            insn = line.split('#')[0].strip()
            mnemonic, operands = insn.split(None, 1)
            rd, *src = re.split(r',\s*', operands)
            if mnemonic != op or [r for r, v in loads] != [r for r in src if r.startswith('x')]:
                raise ValueError((op, loads, insn))
            regs = dict(loads)
            regs['x0'] = 0
            a = regs[src[0]] if len(src) > 1 else 0
            b = regs[src[-1]] if op in rr else int(src[-1], 0)
            yield loads, insn, rd, expected(op, a, b), op == 'auipc'
            loads = []
            count += 1
    if loads or not count or count != text.count('RVTEST_SIGUPD('):
        raise ValueError((op, count, text.count('RVTEST_SIGUPD(')))


if __name__ == '__main__':
    cases = [case for op in rr + ri + ['lui', 'auipc'] for case in source_cases(op)]
    print(Counter(c[1].split()[0] for c in cases), flush=True)
    names = []
    for base in range(0, len(cases), 175):
        chunk = cases[base:base+175]
        lines = []
        for i, (loads, insn, rd, value, pc) in enumerate(chunk, 1):
            lines.extend(f'li {reg},{v}' for reg, v in loads)
            lines.extend([f'probe{i}:', insn, *check(rd, value, i, pc)])
        name = f'act-{base:05}'
        build(name, lines, len(chunk))
        names.append(name)
    (out / 'act.txt').write_text('\n'.join(names) + '\n')
    print(len(cases), 'vectors in', len(names), 'images')
