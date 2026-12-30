`timescale 1ns/1ps
// Run against both revisions and compare the traces. The instruction stream
// changes only after a fetch. Vary RAM wait times and inject dependent reads.
module cls_trace_tb;
  GSR GSR(1'b1);
  reg clk=0, reset=1, irsp=0, ready=0, drsp=0;
  reg [31:0] insn=32'h13, data=0, rnd=32'h50360002;
  integer n, pending=0, stores=0, loads=0, writes=0, stalls=0, jumps=0;
  wire fetch, cmd;
  wire [31:0] pc;
  VexRiscv dut(.io_mainClk(clk),.resetCtrl_systemReset(reset),
    .resetCtrl_mainClkReset(reset),.debug_bus_cmd_valid(1'b0),
    .iBus_cmd_ready(1'b1),.iBus_cmd_valid(fetch),.iBus_cmd_payload_pc(pc),
    .iBus_rsp_valid(irsp),.iBus_rsp_payload_inst(insn),.iBus_rsp_payload_error(1'b0),
    .dBus_cmd_ready(ready),.dBus_cmd_valid(cmd),.dBus_rsp_ready(drsp),
    .dBus_rsp_data(data),.dBus_rsp_error(1'b0));
  function [31:0] instruction(input [31:0] r, input [4:0] prev);
    reg [4:0] rs1,rs2,rd;
    reg [2:0] f;
    begin
      rs1=r[8]?prev:r[15:11]; rs2=r[20:16]; rd=r[25:21]; f=r[7:5];
      case(r[3:0])
        0,1: instruction={7'h01,rs2,rs1,1'b0,f[1:0],rd,7'h33};
        2,3: instruction={7'd0,rs2,rs1,f,rd,7'h33};
        4: instruction={7'h20,rs2,rs1,(r[4]?3'd5:3'd0),rd,7'h33};
        5,6: instruction={r[31:20],rs1,3'b000,rd,7'h13};
        7: instruction={1'b0,r[4]&f[2],5'd0,rs2,f[2],2'b01,rd,7'h13};
        8: instruction={r[31:12],rd,7'h37};
        9: instruction={r[31:12],rd,7'h17};
        10: instruction={r[31:25],rs2,rs1,1'b0,(f[1]?2'd2:f[1:0]),rd,7'h23};
        11,12: instruction={r[31:20],rs1,(f[1]?3'd2:f),rd,7'h03};
        13: instruction={r[31:25],rs2,rs1,(f[2]?f:{2'd0,f[0]}),rd,7'h63};
        14: instruction={r[31:12],rd,7'h6f};
        15: instruction={r[31:20],rs1,3'd0,rd,7'h67};
      endcase
    end
  endfunction
  always @(posedge clk) begin
    rnd <= {rnd[30:0],rnd[31]^rnd[21]^rnd[1]^rnd[0]};
    irsp <= fetch && !reset;
    if(fetch) insn <= instruction(rnd,insn[11:7]);
    ready <= rnd[9] || rnd[10];
    drsp <= pending==1;
    if(pending>0) pending <= pending-1;
    if(pending==1) data <= rnd;
    if(!reset && cmd && ready) begin
      if(dut.dBus_cmd_payload_wr) stores=stores+1;
      else begin
        if(pending!=0) $fatal(1,"overlapping loads");
        pending <= 1+rnd[27:26];
        loads=loads+1;
      end
    end
  end
  initial begin
    for(n=0;n<5008;n=n+1) begin
      reset=n<8;
      #5; clk=1; #4;
      if(!reset) begin
        if(^{fetch,cmd,dut.lastStageRegFileWrite_valid}===1'bx) $fatal(1,"unknown control %0d",n);
        if(fetch && ^pc===1'bx) $fatal(1,"unknown PC");
        if(cmd && ^{dut.dBus_cmd_payload_address,dut.dBus_cmd_payload_wr}===1'bx) $fatal(1,"unknown address");
        if(dut.lastStageRegFileWrite_valid) begin
          if(^{dut.lastStageRegFileWrite_payload_address,dut.lastStageRegFileWrite_payload_data}===1'bx)
            $fatal(1,"unknown write");
          writes=writes+1;
        end
        if(dut.rawStall) stalls=stalls+1;
        if(dut.FazyBranch_jumpInterface_valid) jumps=jumps+1;
        $display("%d F%b %h EX%b%b MEM%b RAW%b BUS%b %h %h RF%b %h",n,fetch,fetch?pc:0,
          dut.execute_arbitration_isValid,dut.execute_arbitration_isFiring,
          dut.memory_arbitration_isFiring,dut.rawStall,cmd,
          cmd?{dut.dBus_cmd_payload_wr,dut.dBus_cmd_payload_size,dut.dBus_cmd_payload_address}:35'b0,
          cmd&&dut.dBus_cmd_payload_wr?{dut.dBus_cmd_payload_mask,dut.dBus_cmd_payload_data,dut.storeSource}:52'b0,
          dut.lastStageRegFileWrite_valid,dut.lastStageRegFileWrite_valid?
            {dut.lastStageRegFileWrite_payload_address,dut.lastStageRegFileWrite_payload_data}:37'b0);
      end
      #1; clk=0;
    end
    if(stores<30 || loads<50 || stalls<100 || jumps<100 || writes<500) $fatal(1,"coverage");
    $display("PASS stores=%d loads=%d RAW=%d redirects=%d writes=%d",stores,loads,stalls,jumps,writes);
    $finish;
  end
endmodule
