`timescale 1ns/1ps
module isa_tb #(parameter COUNT=1);
  GSR GSR(1'b1);
  reg clk=0, reset=1, hold=1, cyc=0, we=1;
  reg [31:0] addr=0, data=0;
  wire [31:0] rdt;
  always #10 clk=~clk;
  MuraxJtag dut(.io_mainClk(clk),.io_asyncReset(reset),.io_loaderHold(hold),
    .io_loaderCyc(cyc),.io_loaderWe(we),.io_loaderAdr(addr),.io_loaderDat(data),
    .io_loaderSel(4'hf),.io_loaderRdt(rdt),.io_gpioA_read(1'b0),
    .io_gpioA_write(),.io_gpioA_writeEnable(),
    .io_jtag_tck(1'b0),.io_jtag_tdi(1'b0),.io_jtag_tms(1'b0));
  reg [31:0] image [0:3072*COUNT-1];
  integer i, ticks, n;
  reg [31:0] status, testnum;
  wire done = dut.system_cpuRamBus_cmd_valid && dut.system_dataMaster_cmd_payload_write &&
    dut.system_dataMaster_cmd_payload_address==32'h2000 && dut.system_dataMaster_cmd_payload_data[31];
  initial begin
    $readmemh("images.hex",image);
    for(n=0;n<COUNT;n=n+1) begin
      reset=1; hold=1;
      repeat(10) @(posedge clk);
      for(i=0;i<3072;i=i+1) begin
        @(posedge clk); #1; cyc=1;we=1;addr=i*4;data=image[3072*n+i];
      end
      @(posedge clk); #1;cyc=0;hold=0;
      repeat(5) @(negedge clk); reset=0;
      ticks=0;
      @(posedge clk);
      while(done!==1'b1 && ticks<50000) begin
        @(posedge clk); ticks=ticks+1;
      end
      #1; hold=1; cyc=1; we=0; addr=32'h2000;
      @(posedge clk); #2; status=rdt; addr=32'h2008;
      @(posedge clk); #2; testnum=rdt; cyc=0;
      $display("CASE %0d %08h %08h %0d",n,status,testnum,ticks);
    end
    $finish;
  end
endmodule
