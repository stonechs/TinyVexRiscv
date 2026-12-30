`timescale 1ns/1ps
// Exhaust every packed opcode and funct bit used by the EX control masks.
// Keep the V7.1.7 masks as the oracle, including the reserved encodings.
module packed_decode_tb;
  GSR GSR(1'b1);
  VexRiscv dut(.io_mainClk(1'b0), .resetCtrl_systemReset(1'b0),
    .resetCtrl_mainClkReset(1'b0), .debug_bus_cmd_valid(1'b0));
  reg [28:0] saved;
  integer n;
  wire [31:0] i = dut.execute_INSTRUCTION;
  wire [13:0] got = {dut.execute_SRC1_CTRL,dut.execute_SRC2_CTRL,
    dut.execute_SRC_LESS_UNSIGNED,dut.execute_SRC_USE_SUB_LESS,
    dut.execute_SRC2_FORCE_ZERO,dut.execute_BRANCH_CTRL,dut.execute_SHIFT_CTRL,
    dut.execute_IS_MUL,dut.execute_MEMORY_ENABLE,dut.execute_MEMORY_STORE};
  wire [13:0] want = {
    (!i[4] && i[2]), (!i[6] && i[2]),
    (i[2] || i[6:4]==3'b010), (i[2] || !i[5]),
    ((i & 'h2010)=='h2000 || (i & 'h5000)=='h1000),
    ((i & 'h44)=='h40 || (i & 'h2014)=='h2010 || (i & 'h40004034)=='h40000030),
    (i[2] && i[5] && !i[6]),
    ((i[6] && i[3]) || (i & 'h1c)==4), ((i & 'h58)=='h40),
    ((i & 'h7054)=='h5010),
    ((i & 'h40003054)=='h40001010 || (i & 'h02007054)=='h1010),
    ((i & 'h02000074)=='h02000030), ((i & 'h58)==0), i[5]};
  initial begin
    force dut.execute_SAVED_WORD = saved;
    force dut.decode_INSTRUCTION = 32'h13;
    for (n=0;n<512;n=n+1) begin
      saved=0;
      saved[3:0]=n[3:0];
      saved[11:9]=n[6:4];
      saved[22]=n[7];
      saved[27]=n[8];
      #1;
      if ((^got)===1'bx || got!==want)
        $fatal(1,"packed=%h insn=%h ctrl=%b expected=%b",saved,i,got,want);
    end
    $display("PASS packed EX decode: 512 cases");
    $finish;
  end
endmodule
