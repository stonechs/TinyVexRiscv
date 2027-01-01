"""Replay ACT4 Zca operands and local control-flow probes in both halfword slots."""
from collections import Counter
from pathlib import Path
import re
import subprocess

from build_tests import compile_case, out, prefix
from vectors import check, expected

root = Path('third_party/riscv-arch-test/tests/rv32i/Zca')
arith = 'add addi addi16sp addi4spn and andi li lui mv or slli srai srli sub xor'.split()


def data_cases(op):
    text = (root/f'Zca-c.{op}-00.S').read_text(encoding='utf8')
    body, data = text.split('RVTEST_DATA_BEGIN', 1)
    words = iter(int(w, 16) for w in re.findall(r'^\.word\s+(0x\w+)', data, re.M))
    loads = []
    count = 0
    for line in body.splitlines():
        if 'RVTEST_TESTDATA_LOAD_INT(' in line:
            reg = re.search(r', (x\d+)\)', line)[1]
            value = next(words)
            if int(line.split(' = ')[-1], 0) != value:
                raise ValueError(line)
            loads.append((reg, value))
        if not line.strip().startswith(f'c.{op} '):
            continue
        count += 1
        insn = line.split('#')[0].strip()
        rd, *src = re.split(r',\s*', insn.split(None, 1)[1])
        if op in arith:
            regs = dict(loads)
            regs['x0'] = 0
            left = regs['x2' if op == 'addi4spn' else rd]
            right = regs[src[-1]] if src[-1].startswith('x') else int(src[-1], 0)
            if op in ('li','mv'):
                result = right & 0xffffffff
            else:
                result = expected('addi' if op.startswith('addi') else op, left, right)
            before = [f'li {r},{v}' for r, v in loads]
            yield op, before, insn, [], rd, result
        else:
            # Remap only the backing word to DMEM. Preserve rs1, rd/rs2,
            # offsets, aliasing, canary values and the upstream load data.
            match = re.fullmatch(r'(\d+)\((x\d+|sp)\)', src[0])
            offset = int(match[1])
            base = 'x2' if match[2] == 'sp' else match[2]
            addr = 0x2200 - offset
            if op.startswith('lw'):
                initial = next(words)
                before = [f'li x30,{initial}', 'li x31,0x2200', 'sw x30,0(x31)', f'li {base},{addr}']
                yield op, before, insn, [], rd, initial
            else:
                (source, value), (_, canary) = loads
                if source != rd:
                    raise ValueError(line)
                result = 0 if rd == 'x0' else addr if rd == base else value
                before = [f'li x30,{canary}', 'li x31,0x2200', 'sw x30,0(x31)',
                          f'li {rd},{value}', f'li {base},{addr}']
                yield op, before, insn, ['li x31,0x2200', 'lw x30,0(x31)'], 'x30', result
        loads = []
    if loads or next(words, None) is not None or count != body.count('RVTEST_SIGUPD(') or not count:
        raise ValueError((op, count))


def branches():
    for op in ('beqz','bnez'):
        for reg in range(8,16):
            for val in (0,-1):
                taken = (val == 0) == (op == 'beqz')
                yield op, [f'li x{reg},{val}', 'li x30,1'], f'c.{op} x{reg},2f', [
                    'li x30,0','2:'], 'x30', int(taken)
    for op in ('j','jal','jr','jalr'):
        indirect = op.endswith('r')
        for reg in (range(1,32) if indirect else [None]):
            before = [f'la x{reg},2f', f'ori x{reg},x{reg},1'] if indirect else []
            insn = f'c.{op}' + (f' x{reg}' if indirect else ' 2f')
            after = ['3: j failed', '2:']
            if op in ('jal','jalr'):
                after += ['la x30,3b','bne x1,x30,failed']
            yield op, before, insn, after, 'x0', 0
    yield 'nop', ['li x30,-1'], 'c.nop', [], 'x30', 0xffffffff


def generate():
    cases = [case for op in arith+['lw','lwsp','sw','swsp'] for case in data_cases(op)]
    print('ACT4 data', Counter(r[0] for r in cases), len(cases), flush=True)
    cases.extend(branches())
    names = []
    for slot in (0,2):
        for start in range(0,len(cases),105):
            chunk = cases[start:start+105]
            name = f'zca-{slot}-{start:04}'
            code = ['#include "riscv_test.h"', 'RVTEST_CODE_BEGIN', '.option norelax']
            for i, (op, before, insn, after, rd, value) in enumerate(chunk,1):
                code.extend(['.option norvc', f'li gp,{i}', *before, '.option rvc', '.balign 4'])
                if slot:
                    code.append('c.nop')
                code.extend([f'probe{i}:', insn, '.option norvc', *after, *check(rd,value,i)])
            code.extend([f'li gp,{len(chunk)}','RVTEST_PASS','failed: RVTEST_FAIL','RVTEST_CODE_END'])
            src = out/(name+'.S')
            src.write_text('\n'.join(code)+'\n')
            compile_case(src,name,compressed=True)
            listing = subprocess.check_output([prefix+'objdump','-d','-M','no-aliases,numeric',
                                               src.with_suffix('.elf')], text=True)
            probes = re.findall(r'<probe(\d+)>:\s+([0-9a-f]+):\s+([0-9a-f]+)\s+(\S+)',listing)
            if len(probes) != len(chunk):
                raise ValueError((name,len(probes),len(chunk)))
            for i, (label, pc, bits, mnemonic) in enumerate(probes,1):
                if bits == '0001':  # no-aliases prints C.NOP as C.ADDI x0,0
                    mnemonic = 'c.nop'
                if (int(label)!=i or int(pc,16)%4!=slot or len(bits)!=4 or
                        mnemonic != 'c.'+chunk[i-1][0]):
                    raise ValueError((name,i,label,pc,bits,mnemonic,chunk[i-1]))
            names.append(name)
    (out/'zca.txt').write_text('\n'.join(names)+'\n')
    print('Zca',len(names),'images,',len(cases),'cases in each halfword slot')


if __name__ == '__main__':
    generate()
