`timescale 1ns/1ps
// Exercise the real EX decoder, DSP and MEM formatter together. Inject
// operands at EX and a word at the bus response, leaving lane logic intact.
module dsp_lane_tb;
  GSR GSR(1'b1);
  reg clk = 0, stall = 0;
  reg [31:0] insn, base, word, shifted, expected, address;
  integer i, lane, width, n = 0, seed = 507;
  VexRiscv dut(
`ifdef ATTO_SHARED_LOAD
               .loadPending(1'b1),
`endif
               .io_mainClk(clk), .resetCtrl_systemReset(1'b0),
               .resetCtrl_mainClkReset(1'b0), .dBus_rsp_data(word));

  task check;
    begin
`ifdef FAZY_DUAL18
      if (!stall) begin
        force dut.serialStall=0;
        #2; clk=1; #2; clk=0;
        force dut.serialStall=1;
      end
`endif
      #2; clk = 1; #2;
`ifdef FAZY_DUAL18
      // The extension shares the EX feedback LUTs and is active in MEM.
      force dut.serialStall=0;
      #2;
`endif
      if (dut.memory_MEMORY_ADDRESS_LOW !== address[1:0] ||
          dut.lastStageRegFileWrite_payload_data !== expected)
        $fatal(1, "addr=%h data=%h stall=%b got=%h want=%h",
               address, word, stall, dut.lastStageRegFileWrite_payload_data, expected);
      n = n + 1;
      clk = 0; #2;
    end
  endtask

  initial begin
`ifdef FAZY_DUAL18
    force dut.dBus_cmd_ready=1;
`endif
`ifdef ATTO_SERIAL
    force dut.dBus_cmd_ready=1;
`endif
`ifdef ATTO_SERIAL
    // These vectors bypass Decode, including its registered EBREAK bit.
    force dut.execute_DO_EBREAK = 1'b0;
`endif
    force dut.execute_INSTRUCTION = insn;
`ifdef ATTO_HELD_IRAM
    // This bench injects EX directly. Feed the same instruction through
    // Decode so the held instruction agrees with EX.
`ifdef ATTO_PRELOAD
    force dut.execute_FazyMul_unit_savedImm = dut.execute_FazyMul_unit_preload;
`endif
    force dut.decode_INSTRUCTION = insn;
`endif
    force dut.execute_RS1 = base;
    force dut.execute_RS2 = 32'hdeadbeef;
`ifdef FAZY_MEM_ALU
    force dut.serialStall = 1'b1;
`else
    force dut.execute_arbitration_isValid = 1'b1;
`endif
    force dut.memory_arbitration_isStuck = stall;
    for (i = 0; i < 128; i = i + 1) begin
      word = $random(seed);
      for (lane = 0; lane < 4; lane = lane + 1) begin
        address = ($random(seed) & 32'hfffffffc) | lane;
        shifted = word >> (8 * lane);
        for (width = 0; width <= 5; width = width + 1) begin
          if (width == 3 || (width[0] && lane[0]) || (width == 2 && lane != 0))
            continue;
          case (width)
            0: expected = {{24{shifted[7]}}, shifted[7:0]};
            1: expected = {{16{shifted[15]}}, shifted[15:0]};
            2: expected = word;
            4: expected = {24'd0, shifted[7:0]};
            5: expected = {16'd0, shifted[15:0]};
          endcase
          insn = {$random(seed)} & 32'hfff00000;
          insn = insn | (width << 12) | 32'h00008183;
          base = address - {{20{insn[31]}}, insn[31:20]};
          stall = 0;
          check();
          stall = 1;
`ifdef FAZY_MEM_ALU
          // The single instruction register holds the load through MEM.
          force dut.decode_INSTRUCTION = 32'h022091b3;
`else
`ifdef ATTO_SERIAL
`ifndef ATTO_HELD_IRAM
          // The earlier buffered design can present a successor while MEM waits.
          force dut.decode_INSTRUCTION = 32'h022091b3;
`endif
`else
          // A following MULH requests the high word during a held load.
          insn = 32'h022091b3;
`endif
`endif
          base = ~base;
          check();
        end
      end
    end
    $display("PASS DSP address lane and stall checks=%0d", n);
    $finish;
  end
endmodule
