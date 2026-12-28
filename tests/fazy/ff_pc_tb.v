`timescale 1ns/1ps
// Compare with the original EX register while driving both buses at the CPU pins.
module ff_pc_tb;
  GSR GSR(1'b1);
  reg clk = 0, reset = 1, irsp = 0, drsp = 0;
  reg [31:0] instruction, saved_pc, seed = 32'h1eaf1234;
  wire [31:0] pc;
  wire ivalid, dvalid;
  wire iready = seed[1] || seed[5];
  wire dready = seed[3];
  integer cycles, checks = 0, jumps = 0, holds = 0, wraps = 0, loads = 0, pending = 0;
  VexRiscv dut(.io_mainClk(clk), .resetCtrl_systemReset(reset),
    .resetCtrl_mainClkReset(reset), .debug_bus_cmd_valid(1'b0),
`ifdef FAZY_IRQ
    .areaInterrupt(1'b0),
`endif
    .iBus_cmd_ready(iready), .iBus_cmd_valid(ivalid), .iBus_cmd_payload_pc(pc),
    .iBus_rsp_valid(irsp), .iBus_rsp_payload_inst(instruction), .iBus_rsp_payload_error(1'b0),
    .dBus_cmd_ready(dready), .dBus_cmd_valid(dvalid),
    .dBus_rsp_ready(drsp), .dBus_rsp_error(1'b0), .dBus_rsp_data(32'd7));

  always @(posedge clk) begin
    if (!dut.execute_arbitration_isStuck) saved_pc <= dut.decode_PC;
    seed <= {seed[30:0], seed[31]^seed[21]^seed[1]^seed[0]};
    irsp <= !reset && ivalid && iready;
    if (ivalid && iready) begin
      case (pc[7:2])
        0:  instruction <= 32'h00002083; // lw x1,0(x0)
        1:  instruction <= 32'h00108113; // addi x2,x1,1
        2:  instruction <= 32'h00210463; // beq x2,x2,+8
        4:  instruction <= 32'h008001ef; // jal x3,+8
        6:  instruction <= 32'h00000217; // auipc x4,0
        default: instruction <= 32'h00000013;
      endcase
    end
    drsp <= pending == 1;
    if (pending > 0) pending <= pending - 1;
    if (!reset && dvalid && dready) begin
      pending <= 1 + seed[9:8];
      loads = loads + 1;
    end
  end

  initial begin
    for (cycles = 0; cycles < 7000; cycles = cycles + 1) begin
      reset = cycles < 3;
      #5; clk = 1; #3;
      if (!reset && dut.execute_arbitration_isValid) begin
        if (^saved_pc === 1'bx || dut.execute_PC !== saved_pc)
          $fatal(1,"cycle=%d EX=%h expected=%h decode=%h",cycles,dut.execute_PC,saved_pc,dut.decode_PC);
        checks = checks + 1;
        if (dut.execute_arbitration_isStuck) holds = holds + 1;
        if (dut.FazyBranch_jumpInterface_valid) jumps = jumps + 1;
        if (saved_pc == 32'h1ffc && dut.decode_PC == 0) wraps = wraps + 1;
      end
      #2; clk = 0;
    end
    if (checks < 2048 || holds < 10 || jumps < 20 || wraps == 0 || loads < 10)
      $fatal(1,"coverage EX=%d holds=%d jumps=%d wraps=%d loads=%d",checks,holds,jumps,wraps,loads);
    $display("PASS EX PC checks=%0d holds=%0d jumps=%0d wraps=%0d loads=%0d",checks,holds,jumps,wraps,loads);
    $finish;
  end
endmodule
