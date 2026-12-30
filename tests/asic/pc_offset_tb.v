`timescale 1ns/1ps
// Exercise every signed 13-bit even displacement on both direct paths.
// On stall-capable profiles, also reject each target once and check the retry.
module pc_offset_tb #(parameter FIXED_MEM = 0);
  GSR GSR(1'b1);
  reg clk=0, reset=1, ready=1, response=0;
  reg [31:0] inst=0;
  wire valid;
  wire [31:0] pc;
  reg [12:0] expected=0, delta;
  integer sent=0, retries=0;

  VexRiscv dut(.io_mainClk(clk), .resetCtrl_systemReset(reset),
    .resetCtrl_mainClkReset(reset), .debug_bus_cmd_valid(1'b0),
    .iBus_cmd_ready(ready), .iBus_cmd_valid(valid), .iBus_cmd_payload_pc(pc),
    .iBus_rsp_valid(response), .iBus_rsp_payload_inst(inst), .iBus_rsp_payload_error(1'b0),
    .dBus_cmd_ready(1'b1), .dBus_rsp_ready(1'b0),
    .dBus_rsp_error(1'b0), .dBus_rsp_data(32'b0));

  always #5 clk=~clk;
  always @(negedge clk) if (!reset) begin
    response <= valid && ready;
    if (valid) begin
      if (pc !== {19'b0,expected})
        $fatal(1,"redirect %0d ready=%b pc=%h expected=%h",sent,ready,pc,expected);
      if (!ready) begin
        ready <= 1;
        retries = retries+1;
      end else begin
        if (sent == 8192) begin
          if (retries != (FIXED_MEM ? 0 : 8192)) $fatal(1,"missing blocked targets");
          $display("PASS direct targets BEQ=4096 JAL=4096 retries=%0d",retries);
          $finish;
        end
        delta = {sent[11:0],1'b0};
        if (sent[12]) // JAL x0, sign-extended displacement
          inst <= {delta[12],delta[10:1],delta[11],{8{delta[12]}},5'b0,7'h6f};
        else // BEQ x0,x0
          inst <= {delta[12],delta[10:5],13'b0,delta[4:1],delta[11],7'h63};
        // The 8 KiB word-aligned fetch port discards bits 1:0.
        expected <= (expected + delta) & 13'h1ffc;
        ready <= FIXED_MEM;
        sent = sent+1;
      end
    end
  end
  initial begin
    repeat (4) @(negedge clk);
    #1 reset=0;
    repeat (40000) @(negedge clk);
    $fatal(1,"redirect timeout sent=%0d retries=%0d",sent,retries);
  end
endmodule
