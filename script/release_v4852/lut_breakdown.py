"""Attribute LUTs in the two specific Gowin netlists by primitive name and connectivity."""
from pathlib import Path
from collections import Counter
import hashlib, re, csv
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
# SpinalHDL numbers the explicit LUTs in elaboration order. Check the
# truth tables and both RTL hashes before interpreting the instance indices.
TABLES = [(20,'CACA','Fetch base'), (21,'EC80','Fetch low'), (22,'9696','Fetch low'),
          (23,'E8E8','Fetch low'), (25,'CACA','Fetch low'), (27,'CA00','Load'),
          (59,'8E6A','ALU logic'), (64,'00CA','Source operands'), (70,'F888','Source operands'),
          (91,'F0CA','Source operands'), (93,'8421','Hazard tags'), (106,'CACA','RS1 bypass'),
          (125,'CA00','RS1 bypass'), (127,'8421','Hazard tags'), (159,'CACA','RS2 bypass'),
          (165,'8421','RAS compare'), (196,'88F0','DSP factor')]
HASHES = {'4851':'057f053ec13278dad6ff359d65ec0eca9f9a3d6e4eeff899fc2f08591e458819',
          '4852':'6d420f496b8a9f69bcc51ac07bd09e08299b56ee2e3800572d6092b0b29e7c49'}


def group(path, init, sinks):
    name = path.split('/')[-1]
    if path.startswith('murax/system_cpu/execute_AreaMul_unit/'):
        if name.startswith('gowinLut'): return 'DSP word and fill'
        if name.startswith('a_'): return 'DSP CSR merge'
        return 'DSP other'
    if path.startswith('murax/system_cpu/'):
        m = re.fullmatch(r'gowinLut(?:_(\d+))?', name)
        if m:
            i = int(m[1] or 0)
            _, expected, label = next(t for t in TABLES if i < t[0])
            assert init[path] == expected, (path, init[path], expected)
            return label
        if name.startswith(('memory_AreaDBus_', 'memory_FILL', 'gowinLut_25_I3',
                            'gowinLut_26_I3','wideMux_38_S0')): return 'Load'
        if name.startswith('system_cpu_dBus_cmd_payload_data'): return 'Store'
        if name.startswith(('AreaFetch_', '_zz_AreaFetch_', 'when_Fetcher_', '_zz_I0_2_', 'execute_AreaBranch_')): return 'Fetch and branch control'
        if name.startswith(('AreaCsr_', '_zz_AreaCsr_')): return 'CSR named'
        if name.startswith(('AreaRegFile_', 'lastStageRegFileWrite_')): return 'RF ports'
        if name.startswith('memHit'): return 'Hazard tags'
        if name.startswith(('execute_AreaSrc_', '_zz_execute_AreaSrc_', 'wideMux_54_S0', 'wideMux_78_S0')): return 'Source operands'
        if name.startswith('execute_AreaMul_'): return 'DSP controls'
        if name.startswith(('execute_AreaAlu_', 'execute_USE_LOGIC','AreaPipeline_sub','addSubBit_')): return 'ALU control'
        return 'Decode and other shared'
    if path.startswith('murax/'):
        if path.count('/') > 1: return path.split('/')[1]
        if name.startswith(('gowinLut','system_readWord','system_tickRead')): return 'Read response'
        if name.startswith('system_ramBus_cmd_payload_address'): return 'RAM address'
        if name.startswith('system_ramBus_cmd_payload_mask'): return 'RAM byte enables'
        if name.startswith('resetCtrl'): return 'Reset'
        return 'SoC other'
    if path.startswith('loader/'):
        if 'ram_controller/' in path:
            if any('word_address' in x for x in sinks): return 'Loader address D'
            return 'Loader RAM other'
        if any('scan_shift_user1_' in x for x in sinks): return 'USER1 scan D'
        if any('scan_shift_user2_' in x for x in sinks): return 'USER2 scan D'
        return 'Loader other'
    return 'Board'


def extract(version):
    d = ROOT / f'build/v{version}_soc'
    assert hashlib.sha256((d/'MuraxJtag.v').read_bytes()).hexdigest() == HASHES[version]
    vo = (d/'impl/pnr/MuraxV4.vo').read_text()
    cells = re.findall(r'^(LUT[1-4]|INV|DFF\w*)\s+\\?(\S+)\s+\((.*?)\);', vo, re.M | re.S)
    init = dict(re.findall(r"defparam \\?(\S+) +\.INIT=16'h(\w+)",vo))
    sinks = {}
    for kind, path, body in cells:
        if kind.startswith('DFF'):
            net = re.search(r'\.D\((.*?)\)',body)
            if net: sinks.setdefault(net[1].strip(),[]).append(path)
    counts = Counter()
    for kind, path, body in cells:
        if kind.startswith('DFF'): continue
        out = re.search(r'\.(?:F|O)\((.*?)\)',body)
        net = out[1].strip() if out else ''
        label = group(path, init, sinks.get(net,[]))
        mod = 'CPU' if path.startswith('murax/system_cpu/') else 'Murax' if path.startswith('murax/') else 'JTAG' if path.startswith('loader/') else 'Top'
        counts[mod,label] += 1
    xml = ET.parse(d/'impl/gwsynthesis/MuraxV4_syn_rsc.xml').getroot()
    for name, e in [('CPU',xml.find(".//SubModule[@name='system_cpu']")),('JTAG',xml.find(".//SubModule[@name='loader']"))]:
        assert sum(n for (m,_),n in counts.items() if m==name)==int(e.get('T_Lut').split('(')[0])
    assert sum(counts.values()) == int(xml.get('T_Lut').split('(')[0])
    return counts


if __name__ == '__main__':
    old, new = map(extract,HASHES)
    with (ROOT/'docs/v4_reports/lut_v4852.csv').open('w', newline='', encoding='utf8') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(['module','group','V4.8.51','V4.8.52','delta'])
        for k in sorted(old.keys() | new.keys()):
            w.writerow([*k, old[k], new[k], new[k]-old[k]])
