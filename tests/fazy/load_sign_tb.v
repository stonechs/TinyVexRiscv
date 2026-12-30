`timescale 1ns/1ps
// Change response data after EX. Check the actual falling-edge write,
// including backpressure before command acceptance and during MEM.
module load_sign_tb;
  GSR GSR(1'b1);
  reg clk=0, reset=1, valid=0, ready=0, response=0;
  reg [31:0] insn=32'h13, data=0, word, shifted, expected;
  integer pattern, lane, width, count=0, writes=0;
  always #5 clk=~clk;
`ifdef ATTO_SHARED_LOAD
  // Drive the first value on reset so vendor LUT models see the transition.
  reg acceptedRead;
  always @(posedge clk)
    if (reset || response) acceptedRead <= 0;
    else if (ready && dut.dBus_cmd_valid && !dut.dBus_cmd_payload_wr) acceptedRead <= 1;
`endif
  VexRiscv dut(
`ifdef ATTO_SHARED_LOAD
    .loadPending(acceptedRead),
`endif
`ifdef FAZY_IRQ
    .areaInterrupt(1'b0),
`endif
    .io_mainClk(clk), .resetCtrl_systemReset(reset),
    .resetCtrl_mainClkReset(reset), .debug_bus_cmd_valid(1'b0),
    .dBus_cmd_ready(ready), .dBus_rsp_ready(response),
    .dBus_rsp_error(1'b0), .dBus_rsp_data(data));

  task send(input [31:0] instruction);
    begin
`ifdef ATTO_HELD_IRAM
      // Mirror SP read enable. Writeback still sees the old DO at this edge.
      do @(negedge clk); while (!dut.iBus_cmd_valid);
      insn<=instruction; valid<=1;
`else
      @(negedge clk); insn=instruction; valid=1;
`endif
      do @(posedge clk); while (dut.decode_arbitration_isStuck);
      @(negedge clk); valid=0;
`ifndef ATTO_HELD_IRAM
      insn=32'h13;
`endif
    end
  endtask

  always @(negedge clk) if (!reset && dut.lastStageRegFileWrite_valid &&
                            dut.lastStageRegFileWrite_payload_address == 2) begin
    if (!response || dut.lastStageRegFileWrite_payload_data !== expected)
      $fatal(1,"bad or early load write %h vs %h",dut.lastStageRegFileWrite_payload_data,expected);
    writes=writes+1;
  end

  initial begin
    force dut.decode_INSTRUCTION=insn;
    force dut.decode_arbitration_isValid=valid;
    repeat(5) @(negedge clk);
    reset=0;
    send(32'h00300093); // x1 = 3, force carry from low address bits
    for (pattern=0; pattern<16; pattern=pattern+1) begin
      word={pattern[3],7'h32,pattern[2],7'h17,pattern[1],7'h65,pattern[0],7'h48};
      for (lane=0; lane<4; lane=lane+1)
        for (width=0; width<6; width=width+1) begin
          if (width==3 || (width[0] && lane[0]) || (width==2 && lane!=0)) continue;
          shifted=word >> (lane*8);
          case (width)
            0: expected={{24{shifted[7]}},shifted[7:0]};
            1: expected={{16{shifted[15]}},shifted[15:0]};
            2: expected=word;
            4: expected={24'd0,shifted[7:0]};
            5: expected={16'd0,shifted[15:0]};
          endcase
          send(((lane+1)<<20) | (width<<12) | 32'h00008103); // load x2,1+lane(x1)
          repeat(count%3) @(negedge clk);
          ready=1;
          @(posedge clk);
          if (!dut.dBus_cmd_valid || dut.dBus_cmd_payload_wr ||
              dut.dBus_cmd_payload_address !== 4+lane)
            $fatal(1,"bad load command");
          @(negedge clk); ready=0; data=~word;
          repeat(1+count%4) @(posedge clk);
          data<=word; response<=1;
          @(posedge clk); response<=0; @(negedge clk);
          count=count+1;
          if (writes!=count || dut.RegFilePlugin_regFile[2] !== expected)
            $fatal(1,"width=%d lane=%d data=%h RF=%h expected=%h writes=%d",
              width,lane,word,dut.RegFilePlugin_regFile[2],expected,writes);
        end
    end
    $display("PASS delayed loads and sign patterns=%0d",count);
    $finish;
  end
  initial begin #50000; $fatal(1,"timeout"); end
endmodule
