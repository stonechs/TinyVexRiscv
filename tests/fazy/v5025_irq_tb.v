`timescale 1ns/1ps
module irq_tb;
`ifdef FAZY_5027
 `define IRQ_TARGET dut.irqTarget
 `define IRQ_TAKE dut.irqTake
 `define IRQ_LEAVE dut.irqLeave
 `define IRQ_ACTIVE dut.irqActive
`else
 `define IRQ_TARGET dut._zz_FazyFetch_jump_pcLoad_payload_5
 `define IRQ_TAKE dut.when_FazyFetch_l122
 `define IRQ_LEAVE dut.when_FazyFetch_l126
 `define IRQ_ACTIVE dut._zz_when_FazyFetch_l122
`endif
 GSR GSR(.GSRI(1'b1));
 reg clk=0, rst=1, irq=0; always #10 clk=~clk;
 wire iv,dv,wr; wire [31:0] pc,wd,da;
 reg [31:0] inst=32'h13,ram=0,rd=0;
 reg rsp;
 integer cycle=0,stores=0,entered=0,exited=0,retired=0,triggers=0,stall=0,hazard=0,branches=0;
 reg irsp=0; integer fetchstall=0;
 `ifdef FETCH_STALL
 wire iready=(cycle%11!=3)&&(cycle%11!=4)&&(cycle%11!=5);
 `else
 wire iready=1;
 `endif

 reg [31:0] nextpc=0;
 reg [31:0] reference_ex_pc;
 always @(posedge clk) if(!dut.execute_arbitration_isStuck) reference_ex_pc <= dut.decode_PC;
 always @(negedge clk) if(!rst && dut.execute_arbitration_isValid && dut.execute_PC !== reference_ex_pc)
   $fatal(1,"EX PC mismatch got=%h expected=%h decode=%h",dut.execute_PC,reference_ex_pc,dut.decode_PC);
 reg [12:0] expected_epc;
 reg check_epc=0;
 wire ready=(cycle%7!=3)&&(cycle%7!=4);
 VexRiscv dut(.io_mainClk(clk),.resetCtrl_systemReset(rst),.resetCtrl_mainClkReset(rst),
`ifdef ATTO_SHARED_LOAD
 .loadPending(rsp),
`endif
 .areaInterrupt(irq),.iBus_cmd_ready(iready),.iBus_cmd_valid(iv),.iBus_cmd_payload_pc(pc),
 .iBus_rsp_valid(irsp),.iBus_rsp_payload_error(1'b0),.iBus_rsp_payload_inst(inst),
 .debug_bus_cmd_valid(1'b0),.debug_bus_cmd_payload_wr(1'b0),.debug_bus_cmd_payload_address(8'd0),.debug_bus_cmd_payload_data(32'd0),
 .dBus_cmd_valid(dv),.dBus_cmd_ready(ready),.dBus_cmd_payload_wr(wr),.dBus_cmd_payload_address(da),
 .dBus_cmd_payload_data(wd),.dBus_rsp_ready(rsp),.dBus_rsp_error(1'b0),.dBus_rsp_data(rd));
 always @(posedge clk) begin
   cycle<=cycle+1;
 end
`ifdef ATTO_HELD_IRAM
 always @(negedge clk) begin
`else
 always @(posedge clk) begin
`endif
   irsp<=iv && iready;
   if(iv && iready) case(pc)
     0:inst<=32'h00000093;
     4:inst<=32'h00108093;
     8:inst<=32'h00102023;
     12:inst<=32'h00002103;
     16:inst<=32'h00110193;
     20:inst<=32'hff1ff06f;
     32:inst<=32'h00120213;
     36:inst<=32'h30200073;
     default:inst<=32'h00000013;
   endcase
 end
 always @(posedge clk) begin
   rsp<=!rst && dv && ready && !wr;
   if(dv && ready && !rst) begin
     if(da!==0) $fatal(1,"bad address %h",da);
     if(wr) begin
       if(wd!==stores+1) $fatal(1,"duplicate/lost store %h expected %h",wd,stores+1);
       stores<=stores+1; ram<=wd;
     end else rd<=ram;
   end
   if(!rst) begin
`ifdef FAZY_5027
     if(!`IRQ_ACTIVE && `IRQ_TARGET !== 13'h20) $fatal(1,"IRQ vector not restored");
`endif
     if(check_epc && `IRQ_TARGET!==expected_epc) $fatal(1,"bad saved EPC");
     check_epc<=`IRQ_TAKE;
     if(`IRQ_TAKE) expected_epc<=dut.decode_PC[12:0];
     if(dut.areaInterrupt_buffercc_io_dataOut && !iready) fetchstall<=fetchstall+1;
     if(dut.areaInterrupt_buffercc_io_dataOut && dv && !ready) stall<=stall+1;
`ifdef FAZY_MEM_ALU
     if(dut.areaInterrupt_buffercc_io_dataOut && dut.serialStall) hazard<=hazard+1;
`else
     if(dut.areaInterrupt_buffercc_io_dataOut && dut.rawStall) hazard<=hazard+1;
`endif
     if(dut.areaInterrupt_buffercc_io_dataOut && dut.FazyBranch_jumpInterface_valid) branches<=branches+1;
     if(`IRQ_TAKE) begin
       if(`IRQ_ACTIVE || dut.FazyBranch_jumpInterface_valid || dut.decode_arbitration_isStuck) $fatal(1,"unsafe interrupt");
       entered<=entered+1;
     end
     if(`IRQ_LEAVE) begin
       if(!`IRQ_ACTIVE || dut.FazyBranch_jumpInterface_valid || dut.decode_arbitration_isStuck) $fatal(1,"unsafe return");
       exited<=exited+1;
     end
     if(dut.execute_arbitration_isFiring) begin
       if(dut.execute_PC==32) retired<=retired+1;
       else begin
         if(dut.execute_PC!==nextpc) $fatal(1,"pc=%h expected=%h at %0d",dut.execute_PC,nextpc,cycle);
         nextpc<= (nextpc==20)?4:nextpc+4;
       end
     end
   end
 end
 initial begin
   repeat(15)@(negedge clk);rst=0;
   repeat(40)@(negedge clk);
`ifdef HELD
   irq=1; wait(entered>=10); @(negedge clk); irq=0;
   wait(exited==entered); repeat(40)@(negedge clk);
   if(entered<10 || entered!=exited || retired!=entered || dut.RegFilePlugin_regFile[4]!==entered) $fatal(1,"held IRQ mismatch entered=%d exit=%d retired=%d",entered,exited,retired);
   $display("PASS IRQ=%0d held level",entered); $finish;
`else
   for(integer k=0;k<100;k=k+1)begin
     repeat(3+(k*11)%13)@(negedge clk);
     irq=1;triggers=triggers+1;
`ifdef EDGE
     @(negedge clk);irq=0;
`endif
     wait(entered==triggers);@(negedge clk);irq=0;
     wait(exited==triggers);@(negedge clk);
   end
   repeat(32)@(negedge clk);
   if(entered!=100 || retired!=100 || exited!=100 || stores<80 || dut.RegFilePlugin_regFile[4]!==100 || !hazard || !stall || !branches) $fatal(1,"irq=%d retired=%d exit=%d stores=%d r4=%h stall=%d hazard=%d br=%d",entered,retired,exited,stores,dut.RegFilePlugin_regFile[4],stall,hazard,branches);
   `ifdef FETCH_STALL
   if(!fetchstall) $fatal(1,"missing fetch stall coverage");
 `endif
   $display("PASS IRQ=%0d stores=%0d stalled=%0d hazard=%0d branch=%0d",entered,stores,stall,hazard,branches);$finish;
`endif
 end
 initial #200000 $fatal(1,"timeout at %d PC=%h",cycle,pc);
endmodule
