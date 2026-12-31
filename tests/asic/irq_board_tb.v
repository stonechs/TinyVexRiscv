`timescale 1ns/1ps
// Mirror the diagnostic top with GPIO write-enable as the IRQ source.
// +negative models the production IRQ image with the input held low.
module irq_board_tb;
  GSR GSR(1'b1);
  reg clk=0, reset=1, hold=1, cyc=0, we=1;
  reg [31:0] addr=0, data=0;
  wire [31:0] rdt;
  wire gpio_en;
  wire pin = $test$plusargs("negative") ? 1'b0 : gpio_en;
  always #10 clk=~clk;
  MuraxJtag dut(.io_mainClk(clk),.io_asyncReset(reset),.io_loaderHold(hold),
    .io_loaderCyc(cyc),.io_loaderWe(we),.io_loaderAdr(addr),.io_loaderDat(data),
    .io_loaderSel(4'hf),.io_loaderRdt(rdt),.io_gpioA_read(pin),
    .io_gpioA_write(),.io_gpioA_writeEnable(gpio_en),
    .io_jtag_tck(1'b0),.io_jtag_tdi(1'b0),.io_jtag_tms(1'b0));
  reg [31:0] image [0:3071];
  integer i,entries=0,returns=0,resumes=0,shifts=0,muls=0;
  integer negative;
  reg [31:0] epc;
  reg pending_resume=0;
  wire [31:0] pc=dut.system_cpu.execute_PC;
  wire [31:0] dpc=dut.system_cpu.decode_PC;
  wire take=dut.system_cpu.irqTake, leave=dut.system_cpu.irqLeave;
  wire valid=dut.system_cpu.execute_arbitration_isValid;
  reg [31:0] result[0:7];
  reg done=0;
  always @(posedge clk) if (!reset && !hold && !dut.resetCtrl_systemReset) begin
    if(take) begin
      if(pending_resume || dut.system_cpu.irqActive || !pin) $fatal(1,"bad entry");
      epc=dpc;
      entries=entries+1;
      if(dpc==32'h1084) shifts=shifts+1;
      else if(dpc==32'h10b0) muls=muls+1;
      else $fatal(1,"unexpected EPC %h entry %d",dpc,entries);
    end
    if(leave) begin
      if(!dut.system_cpu.irqActive || dut.system_cpu.irqTarget!==epc || dpc!==32'h58)
        $fatal(1,"bad MRET dpc %h epc %h",dpc,epc);
      returns=returns+1;
      pending_resume=1;
    end
    if(valid && pending_resume) begin
      if(pc!==epc || dut.system_cpu.irqActive) $fatal(1,"bad resume %h expected %h",pc,epc);
      pending_resume=0;
      resumes=resumes+1;
    end
    if(dut.system_cpuRamBus_cmd_valid && dut.system_dataMaster_cmd_payload_write &&
      dut.system_dataMaster_cmd_payload_address>=32'h2000 &&
      dut.system_dataMaster_cmd_payload_address<32'h2020 &&
      dut.system_dataMaster_cmd_payload_address[4:2]==0 &&
      dut.system_dataMaster_cmd_payload_data[31]) done=1;
  end
  task read_result(input integer n);
    begin
      #1; we=0; cyc=1; addr=32'h2000+4*n;
      @(posedge clk); #2; result[n]=rdt;
    end
  endtask
  initial begin
    negative=$test$plusargs("negative");
    $readmemh("irq_image.hex",image);
    repeat(10) @(posedge clk);
    for(i=0;i<3072;i=i+1) begin
      @(posedge clk); #1; cyc=1;we=1;addr=i*4;data=image[i];
    end
    @(posedge clk); #1;cyc=0;hold=0;
    repeat(5) @(negedge clk); reset=0;
    wait(done); #1; hold=1;cyc=0;
    for(i=0;i<8;i=i+1) read_result(i);
    $display("RAM %h %h %h %h %h %h %h %h",result[0],result[1],result[2],result[3],result[4],result[5],result[6],result[7]);
    if(negative) begin
      if(entries || returns || resumes || result[0]!==32'h80000001 ||
         result[1]!==1 || result[2]!==1 || result[3]!==0 || result[4]!==1 ||
         result[5]!==0 || result[6]!==0 || result[7]!==0)
        $fatal(1,"negative control failed entries=%0d returns=%0d",entries,returns);
    end else begin
      if(entries!=1024 || returns!=1024 || resumes!=1024 || shifts!=512 || muls!=512 ||
         result[0]!==32'h80000000 || result[1]!==1024 || result[2]!==0 ||
         result[3]!==1024 || result[4]!==1024 || result[5]!==1024 ||
         result[6]!==1024 || result[7]!==32'h00fffe00)
        $fatal(1,"loopback failed entries=%0d returns=%0d resumes=%0d shifts=%0d muls=%0d",entries,returns,resumes,shifts,muls);
    end
    $display("PASS negative=%0d entries=%0d returns=%0d resumes=%0d shift_EPC=%0d mul_EPC=%0d",negative,entries,returns,resumes,shifts,muls);
    $finish;
  end
  initial #50000000 $fatal(1,"timeout pc=%h entries=%0d",pc,entries);
endmodule
