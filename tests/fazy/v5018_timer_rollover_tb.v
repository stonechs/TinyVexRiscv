`timescale 1ns/1ps
module timer_rollover_tb;
`ifndef TIMER_BITS
 `define TIMER_BITS 32
`endif
 localparam [31:0] MASK=32'hffffffff >> (32-`TIMER_BITS);
 GSR GSR(.GSRI(1'b1));
 reg clk=0,reset=1,sel=0,en=0,wr=0;
 reg [4:0] addr=24;
 wire ready,valid;
  wire [31:0] count,rd;
 always #5 clk=~clk;
 MuraxCompactTimer dut(.io_mainClk(clk),.resetCtrl_systemReset(reset),
 .io_bus_cmd_payload_address(addr),.io_bus_cmd_valid(sel && en),.io_bus_cmd_payload_write(wr),
 .io_bus_cmd_payload_data(32'd0),.io_bus_cmd_payload_mask(4'hf),
    .io_bus_cmd_ready(ready),.io_bus_rsp_valid(valid),.io_bus_rsp_payload_data(rd),.io_cycleCount(count));
 integer i,checks=0;
 reg [31:0] seed,expected;
 task inject(input [31:0] value);
 begin
  @(negedge clk);
  force dut.counter = value;
  #1; release dut.counter;
 end endtask
 task verify(input [31:0] value);
 begin
  @(posedge clk); #1;
  if(count!==value || ready!==1'b1 || valid!==(!reset && sel && en && !wr) ||
        (valid && rd!==(addr==24 ? value : 32'd0)))
    $fatal(1,"rollover check=%0d count=%h rd=%h expected=%h",checks,count,rd,value);
  checks=checks+1;
 end endtask
 initial begin
  repeat(3) @(negedge clk);
  reset=0; sel=1; en=1; wr=1; addr=0;
  @(negedge clk); sel=0; en=0; wr=0; addr=24;
  for(i=1;i<=8;i=i+1) begin
   seed=(32'hffffffff >> (32-4*i)) | 32'h12345678;
   inject(seed); expected=(seed+1) & MASK; verify(expected);
   inject(seed); sel=1; en=1; wr=1; addr=0;
   verify(0); sel=0; en=0; wr=0; addr=24;
   inject(seed); reset=1; verify(0); reset=0;
   sel=1; en=1; wr=1; addr=0;
   verify(0); sel=0; en=0; wr=0; addr=24;
  end
  $display("PASS timer rollover checks=%0d",checks); $finish;
 end
 initial #100000 $fatal(1,"timeout");
endmodule
