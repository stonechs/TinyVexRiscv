`timescale 1ns/1ps
// Issue through Decode so the saved opcode and shared fields are loaded.
// Drive only the instruction stream and RF operands, not EX controls.
module branch_shared_tb;
  GSR GSR(1'b1);
  reg clk = 0, reset = 1;
  reg [31:0] insn = 32'h13, a, b;
  integer i, seed = 605, checks = 0;
  VexRiscv dut(.io_mainClk(clk), .resetCtrl_systemReset(reset),
    .resetCtrl_mainClkReset(reset), .debug_bus_cmd_valid(1'b0),
    .iBus_cmd_ready(1'b1), .iBus_rsp_valid(1'b0),
    .iBus_rsp_payload_inst(32'h13), .iBus_rsp_payload_error(1'b0),
    .dBus_cmd_ready(1'b1), .dBus_rsp_ready(1'b0), .dBus_rsp_error(1'b0));
  always #5 clk = ~clk;
  initial #1000000 $fatal(1,"timeout after %0d checks",checks);

  task check(input [31:0] op, input take);
    begin
      insn = op;
      @(posedge clk);
      while (!dut.decode_arbitration_isFiring) @(posedge clk);
      #1;
      if (dut.execute_arbitration_isValid !== 1 || dut.execute_INSTRUCTION !== op)
        $fatal(1,"issue failed for %h",op);
      if (dut.execute_BRANCH_DO !== take)
        $fatal(1,"op=%h a=%h b=%h expected taken=%b",op,a,b,take);
      checks = checks + 1;
    end
  endtask

  initial begin
    repeat (2) @(negedge clk);
    #1 reset = 0;
    force dut.decode_arbitration_isValid = 1'b1;
    force dut.decode_INSTRUCTION = insn;
    force dut.execute_RS1 = a;
    force dut.execute_RS2 = b;
    for (i=0; i<1024; i=i+1) begin
      a = $random(seed);
      case (i % 4)
        0: b = a;
        1: b = a ^ (32'b1 << ((i/4)%32));
        2: b = ~a;
        3: b = $random(seed);
      endcase
      check(32'h00208263, a == b);                  // BEQ
      check(32'h00209263, a != b);                  // BNE
      check(32'h0020c263, $signed(a) < $signed(b)); // BLT
      check(32'h0020d263, $signed(a) >= $signed(b));// BGE
      check(32'h0020e263, a < b);                   // BLTU
      check(32'h0020f263, a >= b);                  // BGEU
      check(32'h004000ef, 1);                       // JAL
      check(32'h000080e7, 1);                       // JALR
      check(32'h402081b3, 0);                       // SUB
      check(32'h0220a1b3, 0);                       // MULHSU
    end
    $display("PASS shared adder branch checks=%0d",checks);
    $finish;
  end
endmodule
