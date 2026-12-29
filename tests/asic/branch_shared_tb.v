`timescale 1ns/1ps
// Supply instructions via the falling-edge fetch interface.
// Drive only the instruction stream and RF operands, not EX controls.
module branch_shared_tb;
  GSR GSR(1'b1);
  reg clk = 0, reset = 1;
  reg [31:0] insn = 32'h13, a, b;
  integer i, seed = 605, checks = 0, results = 0;
  reg [31:0] imm;
  reg [31:0] held = 32'h13;
  // Model the board IRAM: ready is tied high and both outputs are
  // captured on the falling edge of an accepted fetch.
  reg fetch_valid = 0;
  always @(negedge clk or posedge reset) begin
    if (reset) fetch_valid <= 0;
    else fetch_valid <= dut.iBus_cmd_valid;
  end
  always @(negedge clk) if (!reset && dut.iBus_cmd_valid) held <= insn;
  VexRiscv dut(.io_mainClk(clk), .resetCtrl_systemReset(reset),
    .resetCtrl_mainClkReset(reset), .debug_bus_cmd_valid(1'b0),
    .iBus_cmd_ready(1'b1), .iBus_rsp_valid(fetch_valid),
    .iBus_rsp_payload_inst(held), .iBus_rsp_payload_error(1'b0),
    .dBus_cmd_ready(1'b1), .dBus_rsp_ready(1'b0), .dBus_rsp_error(1'b0));
  always #5 clk = ~clk;
  initial #3000000 $fatal(1,"timeout after %0d checks",checks);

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

  task check_result(input [31:0] op, input [31:0] expected);
    begin
      check(op, 0);
      // Check the value presented to the RF before the MEM falling edge.
      @(posedge clk);
      #1;
      if (!dut.memory_arbitration_isValid || dut.memory_INSTRUCTION !== op ||
          dut.lastStageRegFileWrite_valid !== 1'b1 ||
          dut.lastStageRegFileWrite_payload_address !== 5'd3 ||
          dut.lastStageRegFileWrite_payload_data !== expected)
        $fatal(1,"op=%h a=%h b=%h expected=%h got=%h",op,a,b,expected,dut.lastStageRegFileWrite_payload_data);
      results = results + 1;
    end
  endtask

  initial begin
    repeat (2) @(negedge clk);
    #1 reset = 0;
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
    // Cover every immediate, including sign extension. Adjacent operands
    // test equality, signed overflow and unsigned wrap at both endpoints.
    for (i=0; i<4096; i=i+1) begin
      imm = {{20{i[11]}}, i[11:0]};
      case (i % 8)
        0: a = 32'h80000000;
        1: a = 32'h7fffffff;
        2: a = 0;
        3: a = 32'hffffffff;
        4: a = imm;
        5: a = imm - 1;
        6: a = imm + 1;
        7: a = $random(seed);
      endcase
      b = (i % 2) ? $random(seed) : imm;
      check_result(32'h0020a1b3, $signed(a) < $signed(b));       // SLT
      check_result(32'h0020b1b3, a < b);                        // SLTU
      check_result({i[11:0],20'h0a193}, $signed(a) < $signed(imm)); // SLTI
      check_result({i[11:0],20'h0b193}, a < imm);               // SLTIU
      check_result(32'h0020c1b3, a ^ b);                        // XOR
      check_result(32'h0020e1b3, a | b);                        // OR
      check_result(32'h0020f1b3, a & b);                        // AND
      check_result({i[11:0],20'h0c193}, a ^ imm);              // XORI
      check_result({i[11:0],20'h0e193}, a | imm);              // ORI
      check_result({i[11:0],20'h0f193}, a & imm);              // ANDI
    end
    $display("PASS comparison and logic results=%0d",results);
    $finish;
  end
endmodule
