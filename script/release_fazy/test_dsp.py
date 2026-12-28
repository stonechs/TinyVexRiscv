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
parser.add_argument('--version', choices=('5.0.12', '5.0.13', '5.0.14', '5.0.15', '5.0.16', '5.0.17', '5.0.18', '5.0.19', '5.0.20', '5.0.21', '5.0.22', '5.0.23', '5.0.24', '5.0.25', '5.0.26', '5.0.27', '5.0.28', '5.0.29', '5.0.30', '7.0.0', '7.0.1', '7.0.2', '7.0.3', '7.0.4', '7.0.5', '7.0.6', '7.0.7', '7.0.8', '7.0.9', '7.0.10', '7.0.11', '7.0.12', '7.0.13'), default='7.0.13')
parser.add_argument('--dsp-output-reg', type=int, choices=(0, 1), default=1)
parser.add_argument('--wide-mux-mode', type=int, choices=(0, 1, 2), default=2)
parser.add_argument('--bounds-check', type=int, choices=(0, 1))
parser.add_argument('--interrupt-enable', type=int, choices=(0, 1))
parser.add_argument('--timer-bits', type=int, choices=(20, 24, 32), default=32)
args = parser.parse_args()
version = args.version.replace('.', '')
# Atto V7.0.x uses the V5.0.30 serial test suite, with its own build directory.
if args.version.startswith('7.0.'):
    args.version = '5.0.30'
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
if args.wide_mux_mode != 2:
    suffix += f'_mux{args.wide_mux_mode}'
build = f'v{version}{suffix}_soc'
out = root / 'build' / (build + '_dsp_test')
out.mkdir(parents=True, exist_ok=True)
rtl = (args.rtl or root / 'build' / build / 'MuraxJtag.v').resolve()
defines = ['-DFAZY_RF_PORTS'] + (['-DFAZY_DSP_REG'] if mode else [])
if args.version in ('5.0.21', '5.0.22', '5.0.23', '5.0.24', '5.0.25', '5.0.26', '5.0.27', '5.0.28', '5.0.29', '5.0.30') and mode:
    defines.append('-DFAZY_STORE_FACTOR')
if not bounds:
    defines.append('-DFAZY_NO_BOUNDS')
if args.version not in ('5.0.17', '5.0.18', '5.0.19', '5.0.20', '5.0.21', '5.0.22', '5.0.23', '5.0.24', '5.0.25', '5.0.26', '5.0.27', '5.0.28', '5.0.29', '5.0.30'):
    defines.append('-DFAZY_PRE_5017')
serial = args.version == '5.0.30'
if serial:
    defines.append('-DFAZY_MEM_ALU')
    source = rtl.read_text()
    if not bounds and 'system_spRam_io_clearOutput' in source and 'system_apbRead' not in source:
        defines.append('-DFAZY_ONEHOT_READ')
    if 'execute_FazyMul_unit_less' in source:
        defines.append('-DFAZY_DSP_ADD')
    if 'execute_SAVED_IMM' in source:
        defines.append('-DFAZY_DSP_IMM')
    if 'FazyPipeline_previous' in source:
        defines.append('-DFAZY_SHARED_PC')
    if 'execute_EX_TARGET' in source:
        defines.append('-DFAZY_EX_REDIRECT')
    if irq:
        defines.append('-DFAZY_IRQ')
    if mode:
        defines.append('-DFAZY_DUAL18')
cases = [
    ('fetch_offset_tb', 'area_fetch/fetch_offset_tb.v'),
    ('serial_interlock_tb', 'fazy/serial_interlock_tb.v') if serial else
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
if serial and '-DFAZY_DSP_IMM' in defines:
    cases.append(('dsp_imm_tb', 'fazy/atto_imm_tb.v'))
if serial and '-DFAZY_DSP_ADD' in defines:
    cases.append(('dsp_branch_tb', 'fazy/atto_dsp_branch_tb.v'))
if serial and '-DFAZY_SHARED_PC' in defines:
    cases.append(('pc_sweep_tb', 'fazy/atto_pc_sweep_tb.v'))
if serial:
    cases.extend([('load_sign_tb', 'fazy/load_sign_tb.v'),
                  ('mem_redirect_tb', 'fazy/mem_redirect_tb.v')])
if mode:
    cases.append(('dsp_tb', 'fazy/dual18_tb.v' if serial else 'area_datapath/dsp_registered_tb.v'))
for top, source in cases:
    image = out / (top + '.vvp')
    subprocess.run([
        str(suite / 'bin/iverilog.exe'), '-g2012', '-DSYNTHESIS', *defines, '-s', top,
        '-o', str(image), str(rtl), str(ide / 'simlib/gw1n/prim_sim.v'),
        str(root / 'tests' / source),
    ], cwd=out, env=env, check=True)
    # The CPU reads its register file initialization image relative to cwd.
    subprocess.run([str(suite / 'bin/vvp.exe'), str(image)], cwd=rtl.parent, env=env, check=True)
print(f'PASS {len(cases)} directed testbenches')
