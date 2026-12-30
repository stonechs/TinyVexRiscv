`timescale 1ns/1ps
module pmb_cpu_tb;
  GSR GSR(.GSRI(1'b1));
  reg clk=0, rst=1, hold=1, cyc=0, we=1;
  reg [31:0] adr=0, dat=0;
  wire [31:0] rdt;
  always #10 clk=~clk;
  MuraxJtag dut(.io_mainClk(clk), .io_asyncReset(rst),
    .io_loaderHold(hold), .io_loaderCyc(cyc), .io_loaderWe(we),
    .io_loaderAdr(adr), .io_loaderDat(dat), .io_loaderSel(4'hf),
    .io_loaderRdt(rdt), .io_jtag_tms(1'b0), .io_jtag_tdi(1'b0),
    .io_jtag_tck(1'b0), .io_gpioA_read(1'b0), .io_debugMailbox());


  integer tick=0, last=0, commands=0, starts=0, reads=0;
  reg pending=0;
  reg [31:0] expected;
  always @(posedge clk) if (!rst && !hold && !dut.resetCtrl_systemReset) begin
    tick=tick+1;
    if (dut.system_dataMaster_rsp_valid !== pending)
      $fatal(1,"PMB response latency");
    if (pending && dut.system_dataMaster_rsp_payload_data !== expected)
      $fatal(1,"read %0d expected %h got %h",reads,expected,dut.system_dataMaster_rsp_payload_data);
    pending=0;
    if (dut.system_mmioValid) begin
      if (!dut.system_dataMaster_cmd_ready || !dut.system_cpu.execute_arbitration_isFiring)
        $fatal(1,"MMIO stalled in EX");
      if (commands && tick-last!=2) $fatal(1,"MMIO spacing %0d",tick-last);
      last=tick;
      commands=commands+1;
      if (dut.system_timer.start) starts=starts+1;
      if (!dut.system_dataMaster_cmd_payload_write) begin
        pending=1;
        reads=reads+1;
        case (reads)
          1: expected=2; // live counter two clocks after restart
          2,3: expected=1;
          4: expected=0;
          default: $fatal(1,"unexpected read");
        endcase
      end
    end
  end
  task put(input [31:0] op);
    begin @(posedge clk); #1; adr=adr+4; cyc=1; dat=op; end
  endtask
  initial begin
    adr=-4;
    repeat(10) @(posedge clk);
    put(32'he00000b7); // lui x1,0xe0000
    put(32'hf00001b7); // lui x3,0xf0000
    put(32'h00100213); // addi x4,x0,1
    put(32'h0000a023); // sw x0,0(x1)
    put(32'h0000a023); // restart
    put(32'h0180a103); // lw x2,24(x1)
    put(32'h0041a223); // sw x4,4(x3)
    put(32'h0041a283); // lw x5,4(x3)
    put(32'h0051a423); // sw x5,8(x3), use GPIO read result
    put(32'h0081a303); // lw x6,8(x3)
    put(32'h0001a223); // sw x0,4(x3)
    put(32'h0041a383); // lw x7,4(x3)
    put(32'h0000006f); // jal x0,0
    @(posedge clk); #1; cyc=0; hold=0;
    repeat(5) @(negedge clk); rst=0;
    repeat(180) @(posedge clk);
    #2;
    if (commands!=9 || starts!=2 || reads!=4 || dut.io_gpioA_write!==0 || dut.io_gpioA_writeEnable!==1)
      $fatal(1,"PMB coverage or GPIO state");
    $display("PASS CPU PMB commands=%0d starts=%0d reads=%0d spacing=2",commands,starts,reads);
    $finish;
  end
endmodule
