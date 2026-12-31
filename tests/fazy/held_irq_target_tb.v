`timescale 1ns/1ps
// Exercise the actual held PC at the capture edge. No buffered fetch increment.
module irq_target_tb;
  GSR GSR(1'b1);
  reg clk=0, rst=1, active=0, level=0, stalled=0, redirect=0;
  reg [12:0] epc;
  reg [31:0] insn;
  integer i;
  wire [31:0] pc;
  VexRiscv dut(.io_mainClk(clk), .resetCtrl_systemReset(rst), .resetCtrl_mainClkReset(rst),
    .areaInterrupt(1'b0), .loadPending(1'b0), .iBus_cmd_ready(1'b1),
    .iBus_cmd_payload_pc(pc), .iBus_rsp_valid(1'b1), .iBus_rsp_payload_inst(insn),
    .iBus_rsp_payload_error(1'b0), .debug_bus_cmd_valid(1'b0),
    .dBus_cmd_ready(1'b1), .dBus_rsp_ready(1'b0), .dBus_rsp_error(1'b0));
  task tick;
    begin #5; clk=1; #5; clk=0; end
  endtask
  task check_cancel(input take, input leave);
    begin
      #1;
      if (dut.irqTake!==take || dut.irqLeave!==leave ||
          ((take || leave) && dut.decode_arbitration_isFiring!==0))
        $fatal(1,"bad IRQ cancellation at %h",epc);
    end
  endtask
  initial begin
    repeat (4) tick();
    rst=0;
    force dut.irqTarget=epc;
    force dut.irqActive=active;
    force dut.areaInterrupt_buffercc_io_dataOut=level;
    force dut.decode_arbitration_isStuck=stalled;
    force dut.FazyBranch_jumpInterface_valid=redirect;
    active=1;
    insn=32'h30200073;
    for (i=0;i<2048;i=i+1) begin
      epc=i<<2;
      level=i[0];
      redirect=1; check_cancel(0,0);
      redirect=0; stalled=1; check_cancel(0,0);
      stalled=0; check_cancel(0,1);
      tick();
      if (pc!=={19'd0,epc}) $fatal(1,"return %h expected %h",pc,epc);
    end
    for (i=0;i<32;i=i+1) begin
      insn=32'h30200073 ^ (32'd1<<i);
      check_cancel(0,0);
    end
    active=0; level=1; epc=13'h20;
    redirect=1; check_cancel(0,0);
    redirect=0; check_cancel(1,0);
    tick();
    if (pc!==32) $fatal(1,"bad IRQ vector %h",pc);
    $display("PASS held PC: 2048 returns, redirect priority, stalls and 32 MRET near misses");
    $finish;
  end
endmodule
