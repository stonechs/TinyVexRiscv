`timescale 1ns/1ps
// Alternate linked JALR and rejected unlinked JALR. Change Decode after
// issue and again during MEM. Include negative offsets and a base carry.
module dsp_imm_tb;
  GSR GSR(1'b1);
  reg clk=0, reset=1, valid=0;
  reg [31:0] insn=32'h13, op, target, link;
  reg ready=1;
  wire [31:0] pc;
  wire request;
  integer i, count=0;
  VexRiscv dut(.io_mainClk(clk), .resetCtrl_systemReset(reset),
    .resetCtrl_mainClkReset(reset), .debug_bus_cmd_valid(1'b0),
    .iBus_cmd_ready(ready), .iBus_cmd_valid(request), .iBus_cmd_payload_pc(pc), .iBus_rsp_valid(1'b0),
    .iBus_rsp_payload_inst(32'h13), .iBus_rsp_payload_error(1'b0),
    .dBus_cmd_ready(1'b1), .dBus_rsp_ready(1'b0),
    .dBus_rsp_error(1'b0), .dBus_rsp_data(32'b0));
  task tick;
    begin #2; clk=1; #2; clk=0; #2; end
  endtask

  initial begin
    force dut.decode_INSTRUCTION=insn;
    force dut.decode_arbitration_isValid=valid;
    repeat (4) tick();
    reset=0; repeat (2) tick();
    for (i=0; i<4096; i=i+1) begin
      dut.RegFilePlugin_regFile[1]=32'hffff_f803;
      target=(32'hffff_f803 + {{20{i[11]}},i[11:0]}) & 32'h1ffc;
      op={i[11:0],5'd1,3'b000,4'b0000,i[0],7'h67};
      insn=op; valid=1; ready=1; #1;
      if (!dut.decode_arbitration_isFiring) $fatal(1,"issue blocked");
      tick();
      valid=0; insn=~op; ready=0; #1;
      link=dut.execute_PC+4;
      if (dut.execute_INSTRUCTION !== op || request !== !i[0] ||
          (!i[0] && pc !== target))
        $fatal(1,"EX imm=%h instruction=%h pc=%h want=%h",i,dut.execute_INSTRUCTION,pc,target);
      tick();
      insn=32'h13; #1;
      if (!dut.memory_arbitration_isFiring || !dut.FazyBranch_jumpInterface_valid ||
          request !== 1 || pc !== target ||
          dut.RegFilePlugin_regFile[1] !== (i[0] ? link : 32'hffff_f803))
        $fatal(1,"MEM imm=%h pc=%h want=%h x1=%h",i,pc,target,dut.RegFilePlugin_regFile[1]);
      tick();
      ready=1; #1;
      if (request !== 1 || pc !== target)
        $fatal(1,"retry imm=%h pc=%h want=%h",i,pc,target);
      tick();
      count=count+1;
    end
    $display("PASS DSP immediate JALR EX/MEM and fetch retry offsets=%0d",count);
    $finish;
  end
endmodule
