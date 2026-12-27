`timescale 1ns/1ps
// Check the shared shift/store decoder before the DSP. The RAM masks can
// hide a bad copy in an inactive byte, so also check all 32 DBus bits.
module factor_lane_tb;
  GSR GSR(1'b1);
  reg [31:0] insn, operand;
  integer i, count = 0;
  VexRiscv dut(.io_mainClk(1'b0), .resetCtrl_systemReset(1'b0),
    .resetCtrl_mainClkReset(1'b0), .debug_bus_cmd_valid(1'b0));

  task check(input [31:0] op, input [31:0] factor, input [31:0] data);
    begin
      insn = op;
      #2;
      if (dut.execute_FazyMul_factor !== factor)
        $fatal(1,"op=%h rs2=%h factor=%h want=%h",op,operand,dut.execute_FazyMul_factor,factor);
      if (op[6:0] == 7'h23 &&
          (dut.dBus_cmd_payload_data !== data || dut.storeSource !== operand[31:16]))
        $fatal(1,"op=%h rs2=%h bus=%h high=%h want=%h",op,operand,
               dut.dBus_cmd_payload_data,dut.storeSource,data);
      count = count + 1;
    end
  endtask

  initial begin
    force dut.execute_INSTRUCTION = insn;
    force dut.execute_RS2 = operand;
    force dut.execute_RS1 = 32'h808000ff;
    for (i = 0; i < 256; i = i+1) begin
      operand = {i[7:0] ^ 8'h96, i[7:0] ^ 8'h5a, ~i[7:0], i[7:0]};
      check(32'h00208023, {operand[31:16], {2{operand[7:0]}}}, {4{operand[7:0]}});
      check(32'h022081b3, operand, 0); // MUL
      check(32'h00209023, operand, {2{operand[15:0]}});
      check(32'h002091b3, 32'b1 << i[4:0], 0);
      check(32'h0020a023, operand, operand);
      check(32'h0020d1b3, 32'b1 << ((-i)&31), 0);
      check(32'h4020d1b3, 32'b1 << ((-i)&31), 0);
      check(32'h022091b3, operand, 0);
      check(32'h0220a1b3, operand, 0);
      check(32'h0220b1b3, operand, 0);
      // The immediate differs from the forced low register bits.
      check(32'h00009193 | (((~i)&31)<<20), 32'b1 << ((~i)&31), 0);
      check(32'h0000d193 | (((~i)&31)<<20), 32'b1 << ((i+1)&31), 0);
      check(32'h4000d193 | (((~i)&31)<<20), 32'b1 << ((i+1)&31), 0);
      check(32'h0000a183, 1, 0); // LW
      check(32'h002081b3, 1, 0); // ADD
    end
    $display("PASS shift/store factor and DBus checks=%0d", count);
    $finish;
  end
endmodule
