`timescale 1ns/1ps
module branch_alu_tb;
  GSR GSR(1'b1);
  reg clk=0, rst=1;
  reg [31:0] a,b,insn;
  integer i;
  MuraxJtag dut(.io_mainClk(clk), .io_asyncReset(rst),
    .io_loaderHold(1'b0), .io_loaderCyc(1'b0), .io_loaderWe(1'b0),
    .io_loaderAdr(32'd0), .io_loaderDat(32'd0), .io_loaderSel(4'd0),
    .io_jtag_tms(1'b0), .io_jtag_tdi(1'b0), .io_jtag_tck(1'b0), .io_gpioA_read(1'b0));
  // Only drive the EX instruction and forwarded operands. Let the actual
  // opcode masks choose SRC1/SRC2, ALU function, branch control and write enable.
  task check_alu(input [31:0] op, input [31:0] result);
    begin
      insn=op;
`ifdef FAZY_DUAL18
      force dut.system_cpu.serialStall=0;
      #1; clk=1; #1; clk=0;
      force dut.system_cpu.serialStall=1;
`endif
      #1;
`ifdef FAZY_DSP_REG
      clk=1; #1; clk=0; #1;
`endif
      if(dut.system_cpu.execute_REGFILE_WRITE_VALID !== 1'b1 ||
         dut.system_cpu.execute_EX_RESULT !== result)
        $fatal(1,"op=%h a=%h b=%h got=%h expected=%h",insn,a,b,
               dut.system_cpu.execute_EX_RESULT,result);
    end
  endtask
  task check_branch(input [31:0] op, input take);
    begin
      insn=op;
      #1;
      if(dut.system_cpu.execute_REGFILE_WRITE_VALID !== 1'b0 ||
         dut.system_cpu.execute_FazyBranch_taken !== take)
        $fatal(1,"op=%h a=%h b=%h expected taken=%b without write",insn,a,b,take);
    end
  endtask
  initial begin
`ifdef FAZY_DSP_REG
    // Advance the DSP and MEM load controls together.
    force dut.system_cpu.memory_arbitration_isStuck=1'b0;
`endif
`ifdef FAZY_MEM_ALU
    force dut.system_cpu.serialStall=1'b1;
`else
    force dut.system_cpu.execute_arbitration_isValid=1'b1;
`endif
    force dut.system_cpu.execute_RS1=a;
    force dut.system_cpu.execute_RS2=b;
`ifdef ATTO_SERIAL
    // These vectors bypass Decode, including its registered EBREAK bit.
    force dut.system_cpu.execute_DO_EBREAK = 1'b0;
`endif
    force dut.system_cpu.execute_INSTRUCTION=insn;
`ifdef ATTO_HELD_IRAM
    // This bench injects EX directly. Feed the same instruction through
    // the real Decode packer, bypassing only the DSP capture edge.
    force dut.system_cpu.decode_INSTRUCTION = insn;
    force dut.system_cpu.execute_FazyMul_unit_savedImm = dut.system_cpu.execute_FazyMul_unit_preload;
`endif
    for(i=0;i<1024;i=i+1) begin
      a=$random;
      case(i%4)
        0: b=a;
        1: b=a^(32'b1<<((i/4)%32));
        2: b=~a;
        3: b=$random;
      endcase
      check_alu(32'h0020c1b3, a^b);                 // xor x3,x1,x2
      check_branch(32'h00208263, a==b);            // beq x1,x2,+4
      check_alu(32'h0020e1b3, a|b);
      check_branch(32'hfe209ee3, a!=b);            // bne x1,x2,-4
`ifdef ATTO_HELD_IRAM
      check_branch(32'h0020c263, $signed(a) <  $signed(b)); // BLT
      check_branch(32'h0020d263, $signed(a) >= $signed(b)); // BGE
      check_branch(32'h0020e263, a < b);                    // BLTU
      check_branch(32'h0020f263, a >= b);                   // BGEU
`endif
      check_alu(32'h0020f1b3, a&b);
      check_alu(32'hfff0c193, ~a);                 // xori x3,x1,-1
      check_alu(32'h8000e193, a|32'hfffff800);
      check_alu(32'h7ff0f193, a&32'h7ff);
      check_alu(32'h002081b3, a+b);
      check_alu(32'h402081b3, a-b);
      check_alu(32'h0020a1b3, {31'b0, $signed(a) < $signed(b)}); // SLT
      check_alu(32'h0020b1b3, {31'b0, a < b});                   // SLTU
      check_alu(32'hfff0a193, {31'b0, $signed(a) < -32'sd1});    // SLTI
      check_alu(32'hfff0b193, {31'b0, a < 32'hffffffff});        // SLTIU
    end
`ifdef ATTO_HELD_IRAM
    $display("PASS branch/ALU decode: 18432 cases");
`else
    $display("PASS branch/ALU decode: 14336 cases");
`endif
    $finish;
  end
endmodule
