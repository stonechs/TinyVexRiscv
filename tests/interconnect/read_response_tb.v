`timescale 1ns/1ps
// Drive the CPU side of the interconnect. Change the request at every
// available edge and keep APB requests stable during the setup cycle.
module read_response_tb;
`ifndef TIMER_BITS
 `define TIMER_BITS 32
`endif
  localparam [31:0] TIMER_SAMPLE=32'ha55a3cc3 & (32'hffffffff >> (32-`TIMER_BITS));
  reg clk=0, rst=1, hold=1, cyc=0, valid=0, wr=0;
  reg [31:0] addr=0, data=0;
  integer i, checks=0;
`ifdef FAZY_RF_PORTS
  GSR GSR(.GSRI(1'b1));
`endif
`ifdef FAZY_STORE_FACTOR
  wire [15:0] highWord = data[31:16];
`endif
  always #10 clk=~clk;
  MuraxJtag dut(.io_mainClk(clk), .io_asyncReset(rst),
    .io_loaderHold(hold), .io_loaderCyc(cyc), .io_loaderWe(1'b0),
    .io_loaderAdr(32'h2000), .io_loaderDat(32'd0), .io_loaderSel(4'hf),
    .io_jtag_tms(1'b0), .io_jtag_tdi(1'b0), .io_jtag_tck(1'b0), .io_gpioA_read(1'b0));

`ifdef FAZY_5023
  // Check the delayed selector against both the address map and the
  // original bridge response. Include setup, idle and write cycles.
  integer tags=0;
  reg apbHit, expectedTag, ramTag;
  always @(posedge clk) if (!rst && !dut.resetCtrl_systemReset) begin
`ifdef FAZY_NO_BOUNDS
    apbHit = addr[31];
`else
    apbHit = addr[31] && addr[30] && (addr[29] || addr[28]);
`endif
    expectedTag = valid && !wr && dut.system_dataMaster_cmd_ready && apbHit;
    ramTag = valid && !wr && dut.system_dataMaster_cmd_ready && !apbHit;
    #1;
`ifdef FAZY_ONEHOT_READ
    if (dut.system_apbCmdBus_rsp_valid !== expectedTag)
      $fatal(1,"APB tag mismatch addr=%h step=%d",addr,tags);
    if (expectedTag && dut.system_cpuRamBus_rsp_payload_data !== 32'b0)
      $fatal(1,"stale RAM data on APB read addr=%h step=%d",addr,tags);
    if (ramTag && dut.system_apbCmdBus_rsp_payload_data !== 32'b0)
      $fatal(1,"stale APB data on RAM read addr=%h step=%d",addr,tags);
`else
    if (dut.system_apbRead !== expectedTag ||
        dut.system_apbRead !== dut.system_apbCmdBus_rsp_valid)
      $fatal(1,"response tag mismatch addr=%h step=%d",addr,tags);
`endif
    tags=tags+1;
  end
`endif

  task beat(input [31:0] a, input w, input [31:0] d, input ready,
            input [31:0] expected);
    begin
      addr=a; wr=w; data=d;
      #2;
      if (dut.system_dataMaster_cmd_ready !== ready)
        $fatal(1,"ready mismatch addr=%h step=%d", a, checks);
      @(posedge clk); #2;
      if (dut.system_dataMaster_rsp_valid !== (valid && ready && !w))
        $fatal(1,"response mismatch addr=%h step=%d", a, checks);
      if (valid && ready && !w && dut.system_dataMaster_rsp_payload_data !== expected)
        $fatal(1,"data mismatch addr=%h got=%h expected=%h", a, dut.system_dataMaster_rsp_payload_data, expected);
      checks=checks+1;
      @(negedge clk);
    end
  endtask

  initial begin
    force dut.system_dataMaster_cmd_valid = valid;
    force dut.system_dataMaster_cmd_payload_address = addr;
    force dut.system_dataMaster_cmd_payload_write = wr;
    force dut.system_dataMaster_cmd_payload_data = data;
    force dut.system_dataMaster_cmd_payload_mask = 4'hf;
`ifdef FAZY_STORE_FACTOR
    force dut.system_cpu_storeSource = highWord;
    force dut.system_cpu_dBus_cmd_payload_size = 2'b10;
`endif
    force dut.system_timer_io_cycleCount = TIMER_SAMPLE;
    repeat(6) @(negedge clk);
    rst=0; hold=0;
    repeat(75) @(negedge clk);
    valid=1;
    beat('h2000,1,'h12345678,1,0);
    beat('h2004,1,'hfedcba98,1,0);
    beat('h2000,0,0,1,'h12345678);
    beat('h2004,0,0,1,'hfedcba98);
`ifdef FAZY_NO_BOUNDS
    beat('h1000,0,0,1,'h12345678);
    beat('h3000,1,'h12345678,1,0);
    beat('h2000,0,0,1,'h12345678);
`else
    beat('h1000,0,0,1,'hfedcba98);
`endif
    beat('hf0000004,1,1,0,0);
    beat('hf0000004,1,1,1,0);
`ifdef FAZY_ONEHOT_READ
    // All ones expose any uncleared bit. Follow a nonzero GPIO sample
    // with an all-zero RAM read, then confirm the cleared word survived.
    beat('h2008,1,32'hffffffff,1,0);
    beat('h200c,1,0,1,0);
    beat('h2008,0,0,1,32'hffffffff);
    beat('hf0000004,0,0,0,0);
    beat('hf0000004,0,0,1,1);
    beat('h200c,0,0,1,0);
    beat('h2008,0,0,1,32'hffffffff);
`endif
    for(i=0;i<32;i=i+1) begin
      beat('he0000018,0,0,0,0);
      beat('he0000018,0,0,1,TIMER_SAMPLE);
      beat('h2000,0,0,1,'h12345678);
      beat('hf0000004,0,0,0,0);
      beat('hf0000004,0,0,1,1);
      beat('hd0000018,0,0,0,0);
      beat('hd0000018,0,0,1,0);
      beat('he0000000,0,0,0,0);
      beat('he0000000,0,0,1,0);
      beat('h2004,0,0,1,'hfedcba98);
    end
`ifdef FAZY_5023
    // Walk all high nibbles. Keep each request stable through setup.
    for (i=0; i<64; i=i+1) begin
      valid = !i[5];
      wr = i[4];
      addr = {i[3:0], 28'h0002018};
      #2;
      if (valid && !dut.system_dataMaster_cmd_ready) @(negedge clk);
      @(negedge clk);
    end
    valid=1;
    if (tags < 390) $fatal(1,"insufficient response tag coverage: %d",tags);
    $display("PASS response tags=%0d",tags);
`endif
    hold=1; cyc=1; rst=1;
    repeat(5) beat('h2000,0,0,0,0);
    $display("PASS interconnect checks=%0d",checks);
    $finish;
  end
  initial #50000 $fatal(1,"timeout");
endmodule
