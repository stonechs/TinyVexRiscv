`timescale 1ns/1ps
// Exercise the real fetch adder with every aligned 8 KiB return target.
// Drive request, branch and arbitration inputs independently of the adder.
module irq_target_tb;
  GSR GSR(1'b1);
  VexRiscv dut();
  reg [12:0] epc;
  reg [31:0] insn;
  reg redirect, stalled, active, level, inc;
  integer i, j;
  task check_pc(input [12:0] expected, input take, input leave);
    begin
      #1;
      if (dut.iBus_cmd_payload_pc !== {19'd0,expected} ||
          dut.irqTake !== take || dut.irqLeave !== leave)
        $fatal(1, "epc=%h expected=%h actual=%h take=%b leave=%b", epc,expected,
               dut.iBus_cmd_payload_pc,dut.irqTake,dut.irqLeave);
    end
  endtask
  initial begin
    force dut.irqTarget = epc;
    force dut.irqActive = active;
    force dut.areaInterrupt_buffercc_io_dataOut = level;
    force dut.decode_INSTRUCTION = insn;
    force dut.execute_INSTRUCTION = 32'h0080006f; // JAL +8
    force dut.execute_PC = 32'h1ffc;
    force dut.decode_PC = 32'h1a80;
    force dut.decode_arbitration_isValid = 1;
    force dut.decode_arbitration_isStuck = stalled;
    force dut.execute_arbitration_isFlushed = 0;
    force dut.decode_arbitration_isFlushed = redirect;
    force dut.FazyBranch_jumpInterface_valid = redirect;
    force dut.FazyFetch_fetchPc_inc = inc;
    for (i=0; i<2048; i=i+1) begin
      epc = i << 2;
      insn = 32'h30200073;
      active = 1; stalled = 0; redirect = 0; level = i[1]; inc = i[0];
      check_pc(epc,0,1);
      redirect = 1;
      check_pc(13'h4,0,0);
      redirect = 0; stalled = 1;
      check_pc(inc ? 13'h1a84 : 13'h1a80,0,0);
    end
    stalled = 0; inc = 1;
    for (j=0; j<32; j=j+1) begin
      insn = 32'h30200073 ^ (32'd1 << j);
      check_pc(13'h1a84,0,0);
    end
    active = 0; level = 1; epc = 13'h20;
    check_pc(13'h20,1,0);
    redirect = 1;
    check_pc(13'h4,0,0);
    $display("PASS all 2048 IRQ return addresses, EX priority, stall, 32 MRET near misses");
    $finish;
  end
endmodule
