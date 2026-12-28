`timescale 1ns/1ps
// Drive Decode, leaving the real interlock, DSP, MEM and RF clocks active.
module dsp_tb;
  GSR GSR(1'b1);
  reg clk=0, reset=1, valid=0;
  reg [31:0] insn=32'h13, x, y;
  reg signed [63:0] sa, sb, product;
  integer i, k, j, seed=518, n=0, extra=0;
  VexRiscv dut(
`ifdef FAZY_IRQ
    .areaInterrupt(1'b0),
`endif
    .io_mainClk(clk), .resetCtrl_systemReset(reset),
    .resetCtrl_mainClkReset(reset), .debug_bus_cmd_valid(1'b0),
    .dBus_cmd_ready(1'b1), .dBus_rsp_ready(1'b0), .dBus_rsp_error(1'b0));

  task tick;
    begin #2; clk=1; #2; clk=0; #2; end
  endtask

  task check(input [31:0] op, input [31:0] expected, input integer waits);
    integer beat;
    reg high, lift;
    reg [4:0] distance;
    begin
      distance=op[5] ? y[4:0] : op[24:20];
      high=(op[5] && op[25]) ? (op[13:12]!=0) :
           (op[14:12]==3'b101 && distance!=0);
      lift=!(op[5] && op[25]) && op[14:12]==3'b001 && distance>=16;
      dut.RegFilePlugin_regFile[1]=x;
      dut.RegFilePlugin_regFile[2]=y;
      insn=op; valid=1;
      #1;
      if (dut.decode_arbitration_isStuck !== 0) $fatal(1,"Decode blocked");
      tick();
      valid=0;
      for (beat=0;beat<=waits;beat=beat+1) begin
        if (dut.serialStall !== 1 || dut.memory_arbitration_isValid !== 0 ||
            dut.lastStageRegFileWrite_valid !== 0 ||
            dut.execute_arbitration_isStuck !== (beat < waits))
          $fatal(1,"op=%h premature write or wrong EX stall at beat %0d",op,beat);
        if (op[5] && dut.execute_RS2 !== y)
          $fatal(1,"op=%h rs2 changed at beat %0d",op,beat);
        if (beat < waits) begin
          tick();
          extra=extra+1;
        end
      end
      tick();
      if (dut.serialStall !== 0 || dut.memory_arbitration_isFiring !== 1 ||
          dut.lastStageRegFileWrite_valid !== 1 ||
          dut.dual18High !== high ||
          dut.dual18Second !== lift ||
`ifdef FAZY_DSP_ADD
          // SLT consumes the sign of the full difference, while the RF
          // must see a zero-extended boolean. Check both destinations.
          ((op == 32'h0020a1b3 || op == 32'h0020b1b3) ?
           {31'b0,dut.execute_FazyMul_unit.unit.DOUT[32]} :
`else
          (
`endif
           lift ? {dut.execute_FazyMul_unit.unit.DOUT[15:0],16'b0} :
           high ? dut.execute_FazyMul_unit.unit.DOUT[47:16] :
                  dut.execute_FazyMul_unit.unit.DOUT[31:0]) !== expected ||
          dut.RegFilePlugin_regFile[3] !== expected)
        $fatal(1,"op=%h x=%h y=%h result=%h expected=%h",
               op,x,y,dut.RegFilePlugin_regFile[3],expected);
      n=n+1;
    end
  endtask

  function [31:0] edge_value(input integer index);
    case(index)
      0: edge_value=0;
      1: edge_value=1;
      2: edge_value=32'hffffffff;
      3: edge_value=32'h80000000;
      4: edge_value=32'h7fffffff;
      5: edge_value=32'h0000ffff;
      6: edge_value=32'hffff0000;
      7: edge_value=32'h8000ffff;
    endcase
  endfunction

  initial begin
    force dut.decode_INSTRUCTION=insn;
    force dut.decode_arbitration_isValid=valid;
    repeat(5) tick();
    reset=0;
    for (i=0;i<1024;i=i+1) begin
      x=i<64 ? edge_value(i/8) : $random(seed);
      y=i<64 ? edge_value(i%8) : $random(seed);
      check(32'h002081b3,x+y,0);
`ifdef FAZY_DSP_ADD
      check(32'h402081b3,x-y,0);
`endif
      check(32'h0020c1b3,x^y,0);
      check(32'h0020a1b3,$signed(x)<$signed(y),0);
      check(32'h0020b1b3,x<y,0);
      for (j=0;j<4;j=j+1) begin
        sa=(j==1 || j==2) ? {{32{x[31]}},x} : {32'd0,x};
        sb=j==1 ? {{32{y[31]}},y} : {32'd0,y};
        product=sa*sb;
        check(32'h022081b3 | (j<<12),j==0 ? product[31:0] : product[63:32],1);
      end
      for (k=0;k<32;k=k+1) begin
        y[4:0]=k;
        check(32'h002091b3,x<<k,0);
        check(32'h0020d1b3,x>>k,k>16);
        check(32'h4020d1b3,$signed(x)>>>k,k>16);
        if (i<64) begin
          check(32'h00009193 | (k<<20),x<<k,0);
          check(32'h0000d193 | (k<<20),x>>k,k>16);
          check(32'h4000d193 | (k<<20),$signed(x)>>>k,k>16);
        end
      end
    end
    $display("PASS dual18 RF writeback checks=%0d extra EX cycles=%0d",n,extra);
    $finish;
  end
endmodule
