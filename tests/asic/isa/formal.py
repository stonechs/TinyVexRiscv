"""Bounded, per-instruction EX -> MEM checks against riscv-formal instruction models."""
from pathlib import Path
import csv
import hashlib
import os
import shutil
import subprocess
import sys

design = Path(sys.argv[1]).resolve()
work = Path('build/isa/formal').resolve()
work.mkdir(parents=True, exist_ok=True)
lib = Path(shutil.which('yosys')).parents[1] / 'share/yosys/gowin/cells_sim.v'
suite = Path(shutil.which('yosys')).parents[1]
os.environ['PATH'] = os.pathsep.join([str(suite / 'bin'), str(suite / 'lib'), os.environ['PATH']])
spec = Path('third_party/riscv-formal/insns').resolve()
rtl = (design / 'MuraxJtag.v').read_text()
cpu = 'module VexRiscv (' + rtl.split('module VexRiscv (')[1].split('endmodule')[0]
shutil.copy2(design / 'MuraxJtag.v_toplevel_system_cpu_RegFilePlugin_regFile.bin', work)
for old, new in [
    ('module VexRiscv (', '''module VexRiscv (
  input [31:0] operand1, operand2,
  output start_ex, held, correct, write_en, output [31:0] actual, reference_data,
'''),
    ('assign execute_RS1 = RegFilePlugin_regFile_spinal_port0;', 'assign execute_RS1 = operand1;'),
    ('assign execute_RS2 = RegFilePlugin_regFile_spinal_port1;', 'assign execute_RS2 = operand2;')]:
    if cpu.count(old) != 1:
        raise ValueError(old)
    cpu = cpu.replace(old, new)

# At t=1 force a valid EX and legal opcode. At t=2 hold only the instruction,
# without assuming retirement, write enable, destination, or result.
cpu += """
  wire match_insn, trap;
  wire [4:0] rd, rs1, rs2;
  wire [31:0] result;
  reg [31:0] prev_inst, prev_result;
  reg [4:0] prev_rd;
  reg rs_ok;
  rvfi_insn_OP model (
    .rvfi_valid(1'b1), .rvfi_insn(iBus_rsp_payload_inst),
    .rvfi_pc_rdata(execute_PC), .rvfi_rs1_rdata(operand1), .rvfi_rs2_rdata(operand2),
    .rvfi_mem_rdata(32'b0), .spec_valid(match_insn), .spec_trap(trap),
    .spec_rd_addr(rd), .spec_rd_wdata(result), .spec_rs1_addr(rs1), .spec_rs2_addr(rs2)
  );
  always @(posedge io_mainClk) begin
    prev_inst <= iBus_rsp_payload_inst;
    prev_result <= result;
    prev_rd <= rd;
    rs_ok <= !dBus_cmd_valid && (SKIP_RS1 || _zz_execute_RS1 == rs1) && (SKIP_RS2 || _zz_execute_RS2 == rs2);
  end
  assign start_ex = execute_FazyShift_state == 6'h04 && !execute_DO_EBREAK && match_insn && !trap &&
                    (rs1 != 0 || operand1 == 0) && (rs2 != 0 || operand2 == 0) &&
                    (rs1 != rs2 || operand1 == operand2);
  assign held = iBus_rsp_payload_inst == prev_inst;
  assign write_en = _zz_1;
  assign actual = lastStageRegFileWrite_payload_data;
  assign reference_data = prev_result;
  assign correct = memory_arbitration_isFiring && rs_ok && !dBus_cmd_valid &&
                   (write_en == (prev_rd != 0)) && (!write_en ||
                   (lastStageRegFileWrite_payload_address == prev_rd && actual == prev_result));
endmodule
"""
ops = sys.argv[2:] or 'add sub and or xor slt sltu addi andi ori xori slti sltiu lui auipc'.split()
results = []
for op in ops:
    model = cpu.replace('rvfi_insn_OP', 'rvfi_insn_' + op)
    model = model.replace('SKIP_RS1', str(int(op in ('lui', 'auipc'))))
    model = model.replace('SKIP_RS2', str(int(op not in 'add sub and or xor slt sltu'.split())))
    (work / 'cpu.v').write_text(model)
    common = ('sat -seq 2 -set resetCtrl_systemReset 0 -set debug_bus_cmd_valid 0 '
              '-set resetCtrl_mainClkReset 0 -set-at 1 start_ex 1 -set-at 2 held 1 -show iBus_rsp_payload_inst '
              '-show operand1 -show operand2 -show actual -show reference_data -show write_en -show correct')
    ys = f'''read_verilog -defer "{lib.as_posix()}"
read_verilog -DRISCV_FORMAL_XLEN=32 -DRISCV_FORMAL_ILEN=32 "{spec.as_posix()}/insn_{op}.v" cpu.v
hierarchy -check -top VexRiscv
proc; flatten; opt; memory_map; opt; async2sync; opt_clean
{common} -set-at 2 write_en 1
{common} -set-at 2 write_en 0
{common} -verify -prove-skip 1 -prove correct 1
'''
    (work / 'check.ys').write_text(ys)
    p = subprocess.run(['yosys', '-s', 'check.ys'], cwd=work, capture_output=True, text=True)
    log = p.stdout + p.stderr
    (work / f'{op}.log').write_text(log)
    if (p.returncode or log.count('SAT solving finished - model found:') != 2
            or 'SAT proof finished - no model found: SUCCESS!' not in log):
        print(log[-1800:])
        sys.exit(1)
    digest = hashlib.sha256((spec / f'insn_{op}.v').read_bytes()).hexdigest()
    results.append([op, digest, 'REACHABLE', 'REACHABLE', 'PASS'])
    print(op, 'reachable + PASS', flush=True)

# A one-instruction diagnostic must not overwrite the full run's summary.
if not sys.argv[2:]:
    with (work / 'results.csv').open('w', newline='') as f:
        writer = csv.writer(f, lineterminator='\n')
        writer.writerow(['instruction', 'model_sha256', 'write_en_1', 'write_en_0', 'ex_to_mem'])
        writer.writerows(results)
