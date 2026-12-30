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


`ifdef ATTO_SHARED_LOW
  time fetched=0, rfRead=0;
`ifdef ATTO_ZERO_PRELOAD
  reg [31:0] exWord;
  reg exLow;
  always @(posedge clk) if (!rst && !hold && !dut.resetCtrl_systemReset &&
                             dut.system_cpu.execute_arbitration_isFiring) begin
    exWord <= dut.system_cpu.execute_INSTRUCTION;
    exLow <= dut.system_cpu.execute_FazyMul_unit.writeLow;
  end
`endif
  integer stores=0, decodes=0;
  integer pcChecks=0, timerChecks=0, rfChecks=0;
  always @(negedge clk) if (!rst && !hold && !dut.resetCtrl_systemReset) begin
    if (dut.system_fetchRamEnable) fetched=$time;
    if (dut.system_cpu.lastStageRegFileWrite_valid) begin
`ifdef ATTO_ZERO_PRELOAD
      if (dut.system_cpu.memory_INSTRUCTION !== exWord ||
          dut.system_cpu.execute_FazyMul_unit.writeLow !== exLow || exLow === 1'bx)
        $fatal(1,"Instruction or word select changed before RF write");
`endif
      if (!rfRead || $time-rfRead<30) $fatal(1,"RF half-cycle");
      rfChecks=rfChecks+1;
    end
  end
  always @(posedge clk) if (!rst && !hold && !dut.resetCtrl_systemReset) begin
    if (dut.system_ramBus_cmd_valid && dut.system_ramBus_cmd_payload_write) begin
      if (!fetched || $time-fetched<30) $fatal(1,"store too early");
      stores=stores+1;
    end
`ifdef ATTO_ZERO_PRELOAD
    if (dut.system_cpu.execute_FazyMul_unit.upper.CE !== dut.system_cpu.execute_arbitration_isFiring)
      $fatal(1,"DSP CE differs from EX firing");
    if (dut.system_cpu.execute_FazyMul_unit.upper.CE && (!fetched || $time-fetched<30))
      $fatal(1,"DSP C captured before 1.5T");
    if (!dut.system_cpu.execute_arbitration_isValid) decodes=decodes+1;
`else
    if (!dut.system_cpu.execute_arbitration_isValid && dut.system_cpu.execute_FazyMul_unit.advance) begin
      if (dut.system_cpu.execute_FazyMul_unit.bh !== 18'd0) $fatal(1,"A not zero at preload");
      decodes=decodes+1;
    end
`endif
    if (dut.system_cpu.FazyRegFile_read) rfRead=$time;
    if (dut.system_cpu.execute_arbitration_isFiring) begin
      if (!fetched || $time-fetched<30) $fatal(1,"PC half-cycle");
      pcChecks=pcChecks+1;
    end
    if (dut.system_timer.start) begin
      if (!fetched || $time-fetched<30) $fatal(1,"Timer half-cycle");
      timerChecks=timerChecks+1;
      $display("Timer age=%0d ns",$time-fetched);
    end
  end
`endif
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
`ifdef ATTO_SHARED_LOW
    if (dut.system_ramBus_cmd_valid && !dut.system_ramBus_cmd_payload_write) begin
      pending=1; expected=1;
    end
`endif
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
`ifdef ATTO_SHARED_LOW
    put(32'h00402023); // sw x4,0(x0)
    put(32'h00002403); // lw x8,0(x0)
    put(32'h01f41493); // slli x9,x8,31
    put(32'h02941533); // mulh x10,x8,x9
`endif
    put(32'h0000006f); // jal x0,0
    @(posedge clk); #1; cyc=0; hold=0;
    repeat(5) @(negedge clk); rst=0;
    repeat(180) @(posedge clk);
    #2;
    if (commands!=9 || starts!=2 || reads!=4 || dut.io_gpioA_write!==0 || dut.io_gpioA_writeEnable!==1)
      $fatal(1,"PMB coverage or GPIO state");
    $display("PASS CPU PMB commands=%0d starts=%0d reads=%0d spacing=2",commands,starts,reads);
`ifdef ATTO_SHARED_LOW
    if (!pcChecks || !rfChecks || timerChecks!=2) $fatal(1,"coverage");
    $display("PASS age >= 1.5T pc=%0d timer=%0d rf=%0d",pcChecks,timerChecks,rfChecks);
    if (stores!=1 || !decodes || dut.system_cpu.RegFilePlugin_regFile[8] !== 1 ||
        dut.system_cpu.RegFilePlugin_regFile[9] !== 32'h80000000 ||
        dut.system_cpu.RegFilePlugin_regFile[10] !== 32'hffffffff) $fatal(1,"DSP/RAM mismatch");
    $display("PASS stores=%0d idle_checks=%0d",stores,decodes);
`endif
    $finish;
  end
endmodule
