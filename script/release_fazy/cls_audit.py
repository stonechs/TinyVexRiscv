"""Audit default Fazy SoC placements from Gowin 1.9.11.03 Education.

Usage: python script/release_fazy/cls_audit.py build/v5037_socdsp0_soc build/v5038_socdsp0_soc
CPU_CLS counts each visible site containing any CPU cell once, including shared
sites. Only SoC_CLS is a vendor report total. Leave unattributed sites in gap.
CPU_sum and SoC_sum are unweighted counts of LUT4 + MUX2_LUT5/6 + ALU
instances from the placed netlist. CPU_all and SoC_all also count LUT1-3.
PC_pairs counts matching PC ALU and FF bits in the same half of a CLS.
"""
from collections import Counter, defaultdict
from pathlib import Path
import re
import struct
import sys
import xml.etree.ElementTree as ET

# The placed simulation netlist omits the physical location. Match its cell
# order against the companion .db, then check names and locations against STA.
TYPES = dict(IBUF=115, OBUF=116, LUT4=24, LUT3=23, LUT2=22, LUT1=21,
             DFFC=52, DFFR=62, PLLVR=198, GW_JTAG=174, DFFRE=64, DFFSE=68,
             DFFS=66, DFF=50, MUX2_LUT5=33, MUX2_LUT6=34, DFFCE=54,
             DFFE=56, SDPB=199, ALU=106, MULTALU36X18=44, SP=88)
CPU = 'murax/system_cpu/'


def audit(folder):
    p = folder / 'impl/pnr'
    db = (p/'MuraxV4.db').read_bytes()
    vo = (p/'MuraxV4.vo').read_text()
    cells = [(k, n) for k, n in re.findall(r'^(\w+)\s+\\?(\S+)\s*\(', vo, re.M)
             if k not in ('module', 'GND', 'VCC', 'INV', 'GSR')]
    if len(cells) != struct.unpack_from('<I', db)[0]:
        raise ValueError('placement/netlist size mismatch')
    # This binary layout is tool-version specific. Each row starts with
    # placement index and netlist ID, then type, row, column and slot.
    sites = defaultdict(set)
    lut_counts = Counter()
    cpu_mux_sites = set()
    dsp = set()
    loc = {}
    pc_slots = {}
    for i, (kind, name) in enumerate(cells):
        idx, _, typ, row, col, slot, _ = struct.unpack_from('<IIHHHHI', db, 16 + 20*i)
        if i != idx or typ != TYPES[kind]:
            raise ValueError((i, name, kind, idx, typ))
        if name.startswith(CPU) and (kind == 'ALU' or kind.startswith('DFF')):
            pc_slots[name[len(CPU):]] = row, col, slot
        if kind == 'MULTALU36X18':
            dsp.add((row, col, slot))
        if kind.startswith(('LUT', 'MUX2_', 'DFF', 'ALU')):
            # Two adjacent LUT/FF slots share one CLS. A LUT5 mux uses
            # their even slot, and the LUT6 mux sits over a LUT5 pair.
            loc[name] = row, col, slot // 2
            if kind.startswith('LUT'):
                lut_counts[loc[name]] += 1
            if kind == 'MUX2_LUT5' and name.startswith(CPU):
                cpu_mux_sites.add(loc[name])
            sites[loc[name]].add(name.startswith(CPU))
    if not any(True in owners for owners in sites.values()):
        raise ValueError('CPU hierarchy missing')
    if len(dsp) != 2 or len({(r, c) for r, c, _ in dsp}) != 1:
        raise ValueError('Expected both DSP macros in one block')
    sta = (p/'MuraxV4_tr_content.html').read_text()
    checked = set()
    for r, c, s, pin in re.findall(r'<td>R(\d+)C(\d+)\[(\d+)\][^<]*</td>\s*<td[^>]*>([^<]+)</td>', sta):
        name = pin.rsplit('/', 1)[0]
        if name in loc:
            if loc[name] != (int(r), int(c), int(s)):
                raise ValueError((name, loc[name], r, c, s))
            checked.add(name)
    if not checked:
        raise ValueError('No matching STA locations')

    def logic_sum(counts):
        return sum(counts[k] for k in ('LUT4', 'MUX2_LUT5', 'MUX2_LUT6', 'ALU'))

    def all_sum(counts):
        return logic_sum(counts) + sum(counts[k] for k in ('LUT1', 'LUT2', 'LUT3'))

    count = Counter(k for k, n in cells if n.startswith(CPU))
    board = Counter(k for k, _ in cells)
    xml = ET.parse(p/'../gwsynthesis/MuraxV4_syn_rsc.xml').find(".//SubModule[@name='system_cpu']")
    report = (p/'MuraxV4.rpt.txt').read_text()
    total = int(re.search(r'CLS\s+\| (\d+)/', report)[1])
    freq = re.search(r'sys_clk</td>\s*<td>27.000\(MHz\)</td>\s*<td[^>]*>([\d.]+)', sta)[1]
    if total < len(sites):
        raise ValueError('More visible sites than the PNR total')
    shared = sum(len(x) == 2 for x in sites.values())
    exclusive = sum(x == {True} for x in sites.values())
    paired = sum(lut_counts[site] == 2 for site in cpu_mux_sites)
    pc_pairs = 0
    for bit in range(2, 13):
        alu = 'addSubBit' if bit == 2 else f'addSubBit_{bit - 2}'
        ff = f'FazyFetch_fetchPc_pcReg_{bit}_s0'
        if alu in pc_slots and pc_slots[alu] == pc_slots.get(ff):
            pc_pairs += 1
    return [exclusive + shared, logic_sum(count), total, logic_sum(board),
            all_sum(count), all_sum(board), exclusive, shared, len(sites), total - len(sites), len(checked),
            *[int(xml.get(k).split('(')[0]) for k in ['T_Lut', 'T_Register', 'T_Alu']],
            count['LUT4'], count['MUX2_LUT5'], count['MUX2_LUT6'], paired,
            re.search(r'\((\d+) LUT,', report)[1], freq, pc_pairs]


if __name__ == '__main__':
    if len(sys.argv) == 1:
        sys.exit(__doc__)
    print('build CPU_CLS CPU_sum SoC_CLS SoC_sum CPU_all SoC_all exclusive shared visible gap checked '
          'CPU_LUT FF ALU LUT4 MUX5 MUX6 paired_MUX5 SoC_LUT Fmax PC_pairs')
    for arg in sys.argv[1:]:
        print(Path(arg).name, *audit(Path(arg)))
