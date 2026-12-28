`timescale 1ns/1ps
// Use the real Decode/EX/MEM interlock and DSP register. The branch
// predicate is consumed in MEM, one cycle after the signed multiplication.
module dsp_branch_tb;
  GSR GSR(1'b1);
  reg clk=0, reset=1, valid=0;
  reg [31:0] insn=32'h13, x, y;
  integer i, f, count=0, seed=703;
  VexRiscv dut(.io_mainClk(clk), .resetCtrl_systemReset(reset),
    .resetCtrl_mainClkReset(reset), .debug_bus_cmd_valid(1'b0),
    .iBus_cmd_ready(1'b1), .iBus_rsp_valid(1'b0),
    .iBus_rsp_payload_inst(32'h13), .iBus_rsp_payload_error(1'b0),
    .dBus_cmd_ready(1'b1), .dBus_rsp_ready(1'b0),
    .dBus_rsp_error(1'b0), .dBus_rsp_data(32'b0));
  task tick;
    begin #2; clk=1; #2; clk=0; #2; end
  endtask
  task compare(input [2:0] op);
    reg less, taken;
    begin
      less = op[1] ? x<y : $signed(x)<$signed(y);
      taken = less ^ op[0];
      dut.RegFilePlugin_regFile[1] = x;
      dut.RegFilePlugin_regFile[2] = y;
      insn = 32'h00208463 | (op << 12); // branch x1,x2,+8
      valid=1; #1;
      if (dut.decode_arbitration_isFiring !== 1) $fatal(1,"issue blocked");
      tick();
      valid=0; insn=32'h13; #1;
      if (dut.execute_arbitration_isFiring !== 1 || dut.execute_EX_TARGET !== 0)
        $fatal(1,"bad ordered EX");
      tick();
      if (dut.memory_arbitration_isFiring !== 1 ||
          dut.lastStageRegFileWrite_valid !== 0 ||
          dut.execute_FazyMul_unit.unit.DOUT[32] !== less ||
          dut.FazyBranch_jumpInterface_valid !== taken ||
          (taken && dut.iBus_cmd_payload_pc !== 32'h4))
        $fatal(1,"op=%b x=%h y=%h less=%b take=%b pc=%h",
          op,x,y,less,dut.FazyBranch_jumpInterface_valid,dut.iBus_cmd_payload_pc);
      count=count+1;
      tick();
    end
  endtask
  initial begin
    force dut.decode_INSTRUCTION=insn;
    force dut.decode_arbitration_isValid=valid;
    force dut.execute_PC=32'h1ffc;
    repeat (4) tick();
    reset=0; repeat (2) tick();
    for (i=0; i<256; i=i+1) begin
      x=$random(seed); y=$random(seed);
      case (i%8)
        0: begin x=32'h80000000; y=32'h7fffffff; end
        1: begin x=32'h7fffffff; y=32'h80000000; end
        2: y=x;
        3: y=~x;
        4: begin x=0; y=32'hffffffff; end
        5: begin x=32'hffffffff; y=0; end
      endcase
      for (f=4; f<8; f=f+1) compare(f[2:0]);
    end
    $display("PASS ordered branch DSP comparisons=%0d",count);
    $finish;
  end
endmodule
