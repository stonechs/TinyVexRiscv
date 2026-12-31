`timescale 1ns/1ps
module tb;
reg [31:0] banks,opA,opB,acc,loadData;
reg [12:0] pc; reg [29:0] accHi; reg [1:0] accLo;
reg [5:0] phase;
reg rsp,pending;
wire rd_en,wr,fetch,adv,issue,store;
wire [4:0] ra,rb,rd;
wire [31:0] wb,result,busaddr,data,source;
wire [12:0] addr;
wire [1:0] size;
wire [5:0] state;
raw r(banks,pc,phase,rsp,opA,opB,acc,loadData,pending,rd_en,ra,rb,wr,rd,wb,fetch,addr,result,adv,issue,store,size,busaddr,data,source,state);
VexRiscv g(.iBus_rsp_payload_inst(banks),.iBus_rsp_valid(rsp),.iBus_rsp_payload_error(1'b0),
.iBus_cmd_ready(1'b1),.dBus_cmd_ready(1'b1),.dBus_rsp_ready(pending),
.dBus_rsp_data(loadData),.dBus_rsp_error(1'b0),.resetCtrl_systemReset(1'b0),
.resetCtrl_mainClkReset(1'b0),.io_mainClk(1'b0),.debug_bus_cmd_valid(1'b0),
.debug_bus_cmd_payload_wr(1'b0),.debug_bus_cmd_payload_address(8'b0),.debug_bus_cmd_payload_data(32'b0));
reg [5:0] nxt;
integer i,j,n=0;
reg [31:0] seed=32'h12345678;
function [31:0] rand32(input [31:0] x);
reg [31:0] y;
begin y=x^(x<<13); y=y^(y>>17); rand32=y^(y<<5); end
endfunction
task check;
begin
 if ({rd_en,ra,rb,wr,rd,wb,fetch,addr,result,adv,issue,store,size,busaddr,data,source} !==
     {g.decode_arbitration_isFiring,g._zz_execute_RS1,g._zz_execute_RS2,g.lastStageRegFileWrite_valid,
      g.lastStageRegFileWrite_payload_address,g.lastStageRegFileWrite_payload_data,g.iBus_cmd_fire,
      g.iBus_cmd_payload_pc[12:0],g.FazyPipeline_result,g.FazyPipeline_advance,g.dBus_cmd_valid,
      g.dBus_cmd_payload_wr,g.dBus_cmd_payload_size,g.dBus_cmd_payload_address,g.dBus_cmd_payload_data,g.storeSource}) begin
  $display("FAIL sample=%0d phase=%h rsp=%b banks=%h read=%b/%b ra=%h/%h rb=%h/%h wr=%b/%b rd=%h/%h wb=%h/%h fetch=%b/%b addr=%h/%h result=%h/%h adv=%b/%b issue=%b/%b store=%b/%b size=%h/%h bus=%h/%h data=%h/%h source=%h/%h",
  i,phase,rsp,banks,rd_en,g.decode_arbitration_isFiring,ra,g._zz_execute_RS1,rb,g._zz_execute_RS2,wr,g.lastStageRegFileWrite_valid,rd,g.lastStageRegFileWrite_payload_address,wb,g.lastStageRegFileWrite_payload_data,fetch,g.iBus_cmd_fire,addr,g.iBus_cmd_payload_pc[12:0],result,g.FazyPipeline_result,adv,g.FazyPipeline_advance,issue,g.dBus_cmd_valid,store,g.dBus_cmd_payload_wr,size,g.dBus_cmd_payload_size,busaddr,g.dBus_cmd_payload_address,data,g.dBus_cmd_payload_data,source,g.storeSource);
  $fatal(1,"mismatch");
 end
 if (!g.execute_arbitration_isValid) nxt=g.decode_arbitration_isFiring?6'h04:6'h00;
 else if(g.execute_arbitration_removeIt) nxt=0;
 else if(g.execute_FazyShift_continue) nxt={1'b1,g.execute_FazyShift_nextCount};
 else if(g.execute_arbitration_isFiring) nxt={5'h01,g.execute_REDIRECT};
 else nxt=phase;
 if(state !== nxt) $fatal(1,"state sample=%d got=%h expected=%h",i,state,nxt);
 n=n+1;
end
endtask
initial begin
 force g.execute_FazyShift_state=phase;
 force g.FazyFetch_base=pc;
 force g.FazyPipeline_upper=accHi;
 force g.FazyPipeline_lane=accLo;
 force g.RegFilePlugin_regFile_spinal_port0=opA;
 force g.RegFilePlugin_regFile_spinal_port1=opB;
 force g.DebugPlugin_haltIt=1'b0;
 force g.DebugPlugin_stepIt=1'b0;
 force g.decode_to_execute_DO_EBREAK=1'b0;
 force g._zz_FazyFetch_iBusRsp_stages_0_output_toEvent_m2sPipe_valid=1'b0;
 for(i=0;i<2048;i=i+1) begin
  seed=rand32(seed); banks=seed;
  seed=rand32(seed); opA=seed;
  seed=rand32(seed); opB=seed;
  seed=rand32(seed); acc=seed; accHi=seed>>2; accLo=seed;
  seed=rand32(seed); loadData=seed;
  seed=rand32(seed); pc=seed[12:0]; pending=seed[16]; rsp=seed[17];
  case(i%8) 0: phase=0; 1:phase=4; 2:phase=2; 3:phase=3; 4:phase=32; 5:phase=39; 6:phase=33; 7:phase=1; endcase
  #2; check;
 end
 $display("PASS %0d randomized vectors",n); $finish;
end
endmodule
