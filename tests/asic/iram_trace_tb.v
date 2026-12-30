`timescale 1ns/1ps
// Drive the same stream of RV32I/Zmmul instructions into both cores.
// The number of wait cycles can differ. Compare accepted transactions
// and architectural effects in retirement order, not clock-for-clock.
module iram_trace_tb;
  GSR GSR(1'b1);
  reg clk=0,rst=1,ready=1,iready=1,iv=0;
  reg [31:0] inst=19,raw=0,op;
  integer seed=609,delayseed=741,dataSeed=770,cycles=0,waits=0,retired=0;
  integer writes=0,loads=0,stores=0;
  always #5 clk=~clk;
  VexRiscv dut(.io_mainClk(clk),.resetCtrl_systemReset(rst),.resetCtrl_mainClkReset(rst),
    .debug_bus_cmd_valid(1'b0),.iBus_cmd_ready(iready),.iBus_rsp_valid(iv),
    .iBus_rsp_payload_error(1'b0),.iBus_rsp_payload_inst(inst),.dBus_cmd_ready(ready),
    .dBus_rsp_ready(waits==1),.dBus_rsp_error(1'b0),.dBus_rsp_data(raw));
`ifdef OLD_FETCH
  always @(posedge clk) if (!rst) begin
`else
  always @(negedge clk) if (!rst) begin
    if (dut.iBus_cmd_valid && (dut.execute_arbitration_isValid || dut.memory_arbitration_isStuck))
      $fatal(1,"fetch overwrites live instruction");
`endif
    iv<=dut.iBus_cmd_valid && iready;
    if (dut.iBus_cmd_valid && iready) begin
      op=$urandom(seed);
      case($urandom(seed)%14)
        0,1,2,3,4: begin op[6:0]=3; if(op[14:12]>5 || op[13:12]==3) op[14:12]=0; end
        5: begin op[6:0]=7'h23; op[14:12]=$urandom(seed)%3; end
        6: op[6:0]=7'h6f;
        7: begin op[6:0]=7'h67; op[14:12]=0; end
        8: begin op[6:0]=7'h63; if(op[14:13]==1) op[13]=0; end
        9: begin op[6:0]=7'h33; op[31:25]=1; op[14]=0; end
        10: begin op[6:0]=7'h33; op[31:25]=0; end
        11: op[6:0]=7'h17;
        12: op[6:0]=7'h37;
        default: begin op[6:0]=7'h13; if(op[13:12]==1) op[31:25]=0; end
      endcase
      inst<=op;
    end
  end
  always @(posedge clk) if(!rst) begin
    cycles=cycles+1;
    if (cycles>250000) $fatal(1,"timeout");
    iready <= ($urandom(delayseed)%4)!=0;
    ready <= ($urandom(delayseed)%3)!=0;
    if(waits>0) waits<=waits-1;
    if(dut.dBus_cmd_valid && ready) begin
      if(dut.dBus_cmd_payload_wr) begin
        stores=stores+1;
        $display("S %h %h %h %h",dut.dBus_cmd_payload_address,dut.dBus_cmd_payload_size,
          dut.dBus_cmd_payload_data,dut.dBus_cmd_payload_mask);
      end else begin
        loads=loads+1; raw<=$urandom(dataSeed); waits<=1+$urandom(delayseed)%6;
        $display("L %h %h",dut.dBus_cmd_payload_address,dut.dBus_cmd_payload_size);
      end
    end
  end
  always @(negedge clk) if(!rst) begin
    if(dut.lastStageRegFileWrite_valid) begin
      if (!dut.memory_arbitration_isFiring) $fatal(1,"stray write");
      $display("W %h %h",dut.lastStageRegFileWrite_payload_address,dut.lastStageRegFileWrite_payload_data);
      writes=writes+1;
    end
    if(dut.memory_arbitration_isFiring) begin
      $display("R %h %h",dut.memory_PC,dut.memory_INSTRUCTION);
      retired=retired+1;
      if(retired==18000) begin
        if (cycles<100000 || loads<1000 || stores<100 || writes<2000) $fatal(1,"coverage");
        $display("PASS cycles=%0d retired=%0d loads=%0d stores=%0d writes=%0d",cycles,retired,loads,stores,writes);
        $finish;
      end
    end
  end
`ifdef CHECK_FEEDBACK
  // Model the board's one-cycle readPending tag separately from the
  // delayed data response used here to stress the CPU.
  reg boardPending=0;
  integer rising=0, falling=0, runningCycles=0, readEdges=0;
  wire nextRead = dut.dBus_cmd_valid && ready && !dut.dBus_cmd_payload_wr;
  always @(posedge clk) if(!rst) begin
    if(boardPending != nextRead) begin
      readEdges=readEdges+1;
      if(dut.execute_RUNNING || dut.execute_FazyShift_continue)
        $fatal(1,"readPending toggles during serial feedback");
    end
    boardPending <= nextRead;
  end
  always @(negedge clk) if(!rst) begin
    if(iv != (dut.iBus_cmd_valid && iready)) begin
      if(dut.execute_RUNNING !== 0) $fatal(1,"fetch response toggles during serial feedback");
      if(iv) falling=falling+1; else rising=rising+1;
    end
    if(iv && dut.lastStageRegFileWrite_valid) $fatal(1,"write after fetch changed DO");
    if(dut.execute_RUNNING) begin
      runningCycles=runningCycles+1;
      if(!dut.execute_arbitration_isValid || iv || dut.FazyPipeline_isLoad)
        $fatal(1,"invalid serial feedback state");
    end
  end
  final $display("GUARD rise=%0d fall=%0d active=%0d readEdges=%0d",rising,falling,runningCycles,readEdges);
`endif
  initial begin repeat(4) @(negedge clk); #1 rst=0; end
endmodule
