// Check all major opcodes through Decode, EX and MEM, including holds.
`timescale 1ns/1ps
module write_valid_tb;
  GSR GSR(1'b1);
`ifdef ATTO_SERIAL
  `define FAZY_MEM_ALU
`endif
  reg clk=0, hold=0, firing=0;
  reg [31:0] insn=0, ex;
  reg expected;
  integer op, rd, f, count=0;
  VexRiscv dut(.io_mainClk(clk), .resetCtrl_systemReset(1'b0),
    .resetCtrl_mainClkReset(1'b0), .debug_bus_cmd_valid(1'b0),
    .dBus_cmd_ready(1'b1), .dBus_rsp_ready(1'b1), .dBus_rsp_error(1'b0),
    .dBus_rsp_data(32'b0));

`ifdef FAZY_MEM_ALU
  reg occupied=0;
`endif
  task tick;
    begin #2; clk=1; #2; clk=0; #2; end
  endtask
  task check_mem;
    begin
      if (dut.memory_REGFILE_WRITE_VALID !== expected ||
`ifdef FAZY_RD_ZERO
          dut.lastStageRegFileWrite_payload_address !== (expected ? ex[11:7] : 5'd0) ||
`else
          dut.lastStageRegFileWrite_payload_address !== ex[11:7] ||
`endif
          dut.lastStageRegFileWrite_valid !== (expected && firing))
        $fatal(1,"bad MEM write op=%h hold=%b firing=%b",ex,hold,firing);
    end
  endtask
  initial begin
`ifdef FAZY_MEM_ALU
`ifdef ATTO_SERIAL
    // PC-relative opcodes need a defined PC even with fetch bypassed.
    force dut.decode_PC=32'h100;
    force dut.execute_arbitration_isValid=occupied;
`else
    force dut.serialStall=occupied;
`endif
`endif
    force dut.decode_INSTRUCTION=insn;
    force dut.execute_arbitration_isStuck=hold;
    force dut.memory_arbitration_isStuck=hold;
    force dut.memory_arbitration_isFiring=firing;
`ifdef ATTO_PRELOAD
    // Clock an idle Decode before the first DSP preload, as during reset.
    insn=32'h13; tick();
`endif
    for(op=0;op<32;op=op+1)
      for(rd=0;rd<32;rd=rd+1)
        for(f=0;f<8;f=f+1) begin
          insn={17'h12345,f[2:0],rd[4:0],op[4:0],2'b11};
`ifdef FAZY_MEM_ALU
          occupied=0;
`endif
          hold=0; firing=0; tick();
          ex=dut.execute_INSTRUCTION;
          if (^ex === 1'bx || ex[31:7] !== insn[31:7]) $fatal(1,"bad EX capture");
`ifdef ATTO_ZERO_PRELOAD
          // Unsupported major opcodes no longer alias the old compressed
          // encoding. Check raw transport and EX/MEM agreement for all 32.
          if (ex !== insn || dut.memory_INSTRUCTION !== insn) $fatal(1,"raw instruction changed");
          case (ex[6:0])
            7'h03,7'h13,7'h17,7'h33,7'h37,7'h67,7'h6f: expected=|ex[11:7];
            7'h23,7'h63,7'h0f,7'h73: expected=0;
            default: begin
              expected=dut.execute_REGFILE_WRITE_VALID;
              if (expected === 1'bx || (rd==0 && expected)) $fatal(1,"undefined write or x0");
            end
          endcase
`else
          expected=ex[6:0]!=7'h73 && (|ex[11:7]) &&
            ((ex[6] && ex[3]) || (ex[12] && ex[4]) || (ex[13] && ex[4]) ||
             ((ex & 32'h50)==32'h10) || ex[3:2]==2'b01 || ((ex & 32'h28)==0));
`endif
          if (dut.execute_REGFILE_WRITE_VALID !== expected)
            $fatal(1,"bad EX write insn=%h ex=%h expected=%b",insn,ex,expected);
`ifndef ATTO_HELD_IRAM
          // A buffered front end can present a different Decode during EX.
          insn=expected ? 32'h00000013 : 32'h00000093;
`endif
`ifdef FAZY_MEM_ALU
          occupied=1;
`endif
          tick(); check_mem();
          hold=1; tick(); check_mem();
          hold=0; firing=1; #1; check_mem();
          count=count+1;
        end
    $display("PASS write valid EX, MEM, hold and RF checks=%0d",count);
`ifdef FAZY_5028
    // A nonzero result must never reach x0. Exercise the real falling
    // edge and hold each destination while Decode presents its opposite.
    force dut.lastStageRegFileWrite_payload_data=32'ha5c3e791;
    for(rd=1;rd<32;rd=rd+1) begin
      firing=0; hold=0;
`ifdef FAZY_MEM_ALU
      occupied=0;
`endif
      insn=32'h00100013; tick();                  // ADDI x0,x0,1
`ifdef FAZY_MEM_ALU
      occupied=1;
`endif
`ifndef ATTO_HELD_IRAM
      insn=32'h00100013 | (rd<<7);
`endif
      firing=1; tick();
      if(dut.lastStageRegFileWrite_valid !== 0 || dut.RegFilePlugin_regFile[0] !== 0)
        $fatal(1,"x0 write leaked before x%0d",rd);
`ifdef FAZY_MEM_ALU
`ifdef ATTO_HELD_IRAM
      insn=32'h00100013 | (rd<<7);
`endif
      occupied=0; firing=0; tick();
      occupied=1;
`endif
`ifndef ATTO_HELD_IRAM
      insn=32'h00100013;
`endif
      hold=1; firing=0; tick();
      hold=0; firing=1; tick();                   // commit held rd
      if(dut.lastStageRegFileWrite_valid !== 1 ||
         dut.RegFilePlugin_regFile[rd] !== 32'ha5c3e791 ||
         dut.RegFilePlugin_regFile[0] !== 0)
        $fatal(1,"held destination mismatch x%0d",rd);
    end
    $display("PASS physical x0 and held destination pairs=31");
`endif
    $finish;
  end
endmodule
