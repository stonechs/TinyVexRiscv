`timescale 1ns/1ps
module rvc_iram_tb;
  GSR GSR(1'b1);
  reg clk=0, ce=0, sel=0, le=0, we=0, clr=0;
  reg [31:0] ca=0, la=0, data=0;
  wire [31:0] q, lq;
  always #10 clk=~clk;
  FazyInstructionRam dut(.io_mainClk(clk),.io_address(sel ? la : ca),
    .resetCtrl_systemReset(1'b0),.io_cpuEnable(ce),.io_loaderSelect(sel),
    .io_loaderEnable(le),.io_loaderWrite(we),.io_clearOutput(clr),
    .io_loaderData(data),.io_cpuData(q),.io_loaderRead(lq));
  reg [31:0] words[0:2047];
  reg [31:0] raw, win, expectwin, old;
  integer i,j;
  task edgecheck;
    begin @(negedge clk); #2; end
  endtask
  function [31:0] pattern(input integer x);
    pattern = (32'h9e3779b9 * (x+1)) ^ 32'h5a31d90b;
  endfunction
  initial begin
    for(i=0;i<2048;i=i+1) words[i]=pattern(i);
    @(posedge clk); #2; sel=1; le=1; we=1; ce=1;
    for(i=0;i<2048;i=i+1) begin
      la=i*4; data=words[i]; edgecheck; @(posedge clk); #2;
    end
    we=0;
    for(i=0;i<2048;i=i+1) begin
      la=i*4; edgecheck;
      if(lq !== words[i] || q !== words[i]) $fatal(1,"loader read %0d %h %h",i,q,words[i]);
      @(posedge clk); #2;
    end
    sel=0; le=0; ce=1;
    for(i=0;i<4096;i=i+1) begin
      ca=i*2; edgecheck;
      j=i>>1;
      raw = i[0] ? {words[j][31:16],words[(j+1)%2048][15:0]} : words[j];
      win = q;
      expectwin = i[0] ? {words[(j+1)%2048][15:0],words[j][31:16]} : words[j];
      if(lq !== raw || win !== expectwin) $fatal(1,"fetch %h raw %h expected %h window %h expected %h",ca,lq,raw,win,expectwin);
      if(dut.ram_ram_0_AD !== (((j+i[0])%2048)<<3) ||
         dut.ram_ram_1_AD !== (((j+i[0])%2048)<<3) ||
         dut.ram_ram_2_AD !== (j<<3) || dut.ram_ram_3_AD !== (j<<3))
        $fatal(1,"address %h",ca);
      old=q;
      @(posedge clk); #2; ce=0; ca=(i*17+123)*2;
      edgecheck;
      if(q !== old) $fatal(1,"CE hold %0d %h %h",i,q,old);
      @(posedge clk); #2; ce=1;
    end
    // Write asserted with loader disabled must not modify memory.
    sel=1; le=0; we=1; la=0; data=~words[0]; old=q; edgecheck;
    if(q !== old) $fatal(1,"loader disabled hold");
    @(posedge clk); #2; le=1; we=0; edgecheck;
    if(q !== words[0]) $fatal(1,"disabled write corrupted memory");
    $display("PASS loader writes=2048 reads=2048, CPU halfword offsets=4096, CE hold=4096, wrap and disabled loader write");
    $finish;
  end
endmodule
