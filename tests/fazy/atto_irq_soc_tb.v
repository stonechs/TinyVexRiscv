`timescale 1ns/1ps
// Exercise the actual board RAM, interrupt synchronizer and PMB GPIO read.
// Adapted from AsicNano 67643c1e tests/asic/irq_state6_tb.v.
// The synchronized request arrives two clocks later. An older JAL
// redirects before IRQ entry, even when the fetch port is unbuffered.
module atto_irq_soc_tb;
  GSR GSR(1'b1);
  reg clk=0, reset=1, hold=1, cyc=0, pin=0;
  reg [31:0] addr=0, data=0;
  always #10 clk=~clk;
  MuraxJtag dut(.io_mainClk(clk), .io_asyncReset(reset), .io_loaderHold(hold),
    .io_loaderCyc(cyc), .io_loaderWe(1'b1), .io_loaderAdr(addr),
    .io_loaderDat(data), .io_loaderSel(4'hf), .io_gpioA_read(pin),
    .io_jtag_tck(1'b0), .io_jtag_tdi(1'b0), .io_jtag_tms(1'b0));
  task put(input [31:0] a, input [31:0] word);
    begin @(posedge clk); #1; cyc=1; addr=a; data=word; end
  endtask
  wire [31:0] pc = dut.system_cpu.execute_PC;
  wire valid = dut.system_cpu.execute_arbitration_isValid;
  wire take = dut.system_cpu.irqTake;
  wire leave = dut.system_cpu.irqLeave;
  integer entries=0, returns=0, resumed=0, reads=0, pulses=0;
  reg [31:0] epc;
  reg check_vector=0, check_resume=0, sample1=0, sample2=0;
  always @(posedge clk) begin
    if (reset || dut.resetCtrl_systemReset) begin
      sample1<=0; sample2<=0; check_vector<=0; check_resume<=0;
    end else begin
      sample1<=pin; sample2<=sample1;
      if (dut.system_cpu.areaInterrupt_buffercc_io_dataOut !== sample2)
        $fatal(1,"IRQ synchronizer latency");
      if (sample2) pulses=pulses+1;
      if ((take || leave) && (valid || dut.system_cpu.decode_arbitration_isFiring))
        $fatal(1,"issue during IRQ redirect");
      if (take) begin
        if (!sample2 || dut.system_cpu.irqActive) $fatal(1,"unexpected entry");
        entries=entries+1;
        epc=dut.system_cpu.decode_PC;
        check_vector<=1;
      end
      if (leave) begin
        if (!dut.system_cpu.irqActive || dut.system_cpu.irqTarget!==epc ||
            dut.system_cpu.decode_PC!==40) $fatal(1,"MRET/EPC mismatch");
        returns=returns+1;
        check_resume<=1;
      end
      if (valid && check_vector) begin
        if (pc!==32) $fatal(1,"bad vector %h",pc);
        check_vector<=0;
      end
      if (valid && check_resume) begin
        if (pc!==epc || dut.system_cpu.irqActive) $fatal(1,"resumed %h expected %h",pc,epc);
        resumed=resumed+1;
        check_resume<=0;
      end
      if (dut.system_mmioValid && !dut.system_dataMaster_cmd_payload_write) begin
        if (pc!==32 || !sample2 || dut.system_gpioACtrl.sample!==1'b1)
          $fatal(1,"GPIO missed synchronized input");
        reads=reads+1;
      end
    end
  end
  task interrupt_at(input [31:0] target, input [31:0] expected);
    integer prior;
    begin
      prior=resumed;
      wait(valid && pc==target); #2 pin=1;
      wait(reads>prior); #2 pin=0;
      wait(resumed>prior); #2;
      if (epc!==expected || dut.io_gpioA_write!==1'b1)
        $fatal(1,"EPC %h expected %h or GPIO readback failed",epc,expected);
    end
  endtask
  initial begin
    repeat(10) @(posedge clk);
    put(0,32'hf00001b7);     // lui x3,0xf0000
    put(4,32'h03c0106f);     // jal x0,0x1040
    put(32,32'h0001a283);    // lw x5,0(x3)
    put(36,32'h0051a223);    // sw x5,4(x3)
    put(40,32'h30200073);    // mret
    put('h1040,32'h00100093); // addi x1,x0,1
    put('h1044,32'h00f09113); // slli x2,x1,15
    put('h1048,32'h02109233); // mulh x4,x1,x1
    put('h104c,32'hff5ff06f); // jal x0,0x1040
    @(posedge clk); #1; cyc=0; hold=0;
    repeat(5) @(negedge clk); reset=0;
    // A one-cycle pulse is sampled, but this level IRQ has no event latch.
    wait(valid && pc=='h1044); #2 pin=1; @(posedge clk); #2 pin=0;
    // The synchronized pulse overlaps MULH in EX. Check it after that slot.
    wait(valid && pc=='h104c);
    if (entries!=0 || pulses!=1) $fatal(1,"unexpected pulse behavior");
    interrupt_at('h1044,'h104c); // resume at JAL
    interrupt_at('h1048,'h1040); // resume at the JAL target
    if (entries!=2 || returns!=2 || reads!=2 || resumed!=2) $fatal(1,"coverage");
    $display("PASS IRQ shift / MULH / high EPC / GPIO / MRET, entries=%0d returns=%0d",entries,returns);
    $finish;
  end
  initial #30000 $fatal(1,"timeout pc=%h entries=%0d reads=%0d",pc,entries,reads);
endmodule
