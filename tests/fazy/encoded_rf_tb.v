`timescale 1ns/1ps
// A blocked EX must keep both synchronous RF operands while Decode
// already presents a different register pair.
module encoded_rf_tb;
  GSR GSR(1'b1);
  reg clk=0, stalled=0;
  reg [31:0] decode, a, b, signimm;
  integer i, k, seed=5033, checks=0;
  VexRiscv dut(
`ifdef ATTO_SHARED_LOAD
    .loadPending(1'b0),
`endif
    .io_mainClk(clk),.resetCtrl_systemReset(1'b0),
    .resetCtrl_mainClkReset(1'b0),.debug_bus_cmd_valid(1'b0));
  task tick;
    begin #2; clk=1; #2; clk=0; #2; end
  endtask
  task check(input [31:0] op, input [31:0] want);
    begin
`ifdef ATTO_SERIAL
      force dut.execute_arbitration_isValid=0;
`endif
      stalled=0; decode=op; tick();
`ifdef ATTO_SERIAL
      force dut.execute_arbitration_isValid=1;
`endif
      stalled=1;
`ifndef ATTO_HELD_IRAM
      decode=32'h01ff0eb3;
`endif
      tick();
      if (dut.execute_INSTRUCTION !== op || dut.execute_RS1 !== a)
        $fatal(1,"held source op=%h insn=%h rs1=%h",op,dut.execute_INSTRUCTION,dut.execute_RS1);
      if (op[5] && dut.execute_RS2 !== b)
        $fatal(1,"held second source op=%h rs2=%h",op,dut.execute_RS2);
`ifdef ATTO_SERIAL
      // Release EX for one edge to capture the result.
      stalled=0; tick();
`endif
      if(dut.execute_EX_RESULT !== want || dut.RegFilePlugin_regFile[0] !== 0)
        $fatal(1,"op=%h a=%h b=%h got=%h want=%h",op,a,b,dut.execute_EX_RESULT,want);
      checks=checks+1;
    end
  endtask
`ifdef ATTO_HELD_IRAM
  // Unlike the direct EX benches, capture the physical DSP preload, then
  // hold it across a stalled edge. Make the two candidate slices disagree.
  task check_packed(input [6:0] opcode, input [4:0] v, input use_rd);
    reg [31:0] op;
    reg [4:0] expected;
    begin
      op={v,~v[1:0],~v,5'd1,3'b000,v,opcode};
      expected=use_rd ? v : ~v;
      force dut.execute_arbitration_isValid=0;
      stalled=0; decode=op; tick();
      force dut.execute_arbitration_isValid=1;
      stalled=1; tick();
      if (dut.execute_FazyMul_unit_savedImm !== dut.execute_FazyMul_unit_preload ||
          dut.execute_SAVED_WORD[28:22] !== op[31:25] ||
          dut.execute_SAVED_WORD[16:12] !== (op[2] ? op[19:15] : op[24:20]))
        $fatal(1,"DSP field order or stalled preload mismatch op=%h",op);
      if (dut.execute_LOW_IMM !== expected || dut.execute_INSTRUCTION !== op)
        $fatal(1,"preload op=%h expected=%h low=%h trace=%h",
               op,expected,dut.execute_LOW_IMM,dut.execute_INSTRUCTION);
      stalled=0; tick();
    end
  endtask
`endif
  initial begin
    force dut.execute_arbitration_isStuck=stalled;
    force dut.memory_arbitration_isStuck=1'b0;
    force dut.lastStageRegFileWrite_valid=1'b0;
    force dut.decode_INSTRUCTION=decode;
`ifdef ATTO_HELD_IRAM
    // This datapath test bypasses fetch and does not reset its PC.
    force dut.decode_PC=0;
`endif
    #1;
    for (k=3;k<32;k=k+1) dut.RegFilePlugin_regFile[k]=32'hffff_ffff;
`ifdef ATTO_PRELOAD
    // Clock an idle Decode before the first DSP preload, as during reset.
    force dut.execute_arbitration_isValid=0;
    decode=32'h13; tick();
`endif
    for (i=0;i<256;i=i+1) begin
      a=$random(seed); b=$random(seed);
      dut.RegFilePlugin_regFile[1]=a;
      dut.RegFilePlugin_regFile[2]=b;
      k=i&31;
      check(32'h00009193|(k<<20),a<<k);
      check(32'h0000d193|(k<<20),a>>k);
      check(32'h4000d193|(k<<20),$signed(a)>>>k);
      signimm=$random(seed); signimm={{20{signimm[11]}},signimm[11:0]};
      check(32'h00008193|(signimm<<20),a+signimm);
      check(32'h0000c193|(signimm<<20),a^signimm);
      check(32'h0000e193|(signimm<<20),a|signimm);
      check(32'h0000f193|(signimm<<20),a&signimm);
      check(32'h002081b3,a+b);
      check(32'h402081b3,a-b);
      check(32'h022081b3,a*b);
      check(32'h002091b3,a<<b[4:0]);
      check(32'h0020c1b3,a^b);
      check(32'h0020e1b3,a|b);
      check(32'h0020f1b3,a&b);
    end
`ifdef ATTO_HELD_IRAM
    for (i=0;i<32;i=i+1) begin
      check_packed(7'h23,i[4:0],1); // S
      check_packed(7'h63,i[4:0],1); // B
      check_packed(7'h13,i[4:0],0); // I
      check_packed(7'h67,i[4:0],0); // JALR
      check_packed(7'h6f,i[4:0],0); // JAL
      check_packed(7'h17,i[4:0],0); // AUIPC
      check_packed(7'h37,i[4:0],0); // LUI
    end
    $display("PASS held DSP immediate fields=%0d",i*7);
`endif
    $display("PASS physical RF and held encoded operands=%0d",checks);
    $finish;
  end
endmodule
