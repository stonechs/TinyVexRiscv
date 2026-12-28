`timescale 1ns/1ps
// Synchronous fetch, real RF and DSP. Reject the first fetch on each
// redirect to check that the chosen target survives backpressure.
module mem_redirect_tb;
  GSR GSR(1'b1);
  reg clk=0, reset=1, response=0;
  reg [31:0] instruction=32'h13;
  wire [31:0] pc;
  wire valid;
  wire ready = !dut.FazyBranch_jumpInterface_valid;
  integer retired=0, redirects=0;
  always #5 clk=~clk;
  VexRiscv dut(
`ifdef FAZY_IRQ
    .areaInterrupt(1'b0),
`endif
    .io_mainClk(clk), .resetCtrl_systemReset(reset),
    .resetCtrl_mainClkReset(reset), .debug_bus_cmd_valid(1'b0),
    .iBus_cmd_ready(ready), .iBus_cmd_valid(valid), .iBus_cmd_payload_pc(pc),
    .iBus_rsp_valid(response), .iBus_rsp_payload_inst(instruction),
    .iBus_rsp_payload_error(1'b0), .dBus_cmd_ready(1'b1),
    .dBus_rsp_ready(1'b0), .dBus_rsp_error(1'b0), .dBus_rsp_data(32'd0));
  function [31:0] jal(input [4:0] rd, input [20:0] off);
    jal={off[20],off[10:1],off[11],off[19:12],rd,7'h6f};
  endfunction
  always @(posedge clk) begin
    response <= valid && ready;
    if (valid && ready) case (pc)
      0: instruction <= 32'h01300093;  // x1 = 19
      4: instruction <= 32'h001080e7;  // jalr x1,1(x1) -> 20, link=8
      20: instruction <= 32'h00108113; // x2 = 9
      24: instruction <= 32'h00110463; // beq x2,x1,+8 (fall through)
      28: instruction <= 32'h00111463; // bne x2,x1,+8
      36: instruction <= jal(3,8);
      44: instruction <= 32'h00218233; // x4 = 40 + 9
      48: instruction <= jal(0,-52);   // wrap to 0x1ffc
      8188: instruction <= jal(5,60);   // wrap to 56, full link=8192
      56: instruction <= 32'h00428333; // x6 = x5 + x4
      60: instruction <= jal(0,0);
      default: instruction <= 32'h00102023; // wrong-path store
    endcase
    if (!reset) begin
      if (dut.dBus_cmd_valid || (dut.serialStall && (valid || dut.memory_arbitration_isValid)))
        $fatal(1,"wrong-path store or resource conflict");
      if (dut.FazyBranch_jumpInterface_valid) begin
        if (!dut.memory_arbitration_isFiring || !valid)
          $fatal(1,"redirect outside MEM");
        case (redirects)
          0: if (pc!==20) $fatal(1,"JALR target %h",pc);
          1: if (pc!==36) $fatal(1,"branch target %h",pc);
          2: if (pc!==44) $fatal(1,"JAL target %h",pc);
          3: if (pc!==8188) $fatal(1,"negative wrap %h",pc);
          4: if (pc!==56) $fatal(1,"positive wrap %h",pc);
        endcase
        redirects=redirects+1;
      end
      if (dut.memory_arbitration_isFiring) begin
        retired=retired+1;
        if (retired==10) begin
          if (redirects!=5 || dut.RegFilePlugin_regFile[6]!==8241)
            $fatal(1,"redirects=%d result=%h",redirects,dut.RegFilePlugin_regFile[6]);
          $display("PASS MEM redirects, stalled fetch, aliased JALR, link and PC wrap");
          $finish;
        end
      end
    end
  end
  initial begin repeat(8) @(negedge clk); reset=0; #5000; $fatal(1,"timeout"); end
endmodule
