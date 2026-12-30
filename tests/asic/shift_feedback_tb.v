`timescale 1ns/1ps
// Only inject Decode. Test dependent and unrelated loads before shifts.
// Stall-capable profiles must also preserve the MEM word while waiting.
module shift_feedback_tb #(parameter FIXED_MEM = 0);
  GSR GSR(1'b1);
  reg clk = 0, reset = 1;
  reg [31:0] insn;
  reg [31:0] expected [1:8];
  integer pc = 0, writes = 0, loads = 0, wait_left = 0, bubbles = 0;
  always #5 clk = ~clk;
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
    .iBus_cmd_ready(1'b1), .iBus_rsp_payload_inst(held), .iBus_rsp_valid(fetch_valid), .iBus_rsp_payload_error(1'b0),
    .dBus_cmd_ready(1'b1), .dBus_rsp_ready(wait_left == 1),
    .dBus_rsp_error(1'b0), .dBus_rsp_data(loads == 1 ? 32'h80000003 : 32'h12345678));

  always_comb case (pc)
    0: insn = 32'h00002083; // lw   x1,0(x0)
    1: insn = 32'h01f09113; // slli x2,x1,31
    2: insn = 32'h41e15193; // srai x3,x2,30
    3: insn = 32'h0001d213; // srli x4,x3,0
    4: insn = 32'h00309293; // slli x5,x1,3
    5: insn = 32'h00129313; // slli x6,x5,1
    6: insn = 32'h00402383; // lw   x7,4(x0)
    7: insn = 32'h01f0d413; // srli x8,x1,31
    default: insn = 32'h00000013;
  endcase

  always @(posedge clk) if (!reset) begin
    if (dut.decode_arbitration_isFiring) pc <= pc + 1;
    if (dut.dBus_cmd_valid) begin
      if (dut.dBus_cmd_payload_wr || wait_left != 0) $fatal(1,"unexpected D-bus command");
      loads <= loads + 1;
      wait_left <= FIXED_MEM ? 1 : 4;
    end else if (wait_left != 0) wait_left <= wait_left - 1;
    if (wait_left > 1 && (!dut.memory_arbitration_isStuck ||
        dut.FazyPipeline_advance || dut.execute_FazyShift_running))
      $fatal(1,"shift advanced while MEM was blocked");
  end

  always @(negedge clk) if (!reset) begin
    if (dut.execute_FazyShift_running) begin
      if (dut.memory_arbitration_isValid !== 0 || dut.lastStageRegFileWrite_valid !== 0)
        $fatal(1,"intermediate shift was committed");
      bubbles = bubbles + 1;
    end
    if (dut.lastStageRegFileWrite_valid) begin
      writes = writes + 1;
      if (dut.lastStageRegFileWrite_payload_address !== writes[4:0] ||
          dut.lastStageRegFileWrite_payload_data !== expected[writes])
        $fatal(1,"write %0d rd=%0d data=%h", writes,
               dut.lastStageRegFileWrite_payload_address, dut.lastStageRegFileWrite_payload_data);
    end
  end

  initial begin
    expected[1] = 32'h80000003; expected[2] = 32'h80000000;
    expected[3] = 32'hfffffffe; expected[4] = 32'hfffffffe;
    expected[5] = 24; expected[6] = 48;
    expected[7] = 32'h12345678; expected[8] = 1;
    repeat (2) @(negedge clk);
    #1 reset = 0;
    repeat (140) @(posedge clk);
    if (writes != 8 || loads != 2 || bubbles != 8) $fatal(1,"writes=%0d loads=%0d bubbles=%0d",writes,loads,bubbles);
    $display("PASS shift feedback writes=%0d loads=%0d intermediate steps=%0d",writes,loads,bubbles);
    $finish;
  end
endmodule
