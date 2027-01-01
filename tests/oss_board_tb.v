// Simulate the board including the loader. Drive only the PLL and TAP hard macro outputs.
`timescale 1ns/1ps
module oss_board_tb;
  GSR GSR(1'b1);
  reg clk=0, locked=0, rst_n=0, tck=0, tdi=0, tap_tdi=0;
  reg shift=0, update=0, user1=1, user2=0, tdo=0;
  reg [32:0] sample;
  reg [7:0] status;
  integer k;
  always #19 clk=~clk;
  initial begin #3; forever #500 tck=~tck; end
  always @(posedge tck) tap_tdi <= tdi;
  always @(negedge tck) tdo <= user1 ? dut.tap.tdo_er1_i : dut.tap.tdo_er2_i;
  murax_tangnano4k_jtag dut(.clk27M(clk), .reset_n(rst_n));
  task scan(input [32:0] word);
    integer i;
    begin
      @(negedge tck); user1=1; user2=0; tdi=0;
      repeat(2) @(posedge tck); #1 shift=1;
      for(i=0;i<33;i=i+1) begin
        @(negedge tck); tdi=word[i];
        @(posedge tck); sample[i]=tdo;
      end
      @(negedge tck); shift=0;
      @(posedge tck); #1 update=1;
      @(posedge tck); #1 update=0;
      repeat(2) @(posedge tck);
    end
  endtask
  task check_status(input [7:0] expected);
    begin
      @(negedge tck); user1=0; user2=1; tdi=0;
      repeat(5) @(posedge tck); #1 shift=1;
      for(k=0;k<8;k=k+1) begin
        @(posedge tck); status[k]=tdo;
      end
      @(negedge tck); shift=0;
      if(status!==expected) $fatal(1,"USER2 got %h expected %h",status,expected);
    end
  endtask
  initial begin
    force dut.pll_inst.CLKOUT=clk;
    force dut.pll_inst.LOCK=locked;
    force dut.tap.tck_o=tck;
    force dut.tap.tdi_o=tap_tdi;
    force dut.tap.shift_dr_capture_dr_o=shift;
    force dut.tap.update_dr_o=update;
    force dut.tap.enable_er1_o=user1;
    force dut.tap.enable_er2_o=user2;
    repeat(8) @(negedge clk); rst_n=1;
    repeat(3) @(negedge clk); locked=1;
`ifndef GATE
    @(posedge clk); #2; if(dut.sys_rst!==1) $fatal(1,"early release");
    @(posedge clk); #2; if(dut.sys_rst!==0) $fatal(1,"release");
    @(negedge clk); #2 locked=0; #2;
    if(dut.sys_rst!==0) $fatal(1,"unexpected asynchronous PLL loss");
    @(posedge clk); #2; if(dut.sys_rst!==1) $fatal(1,"PLL loss not captured");
    locked=1; repeat(2) @(posedge clk); #2;
    if(dut.sys_rst!==0) $fatal(1,"relock");
    @(negedge clk); #2 rst_n=0; #2;
    if(dut.sys_rst!==1) $fatal(1,"external reset");
    rst_n=1;
`endif
    repeat(8) @(posedge clk);
    scan(33'h104000000); check_status(8'h10); // HOLD
    scan(33'h101000000); scan(33'h102000000);
    scan(33'h0000022b7); // lui x5, 2
    scan(33'h002900393); // addi x7, x0, 41
    scan(33'h000300313); // addi x6, x0, 3
    scan(33'h0026383b3); // mul x7, x7, x6
    scan(33'h00072a223); // sw x7, 4(x5)
    scan(33'h00000006f); // loop
    scan(33'h105000000); check_status(0); // RESUME
    repeat(2000) @(posedge clk);
    scan(33'h104000000); check_status(8'h10);
    scan(33'h101002004); scan(33'h103000000);
    scan(0);
    if(sample[31:0]!==123) $fatal(1,"CPU result at 0x2004 = %h",sample);
    $display("PASS USER1 program, run, RAM readback 123 and USER2 status");
    $finish;
  end
  initial #1500000 $fatal(1,"timeout");
endmodule
