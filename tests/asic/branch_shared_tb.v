`timescale 1ns/1ps
// Drive a valid EX instruction and RF outputs. Keep operand selection,
// comparison, branch decode and the final redirect condition intact.
module branch_shared_tb;
  GSR GSR(1'b1);
  reg clk = 0, reset = 1;
  reg [31:0] insn, a, b;
  integer i, seed = 605, checks = 0;
  VexRiscv dut(.io_mainClk(clk), .resetCtrl_systemReset(reset),
    .resetCtrl_mainClkReset(reset), .debug_bus_cmd_valid(1'b0));

  task check(input [31:0] op, input take);
    begin
      insn = op;
      #1;
      if (dut.execute_BRANCH_DO !== take)
        $fatal(1,"op=%h a=%h b=%h expected taken=%b",op,a,b,take);
      checks = checks + 1;
    end
  endtask

  initial begin
    #1 clk = 1; #1 clk = 0; #1 reset = 0;
    force dut.execute_arbitration_isValid = 1'b1;
    force dut.execute_INSTRUCTION = insn;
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
