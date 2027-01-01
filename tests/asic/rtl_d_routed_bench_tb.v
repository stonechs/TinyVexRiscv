`timescale 1ns/1ps
module routed_bench_tb;
  murax_tangnano4k_jtag dut(.clk27M(1'b0),.reset_n(1'b1),.tck_pad_i(1'b0),.tms_pad_i(1'b0),.tdi_pad_i(1'b0));
  reg clk=0, reset=1;
  always #5 clk=~clk;
  always @(clk) force dut.sys_clk=clk;
`ifdef ISA_CASE
  // Drive the same SoC reset input as the RTL harness. Preserve the
  // synchronizer and release counter inside the mapped SoC.
  always @(reset) force dut.reset_sync=reset ? 2'b00 : 2'b11;
`else
  always @(reset) force dut.\murax/resetCtrl_systemReset =reset;
`endif
  reg [7:0] i0[0:2047],i1[0:2047],i2[0:2047],i3[0:2047];
  reg [7:0] d0[0:1023],d1[0:1023],d2[0:1023],d3[0:1023];
  integer i, ticks=0;
  wire wr=dut.\murax/system_ramBus_cmd_valid ;
  wire we=dut.\murax/system_ramBus_cmd_payload_write ;
  wire [11:2] adr=dut.\murax/system_ramBus_cmd_payload_address ;
  wire [31:0] dat={dut.\murax/system_spRam/gowinSp16_1 .DI[15:0],
                   dut.\murax/system_spRam/gowinSp16 .DI[15:0]};
  reg done=0;
`ifdef ISA_CASE
  integer report_tick;
`endif
  always @(posedge clk) if (!reset) begin
    ticks=ticks+1;
`ifdef ISA_CASE
    // Count from the first active rising edge, matching isa/isa_tb.v.
    if (!done && ((wr && we && adr==0 && dat[31]) || ticks==50001)) begin
      report_tick=ticks-1;
      done<=1;
    end
`else
    if(wr && we && adr==0 && dat[31]) done<=1;
`endif
    if(ticks>2500000) $fatal(1,"timeout ticks=%d",ticks);
  end
  reg [31:0] status,cycles,detail;
  initial begin
    $readmemh("i0.hex",i0); $readmemh("i1.hex",i1);
    $readmemh("i2.hex",i2); $readmemh("i3.hex",i3);
    $readmemh("d0.hex",d0); $readmemh("d1.hex",d1);
    $readmemh("d2.hex",d2); $readmemh("d3.hex",d3);
    #1;
    force dut.sys_clk=clk;
    force dut.loader_status=0;
`ifdef ISA_CASE
    force dut.reset_sync=2'b00;
`else
    force dut.\murax/resetCtrl_systemReset =reset;
`endif
    for(i=0;i<2048;i=i+1) begin
      dut.\murax/system_instructionRam/ram_ram_0 .ram_MEM[i*8+:8]=i0[i];
      dut.\murax/system_instructionRam/ram_ram_1 .ram_MEM[i*8+:8]=i1[i];
      dut.\murax/system_instructionRam/ram_ram_2 .ram_MEM[i*8+:8]=i2[i];
      dut.\murax/system_instructionRam/ram_ram_3 .ram_MEM[i*8+:8]=i3[i];
    end
    for(i=0;i<1024;i=i+1) begin
      dut.\murax/system_spRam/gowinSp16 .ram_MEM[i*16+:16]={d1[i],d0[i]};
      dut.\murax/system_spRam/gowinSp16_1 .ram_MEM[i*16+:16]={d3[i],d2[i]};
    end
    dut.\murax/system_instructionRam/ram_ram_0 .mc=1;
    dut.\murax/system_instructionRam/ram_ram_1 .mc=1;
    dut.\murax/system_instructionRam/ram_ram_2 .mc=1;
    dut.\murax/system_instructionRam/ram_ram_3 .mc=1;
    dut.\murax/system_spRam/gowinSp16 .mc=1;
    dut.\murax/system_spRam/gowinSp16_1 .mc=1;
    repeat(5) @(negedge clk);
    reset=0;
    wait(done);
    dut.\murax/system_instructionRam/ram_ram_0 .mc=1;
    dut.\murax/system_instructionRam/ram_ram_1 .mc=1;
    dut.\murax/system_instructionRam/ram_ram_2 .mc=1;
    dut.\murax/system_instructionRam/ram_ram_3 .mc=1;
    dut.\murax/system_spRam/gowinSp16 .mc=1;
    dut.\murax/system_spRam/gowinSp16_1 .mc=1;
    repeat(5) @(negedge clk);
    status={dut.\murax/system_spRam/gowinSp16_1 .ram_MEM[15:0],dut.\murax/system_spRam/gowinSp16 .ram_MEM[15:0]};
    cycles={dut.\murax/system_spRam/gowinSp16_1 .ram_MEM[31:16],dut.\murax/system_spRam/gowinSp16 .ram_MEM[31:16]};
    detail={dut.\murax/system_spRam/gowinSp16_1 .ram_MEM[47:32],dut.\murax/system_spRam/gowinSp16 .ram_MEM[47:32]};
`ifdef ISA_CASE
    $display("ISA %08h %08h %0d",status,detail,report_tick);
`else
    if(status!==32'h80000000 || cycles===0 || detail!==0)
      $fatal(1,"FAIL status=%h cycles=%h detail=%h ticks=%d",status,cycles,detail,ticks);
    $display("PASS benchmark cycles=%0d elapsed=%0d",cycles,ticks);
`endif
    $finish;
  end
endmodule
