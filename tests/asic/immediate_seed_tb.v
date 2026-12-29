`timescale 1ns/1ps
// Sweep both candidate five-bit fields independently. Return instructions
// on actual fetches so redirects and EX holds exercise the issue enable.
module immediate_seed_tb;
  GSR GSR(1'b1);
  reg clk=0, reset=1, response=0;
  reg [31:0] inst, expected; // Unknown until the first IRAM read.
  wire fetch;
  integer requests=0, checks=0;
  VexRiscv dut(.io_mainClk(clk), .resetCtrl_systemReset(reset),
    .resetCtrl_mainClkReset(reset), .debug_bus_cmd_valid(1'b0),
    .iBus_cmd_ready(1'b1), .iBus_cmd_valid(fetch), .iBus_rsp_valid(response),
    .iBus_rsp_payload_inst(inst), .iBus_rsp_payload_error(1'b0),
    .dBus_cmd_ready(1'b1), .dBus_rsp_ready(1'b0),
    .dBus_rsp_error(1'b0), .dBus_rsp_data(32'b0));

  function automatic [31:0] instruction(input [11:0] n);
    reg [6:0] op;
    begin
      case (n[1:0])
        0: op=7'h13; // ADDI
        1: op=7'h23; // SB
        2: op=7'h63; // BEQ
        3: op=7'h6f; // JAL
      endcase
      instruction={7'b0,n[11:7],8'b0,n[6:2],op};
    end
  endfunction
  always #5 clk=~clk;
  always @(negedge clk) if (!reset) begin
    response <= fetch;
    if (fetch) begin
      inst <= instruction(requests[11:0]);
      requests = requests+1;
    end
  end
  always @(posedge clk) if (!reset) begin
    if (dut.execute_arbitration_isValid) begin
      expected = instruction(checks[11:0]);
      if (dut.execute_INSTRUCTION !== expected)
        $fatal(1,"unexpected EX instruction at %0d",checks);
      case (checks[1:0])
        0: if (dut.execute_SRC_ADD !== {27'b0,expected[24:20]})
             $fatal(1,"ADDI immediate at %0d",checks);
        1: if (!dut.dBus_cmd_valid || !dut.dBus_cmd_payload_wr ||
               dut.dBus_cmd_payload_address !== {27'b0,expected[11:7]})
             $fatal(1,"SB address at %0d",checks);
        2: if (dut.FazyFetch_offset !== {20'b0,expected[7],6'b0,expected[11:8],1'b0})
             $fatal(1,"branch offset at %0d got %h expected insn %h",checks,dut.FazyFetch_offset,expected);
        3: if (dut.FazyFetch_offset !== {20'b0,expected[20],6'b0,expected[24:21],1'b0})
             $fatal(1,"jump offset at %0d",checks);
      endcase
      checks=checks+1;
      if (checks==4096) begin
        $display("PASS immediate seed I/S/B/J checks=%0d",checks);
        $finish;
      end
    end
  end
  initial begin
    repeat (4) @(negedge clk);
    #1 reset=0;
    repeat (20000) @(negedge clk);
    $fatal(1,"timeout after %0d checks",checks);
  end
endmodule
