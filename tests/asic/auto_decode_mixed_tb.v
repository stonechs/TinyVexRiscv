`timescale 1ns/1ps
module mixed_tb;
 GSR GSR(1'b1);
 reg clk=0,reset=1,hold=1,cyc=0;
 reg [31:0] adr=0,dat=0;
 always #10 clk=~clk;
 MuraxJtag dut(.io_mainClk(clk),.io_asyncReset(reset),.io_loaderHold(hold),
  .io_loaderCyc(cyc),.io_loaderWe(1'b1),.io_loaderAdr(adr),.io_loaderDat(dat),
  .io_loaderSel(4'hf),.io_gpioA_read(32'd0),.io_jtag_tck(1'b0),.io_jtag_tdi(1'b0),.io_jtag_tms(1'b0));
 reg [31:0] rom[0:6143];
 integer i,retired=0;
 reg link2=0,link4=0,product=0;
 always @(negedge clk) if(!reset && dut.system_cpu.lastStageRegFileWrite_valid) begin
  $display("W %h %h",dut.system_cpu.lastStageRegFileWrite_payload_address,dut.system_cpu.lastStageRegFileWrite_payload_data);
  if(dut.system_cpu.lastStageRegFileWrite_payload_address==1 && dut.system_cpu.lastStageRegFileWrite_payload_data=='h3a) link2=1;
  if(dut.system_cpu.lastStageRegFileWrite_payload_address==1 && dut.system_cpu.lastStageRegFileWrite_payload_data=='h52) link4=1;
  if(dut.system_cpu.lastStageRegFileWrite_payload_address==12 && dut.system_cpu.lastStageRegFileWrite_payload_data==18) product=1;
  if(dut.system_cpu.lastStageRegFileWrite_payload_address==5 && dut.system_cpu.lastStageRegFileWrite_payload_data==32'h80000001) $fatal(1,"program failure");
  if(dut.system_cpu.lastStageRegFileWrite_payload_address==5 && dut.system_cpu.lastStageRegFileWrite_payload_data==32'h80000000) begin
   if(!link2 || !link4 || !product || retired<20) $fatal(1,"coverage");
   $display("PASS mixed RVC link2 link4 multiply shifts branch retired=%0d",retired); $finish;
  end
 end
 always @(posedge clk) if(!reset && dut.system_cpu.memory_arbitration_isFiring) begin
  $display("R %h",dut.system_cpu.memory_PC); retired=retired+1;
 end
 initial begin
  $readmemh("images.hex",rom);
  repeat(10) @(posedge clk);
  for(i=0;i<35;i=i+1) begin @(posedge clk); #1; cyc=1; adr=4*i; dat=rom[3072+i]; end
  @(posedge clk); #1;cyc=0;hold=0;
  repeat(5) @(negedge clk);reset=0;
 end
 initial #200000 $fatal(1,"mixed timeout");
endmodule
