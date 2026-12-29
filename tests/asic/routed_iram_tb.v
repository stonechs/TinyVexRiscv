// Boot the routed board from its actual four SP banks. Only the clock,
// reset and loader ownership are driven here. No RAM data is forced.
`timescale 1ns/1ps
module routed_iram_tb;
  murax_tangnano4k_jtag dut(.clk27M(1'b0), .reset_n(1'b1),
    .tck_pad_i(1'b0), .tms_pad_i(1'b0), .tdi_pad_i(1'b0));
  reg clk=0, reset=1;
  wire fetch = dut.\murax/system_instructionRam/ram_ram_0 .CE;
  wire [12:0] pc = {dut.\murax/system_instructionRam/ram_ram_0 .AD[13:3],2'b0};
  wire [31:0] inst = {dut.\murax/system_instructionRam/ram_ram_3 .DO[7:0],
                      dut.\murax/system_instructionRam/ram_ram_2 .DO[7:0],
                      dut.\murax/system_instructionRam/ram_ram_1 .DO[7:0],
                      dut.\murax/system_instructionRam/ram_ram_0 .DO[7:0]};
  wire write = dut.\murax/system_cpu/RegFilePlugin_regFile_RegFilePlugin_regFile_0_0_s .CEA;
  wire [31:0] wb = dut.\murax/system_cpu/RegFilePlugin_regFile_RegFilePlugin_regFile_0_0_s .DI;
  wire [4:0] rd = dut.\murax/system_cpu/RegFilePlugin_regFile_RegFilePlugin_regFile_0_0_s .ADA[9:5];
  reg [31:0] rom[0:7], expected;
  integer index=0, count=0, decrements=0;
  always @(negedge clk) if (!reset) begin
    if (write && rd==28) begin
      if (wb !== 32'h100000-decrements) $fatal(1,"bad x28 %h at %0d",wb,decrements);
      decrements=decrements+1;
    end
    if (fetch) begin
      if (pc !== index*4) $fatal(1,"fetch %0d expected %0d got %h",count,index*4,pc);
      expected=rom[index];
      index=(index==7) ? 6 : index+1;
      count=count+1;
    end
    #2;
    if (count && inst !== expected) $fatal(1,"wrong IRAM DO %h expected %h",inst,expected);
  end
  always @(posedge clk) if (!reset && count) begin
    #2;
    if (inst !== expected) $fatal(1,"IRAM DO changed on rising edge");
  end
  initial begin
    rom[0]=32'hf00002b7; rom[1]=32'h00100313; rom[2]=32'h0062a423; rom[3]=32'h00000393;
    rom[4]=32'h0072a223; rom[5]=32'h00100e37; rom[6]=32'hfffe0e13; rom[7]=32'hfe0e1ee3;
    force dut.sys_clk = clk;
    force dut.loader_status = 0;
    force dut.\murax/resetCtrl_systemReset = reset;
    #200;
    repeat(4) begin #20 clk=1; #20 clk=0; end
    #5 reset=0;
    repeat(200) begin #20 clk=1; #20 clk=0; end
    #5;
    if (count<90 || decrements<40) $fatal(1,"incomplete boot %0d %0d",count,decrements);
    $display("PASS real routed IRAM fetches=%0d x28 writes=%0d",count,decrements);
    $finish;
  end
endmodule
