`timescale 1ns/1ps
module iram_valid_tb;
  GSR GSR(.GSRI(1'b1));
  reg clk=0, rst=1, hold=1, cyc=0, we=1;
  reg [31:0] adr=0, dat=0;
  wire [31:0] rdt;
  always #10 clk=~clk;
  MuraxJtag dut(.io_mainClk(clk), .io_asyncReset(rst | hold),
    .io_loaderHold(hold), .io_loaderCyc(cyc), .io_loaderWe(we),
    .io_loaderAdr(adr), .io_loaderDat(dat), .io_loaderSel(4'hf),
    .io_loaderRdt(rdt), .io_jtag_tms(1'b0), .io_jtag_tdi(1'b0),
    .io_jtag_tck(1'b0), .io_gpioA_read(1'b0), .io_debugMailbox());


  // The previous design registered the accepted request on the IRAM edge.
  // Compare at the consuming edge, including the loader/reset handover.
  reg accepted=0;
  reg [31:0] program_word [0:6];
  reg [31:0] requested_pc;
  integer i, requests=0, blocked=0, redirects=0, loads=0, starts=0;
  reg check_ex=0;
  always @(negedge clk) begin
    accepted <= !dut.resetCtrl_systemReset && dut.system_fetchRamEnable;
    requested_pc <= dut.system_cpu_iBus_cmd_payload_pc;
    if (dut.system_fetchRamEnable) begin
      if (hold || dut.system_cpu.execute_arbitration_isValid) $fatal(1,"illegal fetch");
      requests=requests+1;
    end else if (hold && !dut.resetCtrl_systemReset) blocked=blocked+1;
  end
  always @(posedge clk) begin
    if (!dut.resetCtrl_systemReset) begin
      if (dut.system_cpu.iBus_rsp_valid !== accepted || accepted === 1'bx)
        $fatal(1,"IRAM valid differs from sampled request at %t",$time);
      if (accepted) begin
        if (requested_pc > 24 || requested_pc == 20 ||
            dut.system_cpu.iBus_rsp_payload_inst !== program_word[requested_pc>>2])
          $fatal(1,"wrong fetch pc=%h data=%h",requested_pc,dut.system_cpu.iBus_rsp_payload_inst);
        if (requested_pc == 0) starts=starts+1;
        if (requested_pc == 24) redirects=redirects+1;
        if (requested_pc == 8) loads=loads+1;
      end
      // A memory command already in EX may stall when USER1 takes over.
      check_ex=accepted || (dut.system_cpu.execute_arbitration_isValid &&
                            dut.system_cpu.execute_arbitration_isStuck &&
                            !dut.system_cpu.execute_arbitration_removeIt);
      #1;
      if (!dut.resetCtrl_systemReset && dut.system_cpu.execute_arbitration_isValid !== check_ex)
        $fatal(1,"EX admission differs from preceding fetch");
    end
  end
  initial begin
    program_word[0]=32'h00100093; // addi x1,x0,1
    program_word[1]=32'h00102023; // sw x1,0(x0)
    program_word[2]=32'h00002103; // lw x2,0(x0)
    program_word[3]=32'h00110193; // addi x3,x2,1
    program_word[4]=32'h00208463; // beq x1,x2,+8
    program_word[5]=32'h00700213; // skipped
    program_word[6]=32'hfe9ff06f; // jal x0,-24
    repeat(10) @(posedge clk);
    for (i=0;i<7;i=i+1) begin
      @(posedge clk); #2; cyc=1; adr=i*4; dat=program_word[i];
    end
    @(posedge clk); #2; cyc=0; rst=0; hold=0;
    // Real USER1 hold is registered on the rising edge. Interrupt the
    // loop at different EX/MEM boundaries, then let reset expire.
    for (i=0;i<12;i=i+1) begin
      repeat(104+i) @(posedge clk);
      #2; hold=1;
      repeat(12) @(posedge clk);
      #2; hold=0;
    end
    repeat(150) @(posedge clk);
    if (starts<13 || redirects<25 || loads<25 || blocked<12 ||
        dut.system_cpu.RegFilePlugin_regFile[3] !== 2 ||
        dut.system_cpu.RegFilePlugin_regFile[4] !== 0)
      $fatal(1,"coverage or architectural state mismatch");
    $display("PASS IRAM requests=%0d blocked=%0d starts=%0d redirects=%0d loads=%0d",
             requests,blocked,starts,redirects,loads);
    $finish;
  end
endmodule
