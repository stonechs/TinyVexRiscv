`timescale 1ns/1ps
// No forced internal signals. Feed the synchronous instruction port and
// check every EX/MEM cycle, including backpressure and the RF write edge.
module fixed_phase_tb #(parameter FIXED_MEM = 0);
  GSR GSR(1'b1);
  reg clk=0, reset=1, rsp=0;
  reg [31:0] inst=0;
  wire [31:0] pc;
  wire fetch;
  integer cmd_wait=2, rsp_wait=0, loads=0, stores=0;
  integer index=0, ex_steps=0, writes=0, waits=0;
  reg expect_mem=0;
  reg [31:0] expected [1:10];
  VexRiscv dut(.io_mainClk(clk), .resetCtrl_systemReset(reset),
    .resetCtrl_mainClkReset(reset), .debug_bus_cmd_valid(1'b0),
    .iBus_cmd_ready(1'b1), .iBus_cmd_valid(fetch), .iBus_cmd_payload_pc(pc),
    .iBus_rsp_valid(rsp), .iBus_rsp_payload_inst(inst), .iBus_rsp_payload_error(1'b0),
    .dBus_cmd_ready(cmd_wait==0), .dBus_rsp_ready(rsp_wait==1),
    .dBus_rsp_error(1'b0), .dBus_rsp_data(32'd8));

  always #5 clk = ~clk;
  always @(negedge clk) if (!reset) begin
    if (dut.memory_arbitration_isValid && (fetch !== (rsp_wait <= 1) ||
        (fetch && pc !== 4*(index+1)))) $fatal(1,"wrong MEM fetch at %0d",index);
    if (dut.execute_arbitration_isValid && fetch) $fatal(1,"fetch during EX");
    rsp <= fetch;
    if (fetch) case (pc)
      0:  inst <= 32'h00700093; // addi x1,x0,7
      4:  inst <= 32'h00108133; // add x2,x1,x1
      8:  inst <= 32'h00110193; // addi x3,x2,1
      12: inst <= 32'h00f06213; // ori x4,x0,15 (independent)
      16: inst <= 32'h0041c2b3; // xor x5,x3,x4
      20: inst <= 32'h00002303; // lw x6,0(x0)
      24: inst <= 32'h00602223; // sw x6,4(x0)
      28: inst <= 32'h00130393; // addi x7,x6,1
      32: inst <= 32'h00239413; // slli x8,x7,2
      36: inst <= 32'h027404b3; // mul x9,x8,x7
      40: inst <= 32'h00900533; // add x10,x0,x9
      default: inst <= 32'h00000013;
    endcase
  end
  always @(posedge clk) if (!reset) begin
    if (rsp_wait > 0) rsp_wait <= rsp_wait-1;
    if (dut.dBus_cmd_valid) begin
      if (cmd_wait > 0) cmd_wait <= cmd_wait-1;
      else if (dut.dBus_cmd_payload_wr) begin
        if (dut.dBus_cmd_payload_address !== 4 || dut.dBus_cmd_payload_data !== 8)
          $fatal(1,"store did not use loaded value");
        stores <= stores+1;
      end else begin
        loads <= loads+1;
        rsp_wait <= FIXED_MEM ? 1 : 4;
      end
    end
    if (expect_mem) begin
      if (dut.memory_arbitration_isValid !== 1 || dut.memory_PC !== 4*index ||
          dut.execute_arbitration_isValid !== 0 || dut.execute_PC_SLOT !== 1)
        $fatal(1,"expected exclusive MEM at index %0d",index);
      if (rsp_wait > 1) begin
        waits <= waits+1;
        if (dut.memory_arbitration_isFiring || dut.decode_arbitration_isFiring || fetch)
          $fatal(1,"advanced while waiting for load");
      end else begin
        if (!dut.memory_arbitration_isFiring || !dut.decode_arbitration_isFiring ||
            !rsp || dut.decode_PC !== 4*(index+1)) $fatal(1,"MEM issue/fetch at index %0d",index);
        if (index==10) begin
          if (loads!=1 || stores!=1 || waits!=(FIXED_MEM ? 0 : 3) || writes!=10) $fatal(1,"bad totals");
          $display("PASS alternating EX/MEM instructions=11 writes=10 cmd_wait=2 rsp_wait=%0d",waits);
          $finish;
        end
        index <= index+1;
        expect_mem <= 0;
      end
    end else if (dut.execute_arbitration_isValid || index!=0) begin
      if (dut.execute_arbitration_isValid !== 1 || dut.execute_PC !== 4*index ||
          dut.memory_arbitration_isValid || dut.decode_arbitration_isFiring || fetch)
        $fatal(1,"expected exclusive EX at index %0d",index);
      // Load waits two extra command cycles. SLLI takes three, MUL eight.
      ex_steps = ex_steps+1;
      if (dut.execute_arbitration_isFiring !==
          (ex_steps == (index==9 ? 8 : (index==5 || index==8) ? 3 : 1)))
        $fatal(1,"bad EX length index=%0d step=%0d",index,ex_steps);
      if (dut.execute_arbitration_isFiring) begin
        expect_mem <= 1;
        ex_steps = 0;
      end
    end
  end

  always @(negedge clk) if (!reset && dut.lastStageRegFileWrite_valid) begin
    writes = writes+1;
    if (!expect_mem || dut.lastStageRegFileWrite_payload_address !== writes[4:0] ||
        dut.lastStageRegFileWrite_payload_data !== expected[writes])
      $fatal(1,"bad falling-edge write %0d",writes);
  end
  initial begin
    expected[1]=7; expected[2]=14; expected[3]=15; expected[4]=15; expected[5]=0;
    expected[6]=8; expected[7]=9; expected[8]=36; expected[9]=324; expected[10]=324;
    repeat (4) @(negedge clk);
    #1 reset=0;
    repeat (80) @(negedge clk);
    $fatal(1,"timeout at index %0d",index);
  end
endmodule
