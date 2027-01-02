"""Prove and specialize the PC13 RVC + IRQ return detector on a board copy."""
import shutil
import re
import subprocess

from rvc_care import env
from state6_timing import require

OLD = "(decode_INSTRUCTION == 32'h30200073)"
NEW = ("(FazyFetch_base[1] ? (iBus_rsp_payload_inst == 32'h00733020) : "
       "(iBus_rsp_payload_inst == 32'h30200073))")


def specialize(src, proof):
    rtl = (src / 'MuraxJtag.v').read_text()
    require(rtl.count(OLD) == 1 and 'assign irqLeave = ((_zz_irqTake && irqActive) && '+OLD+');' in rtl,
            'Expected the PC13 IRQ return predicate')
    cpu, = re.findall(r'(?ms)^module VexRiscv \(.*?^endmodule\b', rtl)
    require(OLD in cpu and 'FazyFetch_base[1]' in cpu, 'Expected an RVC CPU')
    # Cut the PC register, not the instruction response. The original expansion
    # network stays in the SAT cone, including all compressed input patterns.
    proof.mkdir(parents=True, exist_ok=False)
    for image in src.glob('*.bin'):
        shutil.copyfile(image, proof / image.name)
    compare = f'wire mismatch = {OLD} ^ {NEW};\nendmodule'
    (proof/'cpu.v').write_text(cpu.removesuffix('endmodule') + compare)
    (proof/'compare.ys').write_text("""read_verilog cpu.v
hierarchy -top VexRiscv
proc
expose -input VexRiscv/FazyFetch_base
expose VexRiscv/mismatch
opt
select -module VexRiscv
select -set cone w:mismatch %ci*
sat -prove mismatch 0 -verify @cone
""")
    with (proof/'compare.log').open('w') as log:
        subprocess.run(['yosys','-s','compare.ys'], cwd=proof, env=env(), check=True,
                       stdout=log, stderr=subprocess.STDOUT)
    require('SAT proof finished - no model found: SUCCESS!' in (proof/'compare.log').read_text(),
            'Missing MRET equivalence proof')
    return rtl.replace(OLD, NEW)
