`timescale 1ns/1ps
// Check all lanes, legacy unaligned results and dependent operations.
// Add MEM waits only on the stall-capable profiles.
module delayed_lane_tb #(parameter FIXED_MEM = 0);
  GSR GSR(1'b1);
  reg clk=0, reset=1, rsp=0;
  reg [31:0] inst=0;
  wire [31:0] pc;
  wire fetch;
  reg [31:0] rom [0:31], expected [0:31];
  reg [1:0] lane;
  integer n=0, loads=0, writes=0, delay_left=0, waits=0, j;
  localparam [31:0] WORD = 32'h807f01fe;
  VexRiscv dut(.io_mainClk(clk), .resetCtrl_systemReset(reset),
    .resetCtrl_mainClkReset(reset), .debug_bus_cmd_valid(1'b0),
    .iBus_cmd_ready(1'b1), .iBus_cmd_valid(fetch), .iBus_cmd_payload_pc(pc),
    .iBus_rsp_valid(rsp), .iBus_rsp_payload_inst(inst), .iBus_rsp_payload_error(1'b0),
    .dBus_cmd_ready(1'b1), .dBus_rsp_ready(delay_left==1),
    .dBus_rsp_error(1'b0), .dBus_rsp_data(delay_left==1 ? WORD : 32'bx));

  task load(input [2:0] size, input [1:0] offset, input [31:0] value);
    begin
      rom[n]={10'h17f,offset,5'b0,size,5'd1,7'h03}; // x1 <- [0x5fc + offset]
      expected[n]=value;
      n=n+1;
    end
  endtask

  always #5 clk = ~clk;
  always @(posedge clk) if (!reset) begin
    if (dut.dBus_cmd_valid) begin
      if (delay_left || dut.dBus_cmd_payload_wr || loads>=20 ||
          dut.dBus_cmd_payload_address !== {20'b0,rom[loads][31:20]})
        $fatal(1,"bad request %0d",loads);
      lane <= rom[loads][21:20];
      delay_left <= FIXED_MEM ? 1 : 3 + loads%5;
      loads <= loads+1;
    end else if (delay_left>0) delay_left <= delay_left-1;
  end
  always @(negedge clk) if (!reset) begin
    rsp <= fetch;
    if (fetch) inst <= pc<4*n ? rom[pc[6:2]] : 32'h13;
    if (delay_left>0 && dut.memory_MEMORY_ADDRESS_LOW !== lane)
      $fatal(1,"lost lane %0d during load %0d",lane,loads);
    if (delay_left>1) begin
      if (fetch || dut.lastStageRegFileWrite_valid) $fatal(1,"early advance");
      waits=waits+1;
    end
    if (dut.lastStageRegFileWrite_valid) begin
      if (writes>=n || dut.lastStageRegFileWrite_payload_address !== 5'd1 ||
          dut.lastStageRegFileWrite_payload_data !== expected[writes])
        $fatal(1,"write %0d got %h expected %h",writes,
          dut.lastStageRegFileWrite_payload_data,expected[writes]);
      writes=writes+1;
    end
  end

  initial begin
    for (j=0;j<4;j=j+1) begin
      load(3'b000,j,$signed(WORD[j*8 +: 8]));
      load(3'b100,j,{24'b0,WORD[j*8 +: 8]});
    end
    for (j=0;j<2;j=j+1) begin
      load(3'b001,2*j,$signed(WORD[j*16 +: 16]));
      load(3'b101,2*j,{16'b0,WORD[j*16 +: 16]});
    end
    // Preserve the single-word fallback. At offset 3 the low byte
    // comes from byte 3 but the next byte still comes from byte 1.
    load(3'b001,1,32'h00000101);
    load(3'b101,1,32'h00000101);
    load(3'b001,3,32'h00000180);
    load(3'b101,3,32'h00000180);
    load(3'b010,1,32'h807f0101);
    load(3'b010,2,32'h807f807f);
    load(3'b010,3,32'h807f0180);
    load(3'b010,0,WORD);
    rom[n]=32'h0080d093; expected[n]=WORD>>8; n=n+1; // srli x1,x1,8
    rom[n]=32'h021080b3; expected[n]=(WORD>>8)*(WORD>>8); n=n+1; // mul x1,x1,x1
    repeat (2) @(negedge clk);
    #1 reset=0;
    repeat (240) @(posedge clk);
    if (loads!=20 || writes!=n || waits!=(FIXED_MEM ? 0 : 80))
      $fatal(1,"loads=%0d writes=%0d waits=%0d",loads,writes,waits);
    $display("PASS load lanes loads=%0d writes=%0d waits=%0d",loads,writes,waits);
    $finish;
  end
endmodule
