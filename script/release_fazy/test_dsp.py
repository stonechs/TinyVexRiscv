"""Check either DSP writeback configuration using generated RTL."""
import argparse
from pathlib import Path
import subprocess
import sys

root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root / 'script'))
from release_v4820.test import env, ide, suite

parser = argparse.ArgumentParser()
parser.add_argument('--rtl', type=Path)
parser.add_argument('--version', choices=('5.0.12', '5.0.13', '5.0.14', '5.0.15', '5.0.16', '5.0.17', '5.0.18', '5.0.19', '5.0.20', '5.0.21', '5.0.22', '5.0.23', '5.0.24', '5.0.25', '5.0.26', '5.0.27', '5.0.28', '5.0.29', '5.0.30', '5.0.31', '5.0.32', '5.0.33', '5.0.34', '5.0.35', '5.0.36', '7.1.0', '7.1.1', '7.1.2', '7.1.3', '7.1.4', '7.1.5', '7.1.6', '7.1.7', '7.1.8', '7.1.9', '7.1.10','7.1.11','7.1.12','7.1.13','7.1.14','7.1.15','7.1.16','7.1.17','7.1.18'), default='7.1.18')
parser.add_argument('--dsp-output-reg', type=int, choices=(0, 1), default=1)
parser.add_argument('--bounds-check', type=int, choices=(0, 1))
parser.add_argument('--interrupt-enable', type=int, choices=(0, 1))
parser.add_argument('--timer-bits', type=int, choices=(20, 24, 32), default=32)
parser.add_argument('--explicit-mux2', type=int, choices=(0, 1), default=1)
args = parser.parse_args()
build_number = args.version.replace('.', '')
# Keep Fazy arithmetic coverage but use Atto's non-overlapping pipeline.
atto_serial = args.version in ('7.1.1', '7.1.2', '7.1.3', '7.1.4', '7.1.5', '7.1.6', '7.1.7', '7.1.8', '7.1.9', '7.1.10','7.1.11','7.1.12','7.1.13','7.1.14','7.1.15','7.1.16','7.1.17','7.1.18')
if args.version in ('7.1.0', '7.1.1', '7.1.2', '7.1.3', '7.1.4', '7.1.5', '7.1.6', '7.1.7', '7.1.8', '7.1.9', '7.1.10','7.1.11','7.1.12','7.1.13','7.1.14','7.1.15','7.1.16','7.1.17','7.1.18'):
    args.version = '5.0.36'
version = args.version.replace('.', '')
# V5.0.31 restores the pipelined RAW interlock and V5.0.29 test profile.
shared_loader = args.version in ('5.0.33', '5.0.34', '5.0.35', '5.0.36')
dual_mac = args.version == '5.0.32' or shared_loader
pipelined_load = args.version == '5.0.31' or dual_mac
if pipelined_load:
    args.version = '5.0.29'
if args.timer_bits != 32 and args.version not in ('5.0.27', '5.0.28', '5.0.29', '5.0.30'):
    parser.error('TimerBits is configurable from V5.0.27')
irq = args.interrupt_enable if args.interrupt_enable is not None else int(args.version == '5.0.24')
if args.version not in ('5.0.25', '5.0.26', '5.0.27', '5.0.28', '5.0.29', '5.0.30') and irq != int(args.version == '5.0.24'):
    parser.error('InterruptEnable is configurable from V5.0.25')
bounds = args.bounds_check if args.bounds_check is not None else int(args.version not in ('5.0.20', '5.0.21', '5.0.22', '5.0.23', '5.0.24', '5.0.25', '5.0.26', '5.0.27', '5.0.28', '5.0.29', '5.0.30'))
if args.version not in ('5.0.20', '5.0.21', '5.0.22', '5.0.23', '5.0.24', '5.0.25', '5.0.26', '5.0.27', '5.0.28', '5.0.29', '5.0.30') and not bounds:
    parser.error('BoundsCheck is available from V5.0.20')
mode = args.dsp_output_reg
parser_default = 0 if args.version in ('5.0.16', '5.0.17', '5.0.18', '5.0.19', '5.0.20', '5.0.21', '5.0.22', '5.0.23', '5.0.24', '5.0.25', '5.0.26', '5.0.27', '5.0.28', '5.0.29', '5.0.30') else 3
suffix = '' if mode else '_ext'
if parser_default != 3:
    suffix += f'_socdsp{parser_default}'
if irq and args.version in ('5.0.25', '5.0.26', '5.0.27', '5.0.28', '5.0.29', '5.0.30'):
    suffix += '_irq'
if args.timer_bits != 32:
    suffix += f'_t{args.timer_bits}'
if bounds and args.version in ('5.0.20', '5.0.21', '5.0.22', '5.0.23', '5.0.24', '5.0.25', '5.0.26', '5.0.27', '5.0.28', '5.0.29', '5.0.30'):
    suffix += '_bounds'
if not args.explicit_mux2:
    suffix += '_nomux2'
build = f'v{build_number}{suffix}_soc'
rtl = (args.rtl or root / 'build' / build / 'MuraxJtag.v').resolve()
out = rtl.parent / 'dsp_test' if args.rtl else root / 'build' / (build + '_dsp_test')
out.mkdir(parents=True, exist_ok=True)
held_iram = atto_serial and mode and (not irq or build_number in ('7115', '7116','7117','7118'))
# Allow an explicitly supplied buffered IRQ reference for comparisons.
if args.rtl and irq and 'exPcParity' in rtl.read_text():
    held_iram = False
if shared_loader:
    source = rtl.read_text()
    if version in ('5034', '5035', '5036'):
        # Reject a stale build before selecting the test cases from its ports.
        shared = bool(mode and (not irq or version == '5036'))
        if atto_serial and ('serialStall' not in source or 'rawStall' in source or 'encodedMemTag' in source):
            parser.error(f'{rtl} does not match the Atto serial pipeline')
        direct = all(x in source for x in ('assign FazyPipeline_di = decode_INSTRUCTION;',
                    'assign execute_INSTRUCTION = FazyPipeline_di;',
                    'assign memory_INSTRUCTION = FazyPipeline_di;'))
        if held_iram and ('exPcParity' in source or not direct or 'SAVED_WORD' in source):
            parser.error(f'{rtl} does not use the held instruction port')
        signals = ('gatedUpper', 'encodedAddend')
        signals += ('heldPc', 'loadPending' if 'loadPending' in source else 'memLoad') if held_iram else (
            'exPcParity', 'savedImm' if atto_serial else 'encodedMemTag')
        for signal in signals:
            if (signal in source) != shared:
                parser.error(f'{rtl} does not match the V5.0.{version[2:]} datapath ({signal})')
    for primitive in ('MUX2_LUT5', 'MUX2_LUT6'):
        # The external writeback path uses only level 5.
        expected = bool(args.explicit_mux2 and (mode or primitive == 'MUX2_LUT5'))
        if (primitive in source) != expected:
            parser.error(f'{rtl} does not match --explicit-mux2 {args.explicit_mux2} for {primitive}')
defines = ['-DFAZY_RF_PORTS'] + (['-DFAZY_DSP_REG'] if mode else [])
if args.version in ('5.0.21', '5.0.22', '5.0.23', '5.0.24', '5.0.25', '5.0.26', '5.0.27', '5.0.28', '5.0.29', '5.0.30') and mode:
    defines.append('-DFAZY_STORE_FACTOR')
if not bounds:
    defines.append('-DFAZY_NO_BOUNDS')
if args.version not in ('5.0.17', '5.0.18', '5.0.19', '5.0.20', '5.0.21', '5.0.22', '5.0.23', '5.0.24', '5.0.25', '5.0.26', '5.0.27', '5.0.28', '5.0.29', '5.0.30'):
    defines.append('-DFAZY_PRE_5017')
if atto_serial:
    defines.append('-DATTO_SERIAL')
    if held_iram:
        defines.append('-DATTO_HELD_IRAM')
        if 'loadPending' in source:
            defines.append('-DATTO_SHARED_LOAD')
        if 'writeLow' in source:
            defines.append('-DATTO_DECODE_LOW')
            if 'writeLow ? lower_DOUT' in source:
                defines.append('-DATTO_SHARED_LOW')
    if mode:
        if held_iram:
            if 'savedImm' in source or 'preload' in source:
                raise RuntimeError("Partial DSP preload interface")
            defines.append('-DATTO_ZERO_PRELOAD')
        else:
            defines.append('-DATTO_PRELOAD')
serial = args.version == '5.0.30'
if serial:
    defines.append('-DFAZY_MEM_ALU')
    if irq:
        defines.append('-DFAZY_IRQ')
    if mode:
        defines.append('-DFAZY_DUAL18')
cases = [
    ('fetch_offset_tb', 'area_fetch/fetch_offset_tb.v'),
    ('serial_interlock_tb', 'fazy/serial_interlock_tb.v') if serial or atto_serial else
    ('raw_interlock_tb', 'area_datapath/raw_interlock_tb.v'),
    ('ex_writeback_tb', 'area_datapath/ex_writeback_tb.v'),
    ('dsp_lane_tb', 'area_datapath/dsp_lane_tb.v'),
    ('branch_alu_tb', 'area_fetch/branch_alu_tb.v'),
    ('upper_src_tb', 'area_datapath/upper_src_tb.v'),
]
if args.version in ('5.0.14', '5.0.15', '5.0.16', '5.0.17', '5.0.18', '5.0.19', '5.0.20', '5.0.21', '5.0.22', '5.0.23', '5.0.24', '5.0.25', '5.0.26', '5.0.27', '5.0.28', '5.0.29', '5.0.30'):
    cases.extend([('loader_bus_tb', 'fazy/loader_bus_tb.v'),
                  ('timer_bus_tb', 'fazy/timer_bus_tb.v')])
if args.version in ('5.0.21', '5.0.22', '5.0.23', '5.0.24', '5.0.25', '5.0.26', '5.0.27', '5.0.28', '5.0.29', '5.0.30'):
    cases.append(('store_regression', 'fazy/v5021_store_tb.v'))
if args.version in ('5.0.22', '5.0.23', '5.0.24', '5.0.25', '5.0.26', '5.0.27', '5.0.28', '5.0.29', '5.0.30'):
    cases.append(('write_valid_tb', 'fazy/v5022_write_valid_tb.v'))
if args.version == '5.0.24':
    cases.append(('irq_tb', 'fazy/v5024_irq_tb.v'))
if args.version in ('5.0.25', '5.0.26', '5.0.27', '5.0.28', '5.0.29', '5.0.30') and irq:
    cases.append(('irq_tb', 'fazy/v5025_irq_tb.v'))
if args.version in ('5.0.27', '5.0.28', '5.0.29', '5.0.30'):
    defines += ['-DFAZY_5027', '-DFAZY_5023', f'-DTIMER_BITS={args.timer_bits}']
    cases += [('timer_rollover_tb', 'fazy/v5018_timer_rollover_tb.v'),
              ('read_response_tb', 'interconnect/read_response_tb.v')]
if args.version in ('5.0.28', '5.0.29', '5.0.30'):
    defines.append('-DFAZY_5028')
    cases.append(('rf_address_tb', 'fazy/v5028_rf_address_tb.v'))
if args.version in ('5.0.29', '5.0.30') and mode:
    cases.append(('factor_lane_tb', 'fazy/v5029_factor_lane_tb.v'))
if pipelined_load:
    if irq:
        defines.append('-DFAZY_IRQ')
    cases.append(('load_sign_tb', 'fazy/load_sign_tb.v'))
if serial:
    cases.extend([('load_sign_tb', 'fazy/load_sign_tb.v'),
                  ('mem_redirect_tb', 'fazy/mem_redirect_tb.v')])
if mode:
    cases.append(('dsp_tb', 'fazy/dual18_tb.v' if serial else 'area_datapath/dsp_registered_tb.v'))
if shared_loader:
    cases.append(('address_select_tb', 'fazy/v5030_address_select_tb.v'))
    if 'addend' in source:
        defines.append('-DFAZY_DSP_ADD')
    if 'gatedUpper' in source:
        defines.append('-DFAZY_GATED_UPPER')
    if 'exPcParity' in source or held_iram:
        cases.append(('ff_pc_tb', 'fazy/ff_pc_tb.v'))
    if 'encodedMemTag' in source:
        defines.append('-DFAZY_RD_ZERO')
    if 'encodedAddend' in source:
        defines.append('-DFAZY_ENCODED_MAC')
        cases.extend([('encoded_rf_tb', 'fazy/encoded_rf_tb.v'),
                      ('shared_add_tb', 'fazy/shared_add_tb.v')])
if irq and version == '5036':
    cases.extend([('irq_reset_tb', 'fazy/v5027_irq_reset_tb.v'),
                  ('irq_target_tb', 'fazy/held_irq_target_tb.v' if held_iram else 'fazy/irq_target_tb.v')])
    if build_number in ('7115', '7116','7117','7118'):
        cases.append(('atto_irq_soc_tb', 'fazy/atto_irq_soc_tb.v'))
if dual_mac and mode:
    cases.append(('quad18_edges_tb', 'fazy/quad18_edges_tb.v'))
if 'module CompactPmbGpio' in source and not bounds:
    cases.append(('pmb_cpu_tb', 'fazy/pmb_cpu_tb.v'))
    if held_iram and args.explicit_mux2:
        cases.append(('iram_valid_tb', 'fazy/iram_valid_tb.v'))
    cases.append(('bounds_decode_tb', 'fazy/v5020_bounds_decode_tb.v'))
for top, source in cases:
    # Atto uses serialStall. Fetch stalls also exercise IRQ during EX redirects.
    extra = ['-DFAZY_MEM_ALU', '-DFETCH_STALL'] if atto_serial and top == 'irq_tb' else []
    image = out / (top + '.vvp')
    subprocess.run([
        str(suite / 'bin/iverilog.exe'), '-g2012', '-DSYNTHESIS', *defines, *extra, '-s', top,
        '-o', str(image), str(rtl), str(ide / 'simlib/gw1n/prim_sim.v'),
        str(root / 'tests' / source),
    ], cwd=out, env=env, check=True)
    # The CPU reads its register file initialization image relative to cwd.
    subprocess.run([str(suite / 'bin/vvp.exe'), str(image)], cwd=rtl.parent, env=env, check=True)
print(f'PASS {len(cases)} directed testbenches')
