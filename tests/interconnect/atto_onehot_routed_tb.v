`timescale 1ns/1ps
// Functional test of Atto V7.0.8 one-hot routed nets, Gowin Education 1.9.11.03.
// Inject bus controls and peripheral samples. Leave the RAM output reset,
// SP arrays, and the routed read OR network connected. No SDF.
module routed_onehot;
  reg clk=0,ce=0,we=0,apb=0,tick=0,gpio=0;
  reg [31:0] word_in=0,count=0;
`ifdef ATTO_RTL_MUX
  // The mapper folds most readWord bits into the CPU load selectors.
  wire [31:0] result=dut.\murax/system_cpu/memory_FazyDBus_writeData ;
`else
  wire [31:0] result={dut.\murax/system_readWord ,dut.\murax/gowinLut_F };
`endif
  wire [31:0] ram=dut.system_spRam_io_bus_rsp_payload_data;
  wire [31:0] lo={16'b0,word_in[15:0]};
  wire [31:0] hi={16'b0,word_in[31:16]};
  integer i,checks=0;
  murax_tangnano4k_jtag dut(.clk27M(1'b0),.reset_n(1'b1),
    .tck_pad_i(1'b0),.tms_pad_i(1'b0),.tdi_pad_i(1'b0));
  task step;
    begin #20;clk=1;#20;clk=0;#20;end
  endtask
  task check(input [31:0] q,input [31:0] data);
    begin
      step();
      if(ram!==q || result!==data)
        $fatal(1,"step=%d ram=%h want=%h result=%h want=%h",checks,ram,q,result,data);
      checks=checks+1;
    end
  endtask
  initial begin
    force dut.sys_clk=clk;
    force dut.n144_4=1'b0;
    // Drive the inputs of the APB request decode (LUT3 8'h90).
    // The mapper can duplicate this decode into the SP reset LUT.
    force dut.loader_status[4]=1'b0;
    force dut.\murax/RegFilePlugin_regFile_spinal_port0 [31]=1'b0;
`ifdef ATTO_RTL_MUX
    // Select an aligned LW. Keep the entire mapped read path intact.
    force dut.\murax/FazyPipeline_saved =4'b0;
    force dut.\murax/system_cpu_dBus_cmd_payload_size =2'b10;
    force dut.\murax/system_cpu/execute_FazyMul_unit_addressLane =2'b0;
    // The mapped address net name depends on a Scala line number.
    force dut.\murax/system_spRam_io_clearOutput_s1 .I1=1'b0;
    force dut.\murax/system_spRam_io_clearOutput_s1 .I2=apb;
`elsif ATTO_FEEDBACK_MUX5
    // Same 8'h90 address/request decode, different routed input names.
    force dut.\murax/system_ramBus_cmd_valid_7 =1'b0;
    force dut.\murax/system_ramBus_cmd_valid_4 =apb;
`else
    force dut.\murax/system_ramBus_cmd_valid_6 =1'b0;
    force dut.\murax/system_ramBus_cmd_valid_5 =apb;
`endif
    force dut.\murax/system_ramBus_cmd_valid =ce;
    force dut.\murax/system_ramBus_cmd_payload_write =we;
    force dut.\murax/system_ramBus_cmd_payload_mask =4'hf;
    force dut.\murax/system_ramBus_cmd_payload_address =10'h123;
    force dut.\murax/system_spRam/gowinSp16 .DI=lo;
    force dut.\murax/system_spRam/gowinSp16_1 .DI=hi;
    force dut.\murax/system_timer_io_cycleCount =count;
    force dut.\murax/system_cycles =tick;
    force dut.\murax/system_gpio =gpio;
    repeat(4) step();
    for(i=0;i<128;i=i+1) begin
      word_in=$random;count=~word_in;
      ce=1;we=1;step();
      we=0;check(word_in,word_in);
      ce=0;check(word_in,word_in);
      apb=1;check(0,0);
      tick=1;check(0,count);
      tick=0;gpio=1;check(0,1);
      apb=0;gpio=0;ce=1;check(word_in,word_in);
    end
    $display("PASS routed SP and one-hot readback checks=%0d",checks);
    $finish;
  end
endmodule
