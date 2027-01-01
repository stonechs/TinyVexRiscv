`timescale 1ns/1ps
// Verify full-width link writeback even though instruction addresses wrap at 8 KiB.
module rvc_wrap_tb;
  GSR GSR(1'b1);
  reg clk=0, reset=1, hold=1, cyc=0;
  reg [31:0] addr=0, data=0;
  always #10 clk=~clk;
  MuraxJtag dut(.io_mainClk(clk), .io_asyncReset(reset), .io_loaderHold(hold),
    .io_loaderCyc(cyc), .io_loaderWe(1'b1), .io_loaderAdr(addr),
    .io_loaderDat(data), .io_loaderSel(4'hf), .io_gpioA_read(1'b0),
    .io_jtag_tck(1'b0), .io_jtag_tdi(1'b0), .io_jtag_tms(1'b0));
  task put(input [31:0] a, input [31:0] word);
    begin @(posedge clk); #1; cyc=1; addr=a; data=word; end
  endtask
  integer index=0;
  reg link=0;
  time nop_time;
  always @(negedge clk) if (!reset && index==3 && dut.system_cpu.lastStageRegFileWrite_valid!==0)
    $fatal(1,"C.NOP RF write");
  always @(negedge clk) if (!reset && dut.system_cpu.lastStageRegFileWrite_valid) begin
    if (dut.system_cpu.lastStageRegFileWrite_payload_address!==1 ||
        dut.system_cpu.lastStageRegFileWrite_payload_data!==32'h2000)
      $fatal(1,"bad wrap link");
    link=1;
  end
  always @(posedge clk) if (!reset && dut.system_cpu.execute_arbitration_isValid) begin
    case (index)
      0: if (dut.system_cpu.execute_PC!==0) $fatal(1,"reset PC");
      1: if (dut.system_cpu.execute_PC!==32'h1ffe) $fatal(1,"negative JAL");
      2: begin
        if (dut.system_cpu.execute_PC!==4 || !link) $fatal(1,"C.JAL wrap");
        if (dut.system_cpu.dBus_cmd_valid!==0 || dut.system_cpu.execute_REGFILE_WRITE_VALID!==0)
          $fatal(1,"C.NOP side effect");
        nop_time=$time;
      end
      3: begin
        if ($time-nop_time!=40) $fatal(1,"C.NOP did not take two cycles");
`ifdef EBREAK_DC
        if (dut.system_cpu.execute_PC!==6) $fatal(1,"C.NOP step");
        $display("PASS JAL -2, C.JAL wrap, 32-bit link, C.NOP (EBREAK output X)");
`else
        if (dut.system_cpu.execute_PC!==6 ||
            dut.system_cpu.execute_INSTRUCTION!==32'h00100073) $fatal(1,"C.EBREAK");
        $display("PASS JAL -2, C.JAL wrap, 32-bit link, C.NOP, C.EBREAK expansion");
`endif
        $finish;
      end
    endcase
    index=index+1;
  end
  initial begin
    repeat (10) @(posedge clk);
    put(0,32'hfffff06f); // jal x0,-2
    put(4,32'h90020001); // c.nop, c.ebreak
    put('h1ffc,32'h20190001); // c.nop, c.jal +6
    @(posedge clk); #1; cyc=0; hold=0;
    repeat (5) @(negedge clk); reset=0;
  end
  initial #10000 $fatal(1,"wrap timeout");
endmodule
