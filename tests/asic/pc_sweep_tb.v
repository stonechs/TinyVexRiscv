`timescale 1ns/1ps
// Walk the entire 8 KiB IRAM twice. AUIPC must keep its PC until EX.
// Reject the MEM fetch once per word on the second pass, including wrap.
module pc_sweep_tb;
  GSR GSR(1'b1);
  reg clk=0, reset=1, response=0, ready=1;
  reg [31:0] inst=0;
  wire [31:0] pc;
  wire valid;
  integer issued=0, writes=0, blocked=0, accepted=0;
  VexRiscv dut(.io_mainClk(clk), .resetCtrl_systemReset(reset),
    .resetCtrl_mainClkReset(reset), .debug_bus_cmd_valid(1'b0),
    .iBus_cmd_ready(ready), .iBus_cmd_valid(valid), .iBus_cmd_payload_pc(pc),
    .iBus_rsp_valid(response), .iBus_rsp_payload_inst(inst), .iBus_rsp_payload_error(1'b0),
    .dBus_cmd_ready(1'b1), .dBus_rsp_ready(1'b0),
    .dBus_rsp_error(1'b0), .dBus_rsp_data(32'b0));

  always #5 clk=~clk;
  always @(negedge clk) if (!reset) begin
    response <= valid && ready;
    if (valid && ready) begin
      if (pc !== (accepted % 2048)*4) $fatal(1,"fetch %0d got %h",accepted,pc);
      // The last write precedes its blocked successor request.
      // Wait for actual acceptance of the final wrapped address.
      if (accepted==4096) begin
        if (blocked!=2048 || issued!=4096 || writes!=4096)
          $fatal(1,"bad coverage blocked=%0d issued=%0d writes=%0d",blocked,issued,writes);
        $display("PASS PC sweep AUIPC=%0d blocked successors=%0d",writes,blocked);
        $finish;
      end
      accepted <= accepted+1;
      inst <= 32'h00001197; // auipc x3,1
    end
    if (!ready) begin
      if (!valid || pc !== 4*(accepted%2048)) $fatal(1,"bad held request %h",pc);
      blocked <= blocked+1;
    end
  end
  always @(posedge clk) if (!reset) begin
    ready <= !(issued>2048 && dut.execute_arbitration_isFiring);
    if (dut.decode_arbitration_isFiring) begin
      if (valid!==0) $fatal(1,"AUIPC prefetched at issue %0d",issued);

      issued <= issued+1;
    end
    if (dut.execute_arbitration_isValid && dut.execute_PC !== ((issued-1)%2048)*4)
      $fatal(1,"EX PC at issue %0d got %h",issued,dut.execute_PC);
  end
  always @(negedge clk) if (!reset) begin
    if (dut.lastStageRegFileWrite_valid) begin
      if (dut.lastStageRegFileWrite_payload_address !== 3 ||
          dut.lastStageRegFileWrite_payload_data !== 4096+4*(writes%2048) ||
          dut.memory_PC !== 4*(writes%2048))
        $fatal(1,"write %0d pc=%h AUIPC=%h",writes,dut.memory_PC,dut.lastStageRegFileWrite_payload_data);
      writes=writes+1;
    end
  end
  initial begin
    repeat (4) @(negedge clk);
    #1 reset=0;
    repeat (17000) @(negedge clk);
    $fatal(1,"timeout issued=%0d writes=%0d",issued,writes);
  end
endmodule
