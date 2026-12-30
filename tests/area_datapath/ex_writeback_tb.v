`timescale 1ns/1ps
// Observe the shared MEM interface. The two implementations differ in
// whether execute_EX_RESULT itself is combinational or registered.
module ex_writeback_tb;
  GSR GSR(1'b1);
  reg clk = 0, stall = 0;
  reg [31:0] insn, a, b, held;
  reg signed [63:0] product;
  integer i, seed = 508, n = 0;
  VexRiscv dut(
`ifdef ATTO_SHARED_LOAD
               .loadPending(1'b0),
`endif
               .io_mainClk(clk), .resetCtrl_systemReset(1'b0),
               .resetCtrl_mainClkReset(1'b0));

`ifdef ATTO_DECODE_LOW
  // The next request can change during a stall. The RAM output cannot.
  reg [31:0] memWord;
`ifndef ATTO_SHARED_LOW
  always @(posedge clk) if (!stall) memWord <= insn;
`endif
`ifndef ATTO_ZERO_PRELOAD
  initial force dut.memory_INSTRUCTION = memWord;
`endif
`endif
  task check(input [31:0] op, input [31:0] expected, input freeze);
    begin
      stall = freeze;
`ifdef ATTO_SHARED_LOW
      // A new word reaches the RAM output after the preceding RF write.
      if (n != 0 && dut.memory_REGFILE_WRITE_DATA !== held)
        $fatal(1, "MEM changed before next instruction op=%h", op);
      if (!freeze) memWord = op;
`endif
      insn = op;
      #2;
`ifdef ATTO_ZERO_PRELOAD
      if (dut.execute_INSTRUCTION !== memWord || dut.memory_INSTRUCTION !== memWord)
        $fatal(1, "EX/MEM lost held RAM output");
      if (freeze && dut.execute_FazyMul_unit.upper.CE !== 1'b0)
        $fatal(1, "DSP advanced while stalled");
`endif
`ifndef ATTO_SHARED_LOW
      if (n != 0 && dut.memory_REGFILE_WRITE_DATA !== held)
        $fatal(1, "MEM changed before rising edge op=%h", op);
`endif
`ifdef FAZY_DUAL18
      if (!freeze) begin
        force dut.serialStall=0;
        #2; clk=1; #2; clk=0;
        force dut.serialStall=1;
        #2;
        if (dut.dual18First) begin clk=1; #2; clk=0; #2; end
      end
`endif
      clk = 1; #2;
      if (!freeze) held = expected;
      if (dut.memory_REGFILE_WRITE_DATA !== held || dut.lastStageRegFileWrite_payload_data !== held)
        $fatal(1, "op=%h a=%h b=%h stall=%b got=%h expected=%h",
               op, a, b, freeze, dut.memory_REGFILE_WRITE_DATA, held);
      clk = 0; #2;
      n = n + 1;
    end
  endtask

  initial begin
`ifdef ATTO_SERIAL
    // These vectors bypass Decode, including its registered EBREAK bit.
    force dut.execute_DO_EBREAK = 1'b0;
`endif
`ifdef ATTO_ZERO_PRELOAD
    // Drive the only instruction source. Leave both consumers connected.
    force dut.decode_INSTRUCTION = memWord;
`else
    force dut.execute_INSTRUCTION = insn;
`ifdef ATTO_HELD_IRAM
    // This bench injects EX directly. Feed the same instruction through
    // Decode so the held instruction agrees with EX.
    force dut.decode_INSTRUCTION = insn;
`ifdef ATTO_PRELOAD
    force dut.execute_FazyMul_unit_savedImm = dut.execute_FazyMul_unit_preload;
`endif
`endif
`endif
    force dut.execute_RS1 = a;
    force dut.execute_RS2 = b;
`ifdef FAZY_MEM_ALU
    force dut.serialStall = 1'b1;
`else
    force dut.execute_arbitration_isValid = 1'b1;
`endif
    force dut.memory_arbitration_isStuck = stall;
    for (i = 0; i < 256; i = i + 1) begin
      a = $random(seed);
      b = $random(seed);
      b[4:0] = i[4:0];
      product = $signed(a) * $signed(b);
      check(32'h002081b3, a + b, 0);              // ADD
      check(32'h022091b3, product[63:32], 1);     // Hold ADD
      check(32'h022091b3, product[63:32], 0);     // MULH
      check(32'h0020c1b3, a ^ b, 1);              // Hold MULH
      check(32'h0020c1b3, a ^ b, 0);              // XOR
      check(32'h022081b3, product[31:0], 0);      // MUL
      check(32'h0020d1b3, a >> b[4:0], 0);        // SRL
      check(32'h002091b3, a << b[4:0], 0);        // SLL
      check(32'h4020d1b3, $signed(a) >>> b[4:0], 0); // SRA
      check(32'h0020a1b3, $signed(a) < $signed(b), 0); // SLT
`ifdef FAZY_GATED_UPPER
      // Check all ALU mask choices using decoded instructions, including
      // an immediate shift whose amount differs from the register source.
      product = $signed({{32{a[31]}},a}) * $signed({32'b0,b});
      check(32'h0220a1b3, product[63:32], 0); // MULHSU
      product = {32'b0,a} * {32'b0,b};
      check(32'h0220b1b3, product[63:32], 0); // MULHU
      check(32'h00009193 | {7'd0,~b[4:0],20'd0}, a << (~b[4:0] & 31), 0);
      check(32'h0000d193 | {7'd0,~b[4:0],20'd0}, a >> (~b[4:0] & 31), 0);
      check(32'h4000d193 | {7'd0,~b[4:0],20'd0}, $signed(a) >>> (~b[4:0] & 31), 0);
      check(32'h0020e1b3, a | b, 0); // OR
      check(32'h0020f1b3, a & b, 0); // AND
`endif
    end
    $display("PASS EX/MEM writeback and stall checks=%0d", n);
    $finish;
  end
endmodule
