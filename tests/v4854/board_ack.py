"""Verify the fixed-latency board ACK against the registered V4.8.53 wrapper."""
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

SUITE = Path(os.environ.get('OSS_CAD_SUITE', Path(os.environ['LOCALAPPDATA']) /
                            'Programs/oss-cad-suite/oss-cad-suite'))
ENV = os.environ.copy()
ENV['PATH'] = os.pathsep.join([str(SUITE / 'bin'), str(SUITE / 'lib'), ENV['PATH']])


def ack_module(folder, name):
    board = (folder / 'top.v').read_text(encoding='utf8')
    block = board[board.index('    wire ram_address_valid'):board.index('    MuraxJtag murax')]
    block = block.replace('    wire [31:0] loader_ram_rdt;', '')
    block = block.replace('    assign loader_rdt = loader_ram_rdt;', '')
    return f"""module ack_{name} #(parameter CHECK_BOUNDS=0, CHECK_ALIGNMENT=1)(
 input sys_clk,sys_rst,hold_soc,loader_cyc,input [31:0] loader_adr,
 output loader_ack,loader_error);
{block}
endmodule
"""


def run(reference, candidate, simulate=False):
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        ram = 'jtag_user1_word_loader_ram.v'
        bridge = 'jtag_user1_word_loader_sync_ip.v'
        for name in (ram, bridge):
            assert (reference / name).read_bytes() == (candidate / name).read_bytes()
        ack = ack_module(reference, 'old') + ack_module(candidate, 'new')
        (work / 'ack.v').write_text(ack)
        if simulate:
            for bounds in (0, 1):
                subprocess.run([SUITE / 'bin/iverilog.exe', '-g2012', '-s', 'tb',
                                f'-Ptb.BOUNDS={bounds}', '-o', 'test.vvp', candidate / ram,
                                'ack.v', Path(__file__).with_name('board_ack_tb.v').resolve()],
                               cwd=work, env=ENV, check=True)
                result = subprocess.check_output([SUITE / 'bin/vvp.exe', 'test.vvp'],
                                                 cwd=work, env=ENV, text=True)
                assert 'PASS actual ACK' in result
                print(result)
            return

        # Both implementations share the entire real bridge and controller.
        # Expose the pending flag. Every use of ACK must be qualified by it.
        # Proving equality at the consumption point guarantees identical
        # transitions from identical state, even on busy and invalid frames.
        r = (candidate / ram).read_text(encoding='utf8')
        uses = [l.strip() for l in r.splitlines() if 'i_wb_ack' in l and 'input wire' not in l]
        assert len(uses) == 2 and all('wb_cycle_pending && i_wb_ack' in l for l in uses)
        r = r.replace('(input wire i_clk,', '(output wire pending, input wire i_clk,')
        r = r.replace('endmodule', 'assign pending = wb_cycle_pending;\nendmodule')
        b = (candidate / bridge).read_text(encoding='utf8')
        b = b.replace('(input wire i_sys_clk,', '(output wire pending, input wire i_sys_clk,')
        b = b.replace('.i_clk(i_sys_clk)', '.pending(pending), .i_clk(i_sys_clk)')
        board = (candidate / 'top.v').read_text(encoding='utf8')
        inst = board[board.index('    jtag_user1_word_loader_sync_ip'):board.index('    wire ram_address_valid')]
        inst = inst.replace('.i_sys_clk(sys_clk)', '.pending(pending), .i_sys_clk(sys_clk)')
        miter = """
module check #(parameter CHECK_BOUNDS=0, CHECK_ALIGNMENT=1)(
 input sys_clk, sys_rst, tap_tck, tap_tdi, tap_shift, tap_update, tap_user1, tap_user2,
 input [31:0] loader_rdt, output bad);
 wire [31:0] loader_adr, loader_dat;
 wire [3:0] loader_sel;
 wire [7:0] loader_status;
 wire hold_soc, loader_we, loader_cyc, loader_ack, loader_error, tap_tdo, pending;
 wire old_ack, old_error;
 ack_old #(CHECK_BOUNDS,CHECK_ALIGNMENT) previous(sys_clk,sys_rst,hold_soc,loader_cyc,loader_adr,old_ack,old_error);
 ack_new #(CHECK_BOUNDS,CHECK_ALIGNMENT) current(sys_clk,sys_rst,hold_soc,loader_cyc,loader_adr,loader_ack,loader_error);
 assign bad = (old_error != loader_error) || (pending && (old_ack != loader_ack));
""" + inst + "\nendmodule\n"
        (work / 'check.v').write_text(r + '\n' + b + '\n' + miter, encoding='utf8')
        for bounds in (0, 1):
            for alignment in (0, 1):
                commands = ['read_verilog -sv ack.v check.v',
                            f'chparam -set CHECK_BOUNDS {bounds} -set CHECK_ALIGNMENT {alignment} check',
                            'prep -top check -flatten', 'check -assert',
                            'sat -verify -tempinduct -seq 2 -maxsteps 6 -prove bad 0 -show-inputs']
                subprocess.run([SUITE / 'bin/yosys.exe', '-p', '; '.join(commands)],
                               cwd=work, env=ENV, check=True)


if __name__ == '__main__':
    run(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), '--simulate' in sys.argv)
