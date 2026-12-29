`timescale 1ns/1ps
// Emulate only the synchronous instruction RAM output. Observe its actual
// address/enable and the falling-edge writes of the unforced SDPB pair.
module routed_immediate_tb;
  murax_tangnano4k_jtag dut(.clk27M(1'b0), .reset_n(1'b1),
    .tck_pad_i(1'b0), .tms_pad_i(1'b0), .tdi_pad_i(1'b0));
  reg clk = 0, reset = 1;
  reg [31:0] inst = 0;
  wire fetch = dut.\murax/system_instructionRam/ram_ram_0 .CE;
  wire [12:0] pc = {dut.\murax/system_instructionRam/ram_ram_0 .AD[13:3],2'b0};
  wire [31:0] wb = dut.\murax/system_cpu/RegFilePlugin_regFile_RegFilePlugin_regFile_0_0_s .DI;
  wire write = dut.\murax/system_cpu/RegFilePlugin_regFile_RegFilePlugin_regFile_0_0_s .CEA;
  wire [4:0] rd = dut.\murax/system_cpu/RegFilePlugin_regFile_RegFilePlugin_regFile_0_0_s .ADA[9:5];
  // Visit all 1024 values of the two shared fields in both formats.
  // AUIPC in the upper half of RAM carries from PC[12] through bits 14:12.
  function automatic [31:0] immediate(input [10:0] index);
    immediate = {~index[7:1], index[10:1], 3'b111, 12'b0};
  endfunction
  integer requests=0, writes=0;
  reg [31:0] expected;
  always @(negedge clk) if (!reset && fetch) begin
    if (pc !== 4*(requests%2048)) $fatal(1,"fetch %0d pc=%h",requests,pc);
    inst <= immediate(pc[12:2]) | (pc[2] ? 32'h00000197 : 32'h000001b7);
    requests = requests+1;
  end
  always @(negedge clk) if (!reset && write) begin
    expected = immediate(writes[10:0]) + (writes[0] ? 4*writes : 0);
    if (rd !== 3 || wb !== expected)
      $fatal(1,"index=%0d x%0d=%h expected=%h",writes,rd,wb,expected);
    writes = writes+1;
    if (writes==2048) begin
      $display("PASS post-route LUI/AUIPC shared immediate writes=%0d",writes);
      $finish;
    end
  end
  // Bind the four physical DO ports. Gowin can route individual bits
  // (e.g. opcode[5]) under unrelated aliases such as APB PWRITE.
  wire [31:0] bank0 = {24'b0,inst[7:0]};
  wire [31:0] bank1 = {24'b0,inst[15:8]};
  wire [31:0] bank2 = {24'b0,inst[23:16]};
  wire [31:0] bank3 = {24'b0,inst[31:24]};
  initial begin
    force dut.sys_clk = clk;
    force dut.loader_status = 0;
    force dut.\murax/resetCtrl_systemReset = reset;
    force dut.\murax/system_instructionRam/ram_ram_0 .DO = bank0;
    force dut.\murax/system_instructionRam/ram_ram_1 .DO = bank1;
    force dut.\murax/system_instructionRam/ram_ram_2 .DO = bank2;
    force dut.\murax/system_instructionRam/ram_ram_3 .DO = bank3;
    #200;
    repeat (3) begin #20 clk = 1; #20 clk = 0; end
    #10 reset = 0;
    repeat (5300) begin #20 clk = 1; #20 clk = 0; end
    $fatal(1,"incomplete writes=%0d pc=%h",writes,pc);
  end
endmodule
