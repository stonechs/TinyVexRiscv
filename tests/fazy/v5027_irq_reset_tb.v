`timescale 1ns/1ps
module irq_reset_tb;
 GSR GSR(.GSRI(1'b1));
 reg clk=0, rst=1, irq=0, valid=0;
 always #10 clk=~clk;
 wire iv,dv,wr;
 wire [31:0] pc,wd,da;
 reg [31:0] inst=32'h13;
 integer takes=0, leaves=0;
 VexRiscv dut(.io_mainClk(clk),.resetCtrl_systemReset(rst),.resetCtrl_mainClkReset(rst),
`ifdef ATTO_SHARED_LOAD
 .loadPending(1'b0),
`endif
 .areaInterrupt(irq),.iBus_cmd_ready(1'b1),.iBus_cmd_valid(iv),.iBus_cmd_payload_pc(pc),
 .iBus_rsp_valid(valid),.iBus_rsp_payload_error(1'b0),.iBus_rsp_payload_inst(inst),
 .debug_bus_cmd_valid(1'b0),.debug_bus_cmd_payload_wr(1'b0),.debug_bus_cmd_payload_address(8'd0),.debug_bus_cmd_payload_data(32'd0),
 .dBus_cmd_valid(dv),.dBus_cmd_ready(1'b1),.dBus_cmd_payload_wr(wr),.dBus_cmd_payload_address(da),
 .dBus_cmd_payload_data(wd),.dBus_rsp_ready(1'b0),.dBus_rsp_error(1'b0),.dBus_rsp_data(32'd0));
`ifdef ATTO_HELD_IRAM
 always @(negedge clk) begin
`else
 always @(posedge clk) begin
`endif
  valid<=iv;
  if(iv) case(pc)
   0:inst<=32'h00108093; // addi x1,x1,1
   4:inst<=32'hffdff06f; // jal x0,-4
   32:inst<=32'h00110113; // addi x2,x2,1
   36:inst<=32'h30200073; // mret
   default:inst<=32'h00000013;
  endcase
 end
 always @(posedge clk) begin
  if(!rst && dut.irqTake) takes<=takes+1;
  if(!rst && dut.irqLeave) leaves<=leaves+1;
 end
 task reset_check;
 begin
  repeat(5) @(negedge clk);
  if(dut.irqTarget!==13'h20 || dut.irqActive!==1'b0)
   $fatal(1,"reset target=%h active=%b",dut.irqTarget,dut.irqActive);
 end endtask
 // Sample at the clock edge to ignore combinational transitions between cycles.
 initial begin
  reset_check();
  rst=0;
  repeat(30) @(negedge clk);
  irq=1;
  do @(posedge clk); while (dut.irqTake !== 1'b1);
  @(negedge clk); irq=0;
  if(!dut.irqActive) $fatal(1,"entry failed");
  rst=1;
  reset_check();
  rst=0;
  repeat(30) @(negedge clk);
  irq=1;
  do @(posedge clk); while (dut.irqTake !== 1'b1);
  @(negedge clk); irq=0;
  do @(posedge clk); while (dut.irqLeave !== 1'b1);
  @(negedge clk);
  if(dut.irqTarget!==13'h20 || dut.irqActive!==1'b0)
   $fatal(1,"return target=%h active=%b",dut.irqTarget,dut.irqActive);
  repeat(10) @(negedge clk);
  if(takes!=2 || leaves!=1) $fatal(1,"counts %d %d",takes,leaves);
  $display("PASS IRQ reset while active, vector restored and subsequent entry/MRET");
  $finish;
 end
 initial #100000 $fatal(1,"IRQ reset timeout");
endmodule
