`timescale 1ns/1ps
module benchmark_ram_tb;
  GSR GSR(.GSRI(1'b1));
  reg clk=0, rst=1, hold=1, cyc=0, we=1, done=0;
  reg [31:0] adr=0, dat=0;
  wire [31:0] rdt;
  reg [7:0] d0[0:1023], d1[0:1023], d2[0:1023], d3[0:1023];
  reg [7:0] i0[0:2047], i1[0:2047], i2[0:2047], i3[0:2047];
  reg [31:0] status, cycles, detail;
  integer i;
  always #10 clk=~clk;
  MuraxJtag dut(.io_mainClk(clk), .io_asyncReset(rst),
    .io_loaderHold(hold), .io_loaderCyc(cyc), .io_loaderWe(we),
    .io_loaderAdr(adr), .io_loaderDat(dat), .io_loaderSel(4'hf),
    .io_loaderRdt(rdt), .io_jtag_tms(1'b0), .io_jtag_tdi(1'b0),
    .io_jtag_tck(1'b0), .io_gpioA_read(1'b0), .io_debugMailbox());

  // Observe the CPU's final status store to decide when to emulate host hold.
  always @(posedge clk)
    if (!rst && !hold && dut.system_ramBus_cmd_valid &&
        dut.system_ramBus_cmd_payload_write &&
        dut.system_ramBus_cmd_payload_address == 32'h2000 &&
        (|dut.system_ramBus_cmd_payload_data[31:30]))
      done <= 1;

  // Independent binary counter checks the reset delay, including re-entry
  // during loader HOLD. Both implementations share the input synchronizer.
  reg [5:0] reset_count = 0;
  always @(posedge clk) begin
    if (dut.resetCtrl_mainClkResetUnbuffered !== (reset_count != 63))
      $fatal(1,"Reset delay changed at step %0d", reset_count);
    if (dut.io_asyncReset_buffercc_io_dataOut) reset_count <= 0;
    else if (reset_count != 63) reset_count <= reset_count + 1'b1;
  end

  // A read response uses the previous MMIO selection and the live counter.
  // Check the word on both CPU clock edges, including a change of device.
  reg check_mmio=0, check_cycles=0;
  reg [31:0] check_gpio=0;
  integer mmio_checks=0;
  reg reported=0;
  always @(posedge clk) begin
    check_mmio <= !rst && !hold && dut.system_mmioValid && !dut.system_dataMaster_cmd_payload_write;
    check_cycles <= dut.system_timerHit && dut.system_regIndex == 6;
    check_gpio <= dut.system_gpioHit ? {31'd0,dut.system_gpioACtrl.sample} : 0;
    if (!rst && !hold && dut.system_mmioValid && !dut.system_dataMaster_cmd_ready)
      $fatal(1,"Unexpected peripheral wait");
    if (!rst && !hold && check_mmio) begin
      mmio_checks <= mmio_checks + 1;
      if (!dut.system_dataMaster_rsp_valid || dut.system_dataMaster_rsp_payload_data !==
          (check_cycles ? dut.system_timer_io_cycleCount :
           check_gpio))
        $fatal(1,"MMIO read mismatch at response");
    end
    if (done && !hold && !reported && mmio_checks != 0) begin
      $display("MMIO checked reads=%0d",mmio_checks);
      reported <= 1;
    end
  end
  always @(negedge clk) if (!rst && !hold && check_mmio) begin
    if (!dut.system_dataMaster_rsp_valid || dut.system_dataMaster_rsp_payload_data !==
        (check_cycles ? dut.system_timer_io_cycleCount :
         check_gpio))
      $fatal(1,"MMIO read mismatch at RF write edge");
  end


`ifdef ATTO_RVC
  integer compressedRetired=0;
`endif
  integer ticks=0, retired=0;
`ifdef FAZY_MEM_ALU
  integer exValid=0;
`else
  integer raw=0, dspRaw=0;
  // The encoded MEM tag keeps only rd and the load format. Mirror the
  // instruction on the same enable for profiling, outside the DUT.
  reg [31:0] profile_insn;
  always @(posedge clk)
    if (!dut.system_cpu.memory_arbitration_isStuck)
      profile_insn <= dut.system_cpu.execute_INSTRUCTION;
`endif
  reg active=0;
  always @(posedge clk) if (!rst && !hold && !done) begin
    if (active) begin
      ticks=ticks+1;
`ifdef ATTO_RVC
      if (dut.system_cpu.memory_arbitration_isFiring && dut.system_instructionRam_io_cpuData[1:0] != 3)
        compressedRetired=compressedRetired+1;
`endif
      if (dut.system_cpu.memory_arbitration_isFiring) retired=retired+1;
`ifdef FAZY_MEM_ALU
      if (dut.system_cpu.serialStall && dut.system_cpu.memory_arbitration_isValid)
        $fatal(1,"overlapping EX and MEM at tick %0d",ticks);
      if (dut.system_cpu.serialStall) exValid=exValid+1;
`else
      if (dut.system_cpu.rawStall) begin
        raw=raw+1;
        if ((profile_insn[6:0]==7'h33 && profile_insn[31:25]==1) ||
           ((profile_insn[6:0]==7'h33 || profile_insn[6:0]==7'h13)
             && profile_insn[13:12]==1)) dspRaw=dspRaw+1;
      end
`endif
    end
    if (dut.system_timerHit && !dut.system_dataMaster_cmd_payload_write && dut.system_regIndex == 6) begin
`ifdef FAZY_MEM_ALU
`ifdef ATTO_RVC
      if (active) $display("RVC retired=%0d",compressedRetired);
`endif
      if (active) $display("PROFILE ticks=%0d retired=%0d exValid=%0d",ticks,retired,exValid);
`else
      if (active) $display("PROFILE ticks=%0d retired=%0d raw=%0d dspRaw=%0d",ticks,retired,raw,dspRaw);
`endif
      active <= !active;
    end
  end

`ifdef ATTO_HELD_IRAM
  // Compare the actual RAM outputs at EX and immediately before RF write.
  reg [31:0] issued;
`ifdef ATTO_RVC
  reg [31:0] expanded;
`endif
  always @(negedge clk) if (!rst && !hold && !dut.resetCtrl_systemReset) begin
    if (dut.system_fetchRamEnable && dut.system_iramAddress[12:2] !== dut.system_cpu_iBus_cmd_payload_pc[12:2])
      $fatal(1,"Physical IRAM fetch differs from architectural PC");
    if (dut.system_cpu.execute_arbitration_isValid) begin
      issued <= dut.system_instructionRam_io_cpuData;
`ifdef ATTO_RVC
      expanded <= dut.system_cpu.execute_INSTRUCTION;
      if (dut.system_fetchRamEnable ||
          (dut.system_instructionRam_io_cpuData[1:0] == 3 && dut.system_instructionRam_io_cpuData !== dut.system_cpu.execute_INSTRUCTION))
`else
      if (dut.system_fetchRamEnable || dut.system_instructionRam_io_cpuData !== dut.system_cpu.execute_INSTRUCTION)
`endif
        $fatal(1,"IRAM changed during EX");
    end
    if (dut.system_cpu.memory_arbitration_isValid &&
        (dut.system_instructionRam_io_cpuData !== issued ||
`ifdef ATTO_RVC
         dut.system_cpu.memory_INSTRUCTION !== expanded ||
`endif
         dut.system_fetchRamEnable !== dut.system_cpu.memory_arbitration_isFiring))
      $fatal(1,"IRAM lifetime or read enable mismatch at writeback");
  end
`endif

  // Drive after the loader's rising edge. Avoid racing either RAM port.
  task drive_loader;
    begin @(posedge clk); #1; end
  endtask

  task read_word(input [31:0] address, output [31:0] value);
    begin
      drive_loader(); adr=address; cyc=1; we=0;
      repeat (3) drive_loader();
      value=rdt;
      cyc=0;
    end
  endtask

  initial begin
    #1;
    $readmemh("i0.hex", i0); $readmemh("i1.hex", i1);
    $readmemh("i2.hex", i2); $readmemh("i3.hex", i3);
    // Exercise the same port as USER1 on both memories.
    for (i=0; i<2048; i=i+1) begin
      drive_loader(); cyc=1; adr=4*i; dat={i3[i],i2[i],i1[i],i0[i]};
    end
    $readmemh("d0.hex", d0); $readmemh("d1.hex", d1);
    $readmemh("d2.hex", d2); $readmemh("d3.hex", d3);
    for (i=0; i<1024; i=i+1) begin
      drive_loader(); cyc=1; adr=32'h2000+4*i; dat={d3[i],d2[i],d1[i],d0[i]};
    end
    drive_loader(); cyc=0; hold=0;
    repeat (5) @(negedge clk); rst=0;
    wait(done);
    repeat (5) @(negedge clk);
    hold=1; rst=1;
    read_word(32'h2000, status);
    read_word(32'h2004, cycles);
    read_word(32'h2008, detail);
    if ($test$plusargs("DIRECTED")) begin
      if (status !== 32'h80000001)
        $fatal(1, "Directed result failed: status=%h", status);
      $display("PASS benchmark cycles=1");
    end else begin
      if (status !== 32'h80000000 || cycles === 0 || detail !== 0)
        $fatal(1, "RAM result failed: status=%h cycles=%h detail=%h", status, cycles, detail);
      $display("PASS benchmark cycles=%0d", cycles);
    end
    $finish;
  end
  initial begin #2000000000; $fatal(1, "Benchmark timeout"); end
endmodule
