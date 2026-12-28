`timescale 1ns/1ps
// Match MuraxDataSp4k. Exercise the primitive independently of the CPU.
// Start with an unmatched bank and select bank zero on the first cycle.
module sp_hold_tb;
  GSR GSR(.GSRI(1'b1));
  reg clk=0,ce=0,we=0,reset=0;
  reg [2:0] bank=1;
  reg [13:0] ad=3;
  reg [31:0] data=0;
  wire [31:0] q;
  always #5 clk=~clk;
  SP #(.BIT_WIDTH(16),.WRITE_MODE(0),.READ_MODE(0)) dut(
    .DO(q),.DI(data),.CLK(clk),.CE(ce),.WRE(we),.OCE(1'b1),
    .AD(ad),.BLKSEL(bank),.RESET(reset));
  task step(input c,input w,input r,input b,input [15:0] d,input [15:0] expect_q);
    begin
      @(negedge clk); ce=c; we=w; reset=r; bank=b; data=d;
      @(posedge clk); #1;
      $display("ce=%d we=%d reset=%d bank=%d output=%h",c,w,r,b,q[15:0]);
      if(q[15:0]!==expect_q) $fatal(1,"expected %h",expect_q);
    end
  endtask
  initial begin
    repeat(5) @(posedge clk);
    step(0,0,1,0,0,0);
    step(1,1,0,0,16'ha55a,0);
    step(1,0,0,0,0,16'ha55a);
    step(0,0,0,0,0,16'ha55a);
    step(1,1,0,1,0,16'ha55a);
    // Neither CE nor BLKSEL clears DO. RESET does, even with CE low.
    step(0,0,1,1,0,0);
    step(1,0,0,0,0,16'ha55a);
    // Only the low byte is enabled. WRITE_MODE=0 holds DO on a write.
    ad=1;
    step(1,1,0,0,16'hff33,16'ha55a);
    step(1,0,0,0,0,16'ha533);
    $display("PASS SP hold, clear, byte write and retention"); $finish;
  end
endmodule
