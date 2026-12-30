`timescale 1ns/1ps
// Exercise the real fetch/Decode path, including a held synchronous RAM
// response. Only stall-capable profiles reject each redirect twice.
module shared_pc_tb #(parameter FIXED_MEM = 0);
  GSR GSR(1'b1);
  reg clk = 0, reset = 1, response = 0;
  reg [31:0] inst = 0;
  wire [31:0] pc;
  wire valid;
  integer delay_left = 0, retired = 0, retries = 0, mem_fetch = 0, held = 0;
  reg [31:0] expected [0:20];
  wire ready = delay_left == 0;
  VexRiscv dut(.io_mainClk(clk), .resetCtrl_systemReset(reset),
    .resetCtrl_mainClkReset(reset), .debug_bus_cmd_valid(1'b0),
    .iBus_cmd_ready(ready), .iBus_cmd_valid(valid), .iBus_cmd_payload_pc(pc),
    .iBus_rsp_valid(response), .iBus_rsp_payload_inst(inst), .iBus_rsp_payload_error(1'b0),
    .dBus_cmd_ready(1'b1), .dBus_rsp_ready(1'b0),
    .dBus_rsp_error(1'b0), .dBus_rsp_data(32'b0));

  if (FIXED_MEM) begin : check_redirect
    reg redirect = 0;
    always @(posedge clk) redirect <= !reset && dut.FazyBranch_jumpInterface_valid;
    always @(negedge clk) if (!reset) begin
      if (dut.execute_FazyShift_state === 6'b000001)
        $fatal(1,"unexpected redirect wait");
      if (redirect && (dut.execute_FazyShift_state !== 6'b000011 ||
                       valid !== 1 || ready !== 1 || pc !== expected[retired]))
        $fatal(1,"missing same-MEM redirect PC %h",pc);
    end
  end
  always #5 clk = ~clk;
  always @(posedge clk) if (!reset) begin
    if (dut.execute_arbitration_isValid && (valid || dut.memory_arbitration_isValid ||
        dut.decode_arbitration_isFiring)) $fatal(1,"overlap during EX");
    if (dut.decode_arbitration_isFiring && inst[6]) begin
      if (valid !== 0) $fatal(1,"prefetched past control instruction");
      held <= held + 1;
    end
    if (dut.FazyBranch_jumpInterface_valid) delay_left <= FIXED_MEM ? 0 : 2;
    else if (!ready) delay_left <= delay_left - 1;
  end
  always @(negedge clk) if (!reset) begin
    response <= valid && ready;
    if (!ready) begin
      if (valid !== 1 || pc !== expected[retired]) $fatal(1,"lost redirect pc=%h",pc);
      retries <= retries + 1;
    end
    if (valid && ready) begin
      if (dut.memory_arbitration_isValid) mem_fetch <= mem_fetch + 1;
      case (pc)
        0:    inst <= 32'hffdff0ef; // jal x1,-4
        8188: inst <= 32'h00c0016f; // jal x2,12 (wrap, link = 8192)
        8:    inst <= 32'h02f06293; // ori x5,x0,47
        12:   inst <= 32'h001282e7; // jalr x5,1(x5), carry from bit 0
        48:   inst <= 32'h00300193; // addi x3,x0,3
        52:   inst <= 32'h02318233; // mul x4,x3,x3
        56:   inst <= 32'h00221313; // slli x6,x4,2
        60:   inst <= 32'hfff18193; // addi x3,x3,-1
        64:   inst <= 32'hfe019ee3; // bne x3,x0,-4
        68:   inst <= 32'h00030463; // beq x6,x0,8
        72:   inst <= 32'h00018463; // beq x3,x0,8
        80:   inst <= 32'h00130393; // addi x7,x6,1
        // The sign-fill bit must clear before sequential fetch. Then
        // hold a redirect through retries and resume with zero fill.
        84:   inst <= 32'hff800413; // addi x8,x0,-8
        88:   inst <= 32'h40245493; // srai x9,x8,2
        92:   inst <= 32'h0080006f; // jal x0,8
        100:  inst <= 32'h0014d513; // srli x10,x9,1
        104:  inst <= 32'h00702023; // sw x7,0(x0)
        default: inst <= 32'h00002023; // poison speculative fetches
      endcase
    end
  end
  always @(posedge clk) if (!reset) begin
    if (dut.execute_arbitration_isFiring) begin
      if (dut.execute_PC !== expected[retired]) $fatal(1,"EX[%0d] pc=%h",retired,dut.execute_PC);
      retired <= retired + 1;
    end
    if (dut.dBus_cmd_valid) begin
      // Of nine control instructions, seven redirect and two fall
      // through. All thirteen other successors are fetched on the MEM falling edge.
      if (retired != 20 || retries != (FIXED_MEM ? 0 : 14) || mem_fetch != (FIXED_MEM ? 20 : 13) || held != 9 ||
          dut.RegFilePlugin_regFile[9] !== 32'hfffffffe ||
          dut.RegFilePlugin_regFile[10] !== 32'h7fffffff ||
          dut.dBus_cmd_payload_wr !== 1 || dut.dBus_cmd_payload_data !== 37 ||
          dut.RegFilePlugin_regFile[1] !== 4 || dut.RegFilePlugin_regFile[2] !== 8192 ||
          dut.RegFilePlugin_regFile[5] !== 16)
        $fatal(1,"bad completion index=%0d retries=%0d fetches=%0d",retired,retries,mem_fetch);
      $display("PASS shared PC instructions=21 retries=%0d MEM fetches=%0d",retries,mem_fetch);
      $finish;
    end
  end

  initial begin
    expected[0]=0; expected[1]=8188; expected[2]=8; expected[3]=12;
    expected[4]=48; expected[5]=52; expected[6]=56;
    expected[7]=60; expected[8]=64; expected[9]=60; expected[10]=64;
    expected[11]=60; expected[12]=64; expected[13]=68; expected[14]=72;
    expected[15]=80; expected[16]=84;
    expected[17]=88; expected[18]=92; expected[19]=100; expected[20]=104;
    repeat (4) @(negedge clk);
    if (valid !== 0) $fatal(1,"fetch during reset");
    // As in the SoC, release immediately after a rising edge.
    @(posedge clk);
    #1 reset = 0;
    @(negedge clk);
    if (valid !== 1 || pc !== 0) $fatal(1,"missed first falling-edge fetch");
    repeat (160) @(negedge clk);
    $fatal(1,"timeout index=%0d",retired);
  end
endmodule
