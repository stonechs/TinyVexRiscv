`timescale 1ns/1ps
// Starting one tick before each 16-bit carry tests all high digit patterns.
module timer_split_tb;
  GSR GSR(.GSRI(1'b1));
  reg clk=0, reset=1, start=0;
  reg [31:0] seed;
  integer i;
  wire [31:0] count, rd;
  always #5 clk = !clk;
  MuraxCompactTimer dut(.io_mainClk(clk), .resetCtrl_systemReset(reset),
    .io_apb_PADDR(start ? 5'd0 : 5'd24), .io_apb_PSEL(1'b1),
    .io_apb_PENABLE(1'b1), .io_apb_PWRITE(start), .io_apb_PWDATA(32'd0),
    .io_apb_PRDATA(rd), .io_cycleCount(count));
  task check(input [31:0] want);
    begin
      @(posedge clk); #1;
      if (count !== want || rd !== want)
        $fatal(1, "seed=%h count=%h rd=%h want=%h", seed, count, rd, want);
    end
  endtask
  initial begin
    repeat (3) @(negedge clk);
    reset=0; start=1; check(0); start=0;
    for (i=0; i<65536; i=i+1) begin
      @(negedge clk);
      seed={i[15:0],16'hfffe};
      force dut.counter = seed;
      #1; release dut.counter;
      check(seed+1);
      check(seed+2);
      check(seed+3);
    end
    $display("PASS high words=65536 carry sequence checks=196608");
    $finish;
  end
  initial #3000000 $fatal(1, "timeout");
endmodule
