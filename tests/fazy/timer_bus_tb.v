`timescale 1ns/1ps
module timer_bus_tb;
  GSR GSR(.GSRI(1'b1));
  reg clk=0, reset=1, sel=0, en=0, wr=0;
  reg [4:0] addr=0;
  wire ready,valid;
  wire [31:0] counter,rd;
  integer i, checks=0;
  always #5 clk=~clk;
  MuraxCompactTimer timer(.io_mainClk(clk),.resetCtrl_systemReset(reset),
    .io_bus_cmd_payload_address(addr),.io_bus_cmd_valid(sel && en),.io_bus_cmd_payload_write(wr),
    .io_bus_cmd_payload_data(32'd0),.io_bus_cmd_payload_mask(4'hf),
    .io_bus_cmd_ready(ready),.io_bus_rsp_valid(valid),.io_bus_rsp_payload_data(rd),.io_cycleCount(counter));
  task check(input [31:0] expected);
    begin
      @(posedge clk); #1;
      if(counter!==expected || ready!==1'b1 || valid!==(!reset && sel && en && !wr) ||
        (valid && rd!==(addr==24 ? expected : 32'd0)))
        $fatal(1,"timer check %0d got %h rd %h expected %h",checks,counter,rd,expected);
      checks=checks+1;
    end
  endtask
  initial begin
    repeat(5) check(0);
    reset=0; repeat(3) check(0);
    sel=1; wr=1; check(0); en=1; check(0);
    addr=24; check(1); wr=0;
    for(i=2;i<65536;i=i+1) check(i);
    addr=0; wr=1; check(0); en=0; check(1);
    reset=1; check(0); reset=0; check(0);
    $display("PASS timer checks=%0d",checks); $finish;
  end
  initial #1000000 $fatal(1,"timeout");
endmodule
