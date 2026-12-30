`timescale 1ns/1ps
module quad18_edges_tb;
  GSR GSR(1'b1);
  reg clk = 0, advance = 1, active = 0;
  reg [31:0] a, b, values [0:15];
  reg [1:0] op;
  wire [31:0] word;
  reg signed [63:0] x, y, p;
  reg [31:0] expected;
  integer i, j, k, count = 0;

`ifdef ATTO_DECODE_LOW
  reg heldLow;
  always @(posedge clk) if (advance) heldLow <= (op == 0);
`endif
  ExMulShift dut(
`ifdef ATTO_DECODE_LOW
`ifdef ATTO_SHARED_LOW
    .writeLow(advance ? (op == 0) : heldLow),
`else
    .writeLow(heldLow),
`endif
`else
    .resetCtrl_systemReset(1'b0),
`endif
`ifdef ATTO_PRELOAD
    .execute(1'b1), .preload('0),
`endif
`ifdef FAZY_DSP_ADD
    .addend(33'b0),
`endif
`ifdef FAZY_ENCODED_MAC
`ifdef FAZY_GATED_UPPER
    .logicData(op==0 ? 32'd0 : a),
`else
    .logicData(a),
`endif
    .sum(a), .factor(b), .useLogic(active),
`else
    .logicData(a), .sum(32'b0), .factor(b), .useLogic(active),
`endif
    .slt(1'b0), .less(1'b0), .fill(1'b0), .sign(1'b0), .op(op),
    .zeroShift(1'b0), .mul(1'b1), .shift(1'b0), .left(1'b0),
    .arithmetic(1'b0), .ordinaryReady(1'b0), .advance(advance),
    .writeData(word), .io_mainClk(clk));

  task tick;
    begin
      #2; clk = 1; #2;
      if (word !== expected)
        $fatal(1, "i=%d j=%d op=%d advance=%b got=%h want=%h", i,j,k,advance,word,expected);
      clk = 0; #2; count = count + 1;
    end
  endtask

  initial begin
    values[0]  = 0;            values[1]  = 1;
    values[2]  = 32'h00007fff; values[3]  = 32'h00008000;
    values[4]  = 32'h0000ffff; values[5]  = 32'h00010000;
    values[6]  = 32'h00010001; values[7]  = 32'h7fff0000;
    values[8]  = 32'h7fffffff; values[9]  = 32'h80000000;
    values[10] = 32'h80000001; values[11] = 32'h8000ffff;
    values[12] = 32'hffff0000; values[13] = 32'hffff0001;
    values[14] = 32'hfffffffe; values[15] = 32'hffffffff;
    #1; active = 1;
    for (i=0; i<16; i=i+1)
      for (j=0; j<16; j=j+1)
        for (k=0; k<4; k=k+1) begin
          a = values[i]; b = values[j]; op = k;
          x = {{32{(k==1 || k==2) && a[31]}},a};
          y = {{32{k==1 && b[31]}},b};
          p = x * y;
          expected = k==0 ? p[31:0] : p[63:32];
          advance = 1; tick();
          // Change both source values and the requested word while stalled.
          advance = 0; a = ~a; b = ~b; op = k==0 ? 1 : 0; tick();
        end
    $display("PASS quad18 edge and stall checks=%0d",count);
    $finish;
  end
endmodule
