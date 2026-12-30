`timescale 1ns/1ps
// Isolate the upper DSP C input. The regular CPU tests cover capture and stalls.
module cport_tb;
  GSR GSR(1'b1);
  reg execute, high;
  reg [23:0] preload;
  reg [53:0] product;
  reg [9:0] expected;
  integer n;
  ExMulShift dut(
    .execute(execute), .preload(preload), .addend(33'b0),
    .logicData(32'b0), .sum(32'b0), .factor(32'b0), .useLogic(1'b1),
    .slt(1'b0), .less(1'b0), .fill(1'b0), .sign(1'b0), .op({1'b0,high}),
    .zeroShift(1'b0), .mul(1'b1), .shift(1'b0), .left(1'b0),
    .arithmetic(1'b0), .ordinaryReady(1'b0), .advance(1'b1),
    .io_mainClk(1'b0), .resetCtrl_systemReset(1'b0));
  initial begin
    force dut.lower_DOUT = product;
    for (n=0; n<16384; n=n+1) begin
      execute=n[13];
      high=n[12];
      product=0;
      product[53]=n[11];
      product[10:1]=n[9:0];
      preload=0;
      preload[16:7]=n[9:0] ^ {10{n[10]}};
      expected=execute ? (high ? {10{product[53]}} : product[10:1]) : preload[16:7];
      #1;
      if (dut.upper.C[48:39] !== expected)
        $fatal(1,"case=%d got=%h expected=%h",n,dut.upper.C[48:39],expected);
    end
    $display("PASS upper C[48:39] selection: 16384 cases");
    $finish;
  end
endmodule
