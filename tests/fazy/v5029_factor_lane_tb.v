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
`ifdef FAZY_DUAL18
      if (op[6:0] != 7'h23) begin
        if (op[6:0] == 7'h33 && op[25]) begin
          if (dut.storeSource !== (op[13:12]==0 ? factor[31:16] : factor[15:0])) $fatal(1,"bad first factor");
          force dut.dual18Second=1;
          #2;
          if (dut.storeSource !== (op[13:12]==0 ? factor[15:0] : factor[31:16])) $fatal(1,"bad second factor");
          force dut.dual18Second=0;
        end else if (factor == 1 ? dut.execute_FazyMul_unit.unit.A !== 18'h00001 :
                     dut.storeSource !== (factor[31:16] | factor[15:0]))
          $fatal(1,"op=%h factor=%h actual=%h",op,factor,dut.storeSource);
      end else
`endif
`ifdef FAZY_ENCODED_MAC
      // Store data now bypasses the lower DSP factor. Check the actual
      // bus below as well as the MUL input used for the address.
      if (op[6:0] == 7'h23) factor[15:0] = 16'd1;
`endif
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
`ifdef FAZY_MEM_ALU
    force dut.serialStall = 1;
`endif
`ifdef FAZY_DUAL18
    force dut.dual18Second=0;
`endif
`ifdef ATTO_SERIAL
    force dut.execute_arbitration_isValid=1;
`endif
    force dut.execute_INSTRUCTION = insn;
`ifdef ATTO_HELD_IRAM
    // This bench injects EX directly. Feed the same instruction through
    // Decode so the held instruction agrees with EX.
    force dut.decode_INSTRUCTION = insn;
`ifdef ATTO_PRELOAD
    force dut.execute_FazyMul_unit_savedImm = dut.execute_FazyMul_unit_preload;
`endif
`endif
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
