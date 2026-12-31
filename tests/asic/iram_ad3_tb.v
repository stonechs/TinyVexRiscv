// Diagnostic fixture for the two frozen 27 MHz V6.0.39 routes only.
// Reuse the existing boot monitor, including its IRAM and RF assertions.
`timescale 1ns/1ps
module iram_ad3_tb;
  routed_iram_tb tb();
  integer samples=0, held=0;
  reg old;
  always @(posedge tb.clk) if(!tb.reset) begin
    #5;
    if(tb.fetch) begin
      old=tb.pc[2];
      force tb.dut.\murax/system_cpu_storeSource [4]=1'b0;
      #3;
      if (tb.pc[2]!==old || tb.fetch!==1) $fatal(1,"bad zero");
      force tb.dut.\murax/system_cpu_storeSource [4]=1'b1;
      #3;
      if (tb.pc[2]!==old || tb.fetch!==1) $fatal(1,"bad one");
      release tb.dut.\murax/system_cpu_storeSource [4];
      samples=samples+1;
    end else if(tb.count) begin
      old=tb.pc[2];
      if(old===0) force tb.dut.\murax/system_ramBus_cmd_payload_address [2]=1'b1;
      else force tb.dut.\murax/system_ramBus_cmd_payload_address [2]=1'b0;
      @(negedge tb.clk);
      if(tb.fetch!==0) $fatal(1,"IRAM enabled during the hold test");
      #4;
      release tb.dut.\murax/system_ramBus_cmd_payload_address [2];
      held=held+1;
    end
  end
  final begin
    if (samples != 100 || held != 100) $fatal(1,"incomplete AD3 checks");
    $display("PASS AD3 samples=%0d held=%0d",samples,held);
  end
endmodule
