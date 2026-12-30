`timescale 1ns/1ps
// Check combinational EX outputs before advancing the DSP, then exercise
// an EX operand change while the MEM result is held.
module shared_add_tb;
  GSR GSR(.GSRI(1'b1));
  reg clk=0, stall=0;
  reg [31:0] insn, a, b, held;
  reg [31:0] edgeval [0:7];
  reg [11:0] imm;
  integer i, j, seed=123456, checks=0;
  VexRiscv dut(
`ifdef ATTO_SHARED_LOAD
    .loadPending(1'b0),
`endif
    .io_mainClk(clk), .resetCtrl_systemReset(1'b0),
    .resetCtrl_mainClkReset(1'b0), .debug_bus_cmd_valid(1'b0));
  task arithmetic(input [31:0] op, input [31:0] expected);
    begin
      insn=op; #2;
      if(dut.execute_SRC_ADD !== expected) $fatal(1,"EX op=%h a=%h b=%h expected=%h got=%h",op,a,b,expected,dut.execute_SRC_ADD);
      clk=1; #2; clk=0; #2;
      if(dut.execute_EX_RESULT !== expected) $fatal(1,"MEM op=%h got=%h expected=%h",op,dut.execute_EX_RESULT,expected);
      checks=checks+2;
    end
  endtask
  task branch(input [2:0] fn, input take);
    begin
      insn={7'd0,5'd2,5'd1,fn,5'd4,7'h63}; #2;
      if(dut.execute_FazyBranch_taken !== take) $fatal(1,"branch fn=%b a=%h b=%h expected=%b",fn,a,b,take);
      checks=checks+1;
    end
  endtask
  task address(input [31:0] op);
    reg [31:0] expected;
    begin
      insn=op; expected=a+{{20{imm[11]}},imm}; #2;
      if(dut.dBus_cmd_payload_address !== expected)
        $fatal(1,"address op=%h a=%h b=%h expected=%h got=%h",op,a,b,expected,dut.dBus_cmd_payload_address);
      checks=checks+1;
    end
  endtask
  initial begin
`ifdef ATTO_SERIAL
    // These vectors bypass Decode, including its registered EBREAK bit.
    force dut.execute_DO_EBREAK = 1'b0;
`endif
    force dut.execute_INSTRUCTION=insn;
`ifdef ATTO_HELD_IRAM
    // This bench injects EX directly. Feed the same instruction through
    // Decode so the held instruction agrees with EX.
    force dut.decode_INSTRUCTION = insn;
`ifdef ATTO_PRELOAD
    force dut.execute_FazyMul_unit_savedImm = dut.execute_FazyMul_unit_preload;
`endif
`endif
    force dut.execute_RS1=a;
    force dut.execute_RS2=b;
    force dut.execute_arbitration_isValid=1'b1;
    force dut.memory_arbitration_isStuck=stall;
    edgeval[0]=0; edgeval[1]=1; edgeval[2]=32'hffffffff; edgeval[3]=32'h80000000;
    edgeval[4]=32'h7fffffff; edgeval[5]=32'hffff; edgeval[6]=32'h10000; edgeval[7]=32'hffff8000;
    for(i=0;i<1088;i=i+1) begin
      a=(i<64)?edgeval[i/8]:$random(seed);
      b=(i<64)?edgeval[i%8]:$random(seed);
      stall=0;
      arithmetic(32'h002081b3,a+b);
      arithmetic(32'h402081b3,a-b);
      held=a-b; stall=1;
      insn=32'h002081b3; #2; clk=1; #2; clk=0; #2;
      if(dut.execute_EX_RESULT !== held || dut.execute_SRC_ADD !== (a+b))
        $fatal(1,"hold op=%h a=%h b=%h",insn,a,b);
      checks=checks+1; stall=0;
      branch(4,$signed(a)<$signed(b)); branch(5,$signed(a)>=$signed(b));
      branch(6,a<b); branch(7,a>=b);
      for(j=0;j<4;j=j+1) begin
        case(j)
          0: imm=12'h800;
          1: imm=12'hfff;
          2: imm=12'h7ff;
          3: imm=$random(seed);
        endcase
        address({imm,5'd1,3'b010,5'd3,7'h03});
        address({imm[11:5],5'd2,5'd1,3'b010,imm[4:0],7'h23});
      end
    end
    $display("PASS live EX, held MEM, relational branch and address checks=%0d",checks);
    $finish;
  end
endmodule
