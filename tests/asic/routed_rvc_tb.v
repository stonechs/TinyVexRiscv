`timescale 1ns/1ps
// Exercise the mixed-width program through the physical banks. Only drive
// loader ownership/address/data and SP write controls during initialization.
module routed_rvc_tb;
  murax_tangnano4k_jtag dut(.clk27M(1'b0), .reset_n(1'b1),
    .tck_pad_i(1'b0), .tms_pad_i(1'b0), .tdi_pad_i(1'b0));
  reg clk=0, reset=1;
  reg [31:0] rom[0:6143];
  reg [31:0] data;
  reg [11:0] addr;
  wire write = dut.\murax/system_cpu/RegFilePlugin_regFile_RegFilePlugin_regFile_0_0_s .CEA;
  wire [31:0] wb = dut.\murax/system_cpu/RegFilePlugin_regFile_RegFilePlugin_regFile_0_0_s .DI;
  wire [4:0] rd = dut.\murax/system_cpu/RegFilePlugin_regFile_RegFilePlugin_regFile_0_0_s .ADA[9:5];
  wire fetch = dut.\murax/system_instructionRam/ram_ram_0 .CE;
  wire [10:0] low = dut.\murax/system_instructionRam/ram_ram_0 .AD[13:3];
  wire [10:0] high = dut.\murax/system_instructionRam/ram_ram_2 .AD[13:3];
  integer i, split_count=0, stop_count=0;
  reg link2=0, link4=0, product=0, pass=0;
  always @(negedge clk) if (!reset) begin
    if (write) begin
      if (rd==1 && wb=='h3a) link2=1;
      if (rd==1 && wb=='h52) link4=1;
      if (rd==12 && wb==18) product=1;
      if (rd==5 && wb==32'h80000000) pass=1;
      if (rd==5 && wb==32'h80000001) $fatal(1,"program failure");
    end
    if (fetch) begin
      if (low==high+11'd1) split_count=split_count+1;
      else if (low!==high) $fatal(1,"invalid bank pair");
      if (high==34 && low==34) stop_count=stop_count+1;
    end
  end
  initial begin
    // tests/asic/isa/rvc.py fixes image order and rvc_mixed.S link addresses.
    $readmemh("build/isa/rtl/rvc/images.hex",rom);
    force dut.sys_clk=clk;
    force dut.\murax/resetCtrl_systemReset =reset;
    force dut.loader_status=2'b01;
    force dut.loader_adr=addr;
    force dut.loader_dat=data;
    force dut.\murax/system_instructionRam/enable =1;
    force dut.\murax/system_instructionRam_io_clearOutput =0;
    force dut.\murax/system_instructionRam/ram_ram_0_WRE =1;
    #200;
    for(i=0;i<35;i=i+1) begin
      addr=i; data=rom[3072+i]; #40 clk=1; #40 clk=0;
    end
    #10;
    release dut.\murax/system_instructionRam/ram_ram_0_WRE ;
    release dut.\murax/system_instructionRam/enable ;
    release dut.\murax/system_instructionRam_io_clearOutput ;
    release dut.loader_adr;
    release dut.loader_dat;
    force dut.loader_status=0;
    repeat(4) begin #40 clk=1; #40 clk=0; end
    #5 reset=0;
    repeat(160) begin #40 clk=1; #40 clk=0; end
    #5;
    if (!link2 || !link4 || !product || !pass || split_count<10 || stop_count<2)
      $fatal(1,"links=%b%b product=%b pass=%b split=%0d stop=%0d",link2,link4,product,pass,split_count,stop_count);
    $display("PASS routed RVC, PC+2 / PC+4 / MUL / shifts, split fetches=%0d",split_count);
    $finish;
  end
endmodule
